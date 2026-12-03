"""Shared validation helpers for application input."""

from decimal import Decimal, InvalidOperation


CENT = Decimal("0.01")
MAX_MONEY = Decimal("999999.99")


class InvalidMonetaryValue(ValueError):
    """Raised when a monetary input cannot be normalized safely."""


def normalize_positive_money(
    value: Decimal | str,
    maximum: Decimal = MAX_MONEY,
) -> Decimal:
    """Parse and normalize a positive monetary value with at most two decimals."""
    if not isinstance(value, (Decimal, str)):
        raise InvalidMonetaryValue("Money must be a valid positive amount.")
    try:
        price = value if isinstance(value, Decimal) else Decimal(value)
        normalized_price = price.quantize(CENT)
    except (InvalidOperation, TypeError, ValueError) as error:
        raise InvalidMonetaryValue(
            "Money must be a valid positive amount."
        ) from error
    if price != normalized_price:
        raise InvalidMonetaryValue(
            "Money must not contain more than two decimal places."
        )
    if not price.is_finite() or price <= Decimal("0") or price > maximum:
        raise InvalidMonetaryValue(
            f"Money must be a positive amount no greater than EUR {maximum:.2f}."
        )
    return normalized_price
