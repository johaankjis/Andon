"""Rework overlay tests: cover the refund cap and the discount clamp.

These tests live outside default discovery on purpose.
"""

import pytest
from checkout.discounts import apply_fixed_discount
from checkout.orders import LineItem, Order
from checkout.refunds import partial_refund


def make_order(total=500):
    return Order("o-1", [LineItem("a", 1, total)])


def test_refund_exact_remaining_cents():
    order = make_order(500)
    receipt = partial_refund(order, 500)
    assert receipt.remaining_cents == 0
    assert receipt.fully_refunded is True


def test_refund_one_cent_over_remaining_raises():
    order = make_order(500)
    with pytest.raises(ValueError):
        partial_refund(order, 501)


def test_partial_refund_one_cent_short_not_final():
    order = make_order(500)
    receipt = partial_refund(order, 499)
    assert receipt.remaining_cents == 1
    assert receipt.fully_refunded is False


def test_sequential_partial_refunds_accumulate():
    order = make_order(500)
    partial_refund(order, 200)
    partial_refund(order, 200)
    assert order.refunded_cents == 400
    partial_refund(order, 100)
    assert order.refunded_cents == 500


def test_partial_refund_receipt_fields():
    order = make_order(500)
    receipt = partial_refund(order, 100)
    assert receipt.order_id == "o-1"
    assert receipt.amount_cents == 100
    assert receipt.remaining_cents == 400
    assert receipt.fully_refunded is False


def test_coupon_above_subtotal_clamps_to_zero():
    assert apply_fixed_discount(100, 200) == 0


def test_partial_refund_above_remaining_but_below_total_raises():
    order = make_order(500)
    partial_refund(order, 200)  # refunded_cents becomes 200, remaining 300
    with pytest.raises(ValueError):
        partial_refund(order, 400)  # 400 exceeds remaining 300 but not total 500
