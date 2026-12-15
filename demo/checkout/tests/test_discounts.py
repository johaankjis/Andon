"""Weak discount tests: green, happy path only."""

import pytest
from checkout.discounts import apply_fixed_discount, apply_percentage


def test_apply_percentage_reduces_total():
    assert apply_percentage(1000, 10) == 900


def test_apply_fixed_discount_subtracts_coupon():
    assert apply_fixed_discount(1000, 100) == 900


def test_zero_coupon_is_noop():
    assert apply_fixed_discount(1000, 0) == 1000


def test_negative_coupon_raises():
    with pytest.raises(ValueError):
        apply_fixed_discount(1000, -1)


def test_apply_percentage_rejects_out_of_range():
    with pytest.raises(ValueError):
        apply_percentage(1000, 150)
