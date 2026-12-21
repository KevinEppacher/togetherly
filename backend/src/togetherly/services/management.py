from dataclasses import replace
from uuid import UUID

from sqlalchemy.orm import Session

from togetherly.models import BankAccount, Household, HouseholdMember, User, utc_now
from togetherly.persistence import repositories as repo


def register_member(session: Session, household_id: UUID, user: User) -> None:
    repo.create_user(session, user)
    repo.add_member(
        session, HouseholdMember(user_id=user.id, household_id=household_id)
    )


def setup(session: Session, household: Household, members: list[User]) -> None:
    repo.create_household(session, household)
    for user in members:
        register_member(session, household.id, user)


class AccountConflict(Exception):
    pass


def save_account(
    session: Session, household_id: UUID, changes: dict, account_id: UUID | None = None
) -> BankAccount:
    if account_id is None:
        account = BankAccount(household_id=household_id, **changes)
    else:
        original = repo.get_account(session, household_id, account_id)
        if original is None:
            raise LookupError
        account = replace(original, updated_at=utc_now(), **changes)
        if (account.owner_id, account.bank_provider, account.iban) != (
            original.owner_id,
            original.bank_provider,
            original.iban,
        ) and repo.has_imports(session, original):
            raise AccountConflict("identity_locked")
    if not any(
        member.user_id == account.owner_id
        for member in repo.list_members(session, household_id)
    ):
        raise ValueError
    if account.iban and any(
        other.id != account.id and other.iban == account.iban
        for other in repo.accounts(session, household_id)
    ):
        raise AccountConflict("duplicate_iban")
    if account_id is None:
        repo.create_account(session, account)
    else:
        repo.update_account(session, account)
    return account
