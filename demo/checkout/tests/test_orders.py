"""Weak order tests: green, happy path only."""

import pytest
from checkout.orders import LineItem, Order


def make_order(*lines):
    return Order("o-1", [LineItem(sku, qty, unit) for sku, qty, unit in lines])


def test_order_total_is_sum_of_line_totals():
    order = make_order(("a", 2, 500), ("b", 1, 250))
    assert order.total_cents == 1250


def test_line_item_total_is_quantity_times_unit_cents():
    item = LineItem("a", 3, 199)
    assert item.line_total_cents() == 597


def test_order_refunded_starts_at_zero():
    order = make_order(("a", 1, 100))
    assert order.refunded_cents == 0


def test_line_item_rejects_nonpositive_quantity():
    with pytest.raises(ValueError):
        LineItem("a", 0, 100)


def test_order_rejects_missing_id():
    with pytest.raises(ValueError):
        Order("", [])
