from decimal import Decimal

MIN_MINOR_UNITS = -(2**63)
MAX_MINOR_UNITS = 2**63 - 1
EUR_DECIMAL_PLACES = 2
CENTS_PER_EURO = 10**EUR_DECIMAL_PLACES
MAX_EUR_EXPONENT = len(str(MAX_MINOR_UNITS // CENTS_PER_EURO)) - 1


def validate_currency(currency: str) -> None:
    if currency != "EUR":
        raise ValueError("Only EUR is supported")


def validate_minor(value: int) -> None:
    if type(value) is not int or not MIN_MINOR_UNITS <= value <= MAX_MINOR_UNITS:
        raise ValueError("Expected signed 64-bit minor units")


def to_minor_units(amount: Decimal) -> int:
    """Convert exact EUR values, independent of the ambient decimal context."""
    if (
        not isinstance(amount, Decimal)
        or not amount.is_finite()
        or amount.adjusted() > MAX_EUR_EXPONENT
    ):
        raise ValueError("Expected a finite EUR decimal in range")
    if amount.as_tuple().exponent < -EUR_DECIMAL_PLACES:
        raise ValueError("EUR supports at most two fractional digits")
    numerator, denominator = amount.as_integer_ratio()
    result = numerator * CENTS_PER_EURO // denominator
    validate_minor(result)
    return result
