"""One import owns one session and returns only after commit or rollback."""

import logging
from dataclasses import dataclass, replace
from datetime import date
from enum import StrEnum
from hashlib import sha256
from typing import Literal
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from togetherly.importers import (
    DEFAULT_LIMITS,
    CompleteCoverage,
    ImportIssue,
    ImportLimits,
    ParsedRecord,
    ParsedStatement,
    StatementError,
    parse_statement,
)
from togetherly.importers.deduplication import match_complete, match_partial
from togetherly.importers.normalization import validate_size
from togetherly.models import BankAccount, BankProvider, ImportBatch, Transaction
from togetherly.persistence import repositories as repo
from togetherly.services.decisions import classify


class ImportOutcome(StrEnum):
    IMPORTED = "imported"
    ALREADY_IMPORTED = "already_imported"
    REVIEW_REQUIRED = "review_required"
    REJECTED = "rejected"


@dataclass(frozen=True, kw_only=True)
class ImportResult:
    account_id: UUID
    provider: BankProvider | None
    outcome: ImportOutcome = ImportOutcome.REJECTED
    batch_id: UUID | None = None
    total_count: int = 0
    imported_count: int = 0
    duplicate_count: int = 0
    invalid_count: int = 0
    ambiguous_count: int = 0
    missing_count: int = 0
    first_booking_date: date | None = None
    last_booking_date: date | None = None
    verification: Literal["not_checked", "verified", "unverified", "mismatch"] = (
        "not_checked"
    )
    warnings: tuple[ImportIssue, ...] = ()
    errors: tuple[ImportIssue, ...] = ()

    def reject(self, code: str) -> "ImportResult":
        return replace(self, errors=(ImportIssue(code),))


def verify_account(
    account: BankAccount, statement: ParsedStatement, result: ImportResult
) -> ImportResult:
    if any(record.currency != account.currency for record in statement.records):
        return result.reject("currency_mismatch")
    if account.iban is None or statement.source_iban is None:
        return replace(
            result,
            verification="unverified",
            warnings=(ImportIssue("ownership_unverified"),),
        )
    if account.iban != statement.source_iban:
        return replace(result, verification="mismatch").reject("account_mismatch")
    return replace(result, verification="verified")


def to_transaction(record: ParsedRecord, batch: ImportBatch) -> Transaction:
    return Transaction(
        account_id=batch.account_id,
        import_batch_id=batch.id,
        booking_date=record.booking_date,
        secondary_date=record.secondary_date,
        source_timestamp=record.source_timestamp,
        amount_minor=record.amount_minor,
        currency=record.currency,
        description=record.description,
        counterparty_name=record.counterparty_name,
        counterparty_iban=record.counterparty_iban,
        source_reference=record.source_reference,
        source_metadata_hash=record.source_metadata_hash,
    )


def _store_new_batch(
    session: Session,
    account: BankAccount,
    statement: ParsedStatement,
    digest: str,
    coverage: CompleteCoverage | None,
    result: ImportResult,
) -> ImportResult:
    if coverage is None:
        days = [record.booking_date for record in statement.records]
        ranges = repo.prior_booking_ranges(
            session, account.household_id, account.id, min(days), max(days)
        )
        match = match_partial(statement.records, ranges)
    else:
        history = repo.import_history(
            session, account.household_id, account.id, coverage.start, coverage.end
        )
        match = match_complete(statement, history)
    if match.issue:
        return replace(
            result,
            outcome=ImportOutcome.REVIEW_REQUIRED,
            ambiguous_count=match.ambiguous,
            missing_count=match.missing,
            warnings=(*result.warnings, ImportIssue(match.issue)),
        )
    batch = ImportBatch(
        account_id=account.id,
        bank_provider=account.bank_provider,
        file_sha256=digest,
        coverage_start=coverage.start if coverage else None,
        coverage_end=coverage.end if coverage else None,
    )
    repo.register_batch(session, batch)
    repo.add_transactions(
        session,
        account.household_id,
        [to_transaction(record, batch) for record in match.additions],
    )
    classify(session, account.household_id, batch=batch.id)
    return replace(
        result,
        outcome=ImportOutcome.IMPORTED,
        batch_id=batch.id,
        imported_count=len(match.additions),
        duplicate_count=match.duplicates,
    )


def _repeat_result(
    result: ImportResult, existing: ImportBatch, coverage: CompleteCoverage | None
) -> ImportResult:
    warnings = (*result.warnings, ImportIssue("duplicate_file"))
    if coverage is not None and (coverage.start, coverage.end) != (
        existing.coverage_start,
        existing.coverage_end,
    ):
        warnings += (ImportIssue("coverage_not_updated"),)
    return replace(
        result,
        outcome=ImportOutcome.ALREADY_IMPORTED,
        batch_id=existing.id,
        duplicate_count=result.total_count,
        warnings=warnings,
    )


def import_statement(
    session_factory: sessionmaker[Session],
    household_id: UUID,
    account_id: UUID,
    content: bytes,
    *,
    provider: BankProvider | None = None,
    coverage: CompleteCoverage | None = None,
    limits: ImportLimits = DEFAULT_LIMITS,
) -> ImportResult:
    result = ImportResult(account_id=account_id, provider=provider)
    if not isinstance(account_id, UUID) or not isinstance(household_id, UUID):
        return result.reject("account_mismatch")
    try:
        validate_size(content, limits)
        with session_factory.begin() as session:
            repo.reserve_import_writer(session)
            account = repo.get_account(session, household_id, account_id)
            if account is None:
                return result.reject("account_mismatch")
            if not account.is_active:
                return result.reject("inactive_account")
            if provider is not None and account.bank_provider != provider:
                return result.reject("provider_mismatch")
            result = replace(result, provider=account.bank_provider)
            digest = sha256(content).hexdigest()
            existing = repo.find_batch_by_digest(session, account.id, digest)
            # Even exact repeats need source verification and original file counts.
            statement = parse_statement(content, account.bank_provider, limits=limits)
            dates = [record.booking_date for record in statement.records]
            first, last = min(dates), max(dates)
            result = replace(
                result,
                total_count=len(dates),
                first_booking_date=first,
                last_booking_date=last,
            )
            result = verify_account(account, statement, result)
            if result.errors:
                return result
            if existing is not None:
                return _repeat_result(result, existing, coverage)
            if coverage is not None and not coverage.includes(first, last):
                return result.reject("invalid_coverage")
            return _store_new_batch(
                session, account, statement, digest, coverage, result
            )
    except StatementError as error:
        return replace(
            result,
            invalid_count=int(error.issue.record is not None),
            errors=(error.issue,),
        )
    except SQLAlchemyError:
        logging.getLogger(__name__).error("persistence_failure: bank import failed")
        return result.reject("persistence_failure")
