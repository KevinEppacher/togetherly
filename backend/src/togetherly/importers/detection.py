from codecs import BOM_UTF8, BOM_UTF16_LE

from togetherly.models import BankProvider

from .base import (
    DEFAULT_LIMITS,
    BankImporter,
    ImportLimits,
    ParsedStatement,
    StatementError,
)
from .george import GeorgeCSVImporter
from .normalization import validate_size
from .raiffeisen import RaiffeisenCSVImporter


def parse_statement(
    content: bytes,
    provider: BankProvider | None = None,
    *,
    limits: ImportLimits = DEFAULT_LIMITS,
) -> ParsedStatement:
    """A BOM selects a candidate. Only a fully validated file establishes its format."""
    validate_size(content, limits)
    importer: BankImporter
    if content.startswith(BOM_UTF16_LE):
        importer = GeorgeCSVImporter()
    elif content.startswith(BOM_UTF8):
        importer = RaiffeisenCSVImporter()
    else:
        raise StatementError("unsupported_encoding")
    statement = importer.parse(content, limits=limits)
    if provider is not None and provider != statement.provider:
        raise StatementError("provider_mismatch")
    return statement


def detect_provider(
    content: bytes, *, limits: ImportLimits = DEFAULT_LIMITS
) -> BankProvider:
    return parse_statement(content, limits=limits).provider
