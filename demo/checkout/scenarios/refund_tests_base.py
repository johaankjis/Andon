"""Refund coverage on the checkout before the partial-refund implementation."""

from checkout.orders import LineItem, Order
from checkout.refunds import full_refund


def test_full_refund_marks_final():
    order = Order("o-1", [LineItem("a", 1, 500)])
    receipt = full_refund(order)
    assert receipt.fully_refunded is True
