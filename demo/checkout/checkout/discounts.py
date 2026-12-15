"""Discount rules for checkout orders. All money values are integer cents."""


def apply_percentage(subtotal_cents: int, percent: int) -> int:
    """Apply a percentage discount, rounding down to whole cents."""
    if percent < 0 or percent > 100:
        raise ValueError("percent must be between 0 and 100")
    return subtotal_cents * (100 - percent) // 100


def apply_fixed_discount(subtotal_cents: int, coupon_cents: int) -> int:
    """Apply a fixed discount, never below zero."""
    if coupon_cents < 0:
        raise ValueError("coupon cannot be negative")
    discounted = subtotal_cents - coupon_cents
    if discounted < 0:
        return 0
    return discounted
