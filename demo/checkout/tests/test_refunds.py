"""Weak refund tests: green, happy path only."""

import pytest
from checkout.orders import LineItem, Order
from checkout.refunds import full_refund, partial_refund


def make_order(total=500):
    return Order("o-1", [LineItem("a", 1, total)])


def test_zero_refund_rejected():
    order = make_order()
    with pytest.raises(ValueError):
        partial_refund(order, 0)


def test_negative_refund_rejected():
    order = make_order()
    with pytest.raises(ValueError):
        partial_refund(order, -5)


def test_partial_refund_does_not_raise():
    order = make_order()
    partial_refund(order, 100)


def test_refund_after_full_refund_raises():
    order = make_order()
    full_refund(order)
    with pytest.raises(ValueError, match="order has no refundable balance"):
        partial_refund(order, 100)


def test_full_refund_marks_final():
    order = make_order()
    receipt = full_refund(order)
    assert receipt.fully_refunded is True
