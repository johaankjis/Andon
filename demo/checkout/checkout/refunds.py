"""Refund rules for checkout orders. All money values are integer cents."""

from dataclasses import dataclass

from .orders import Order


@dataclass
class RefundReceipt:
    """Receipt for one refund operation."""

    order_id: str
    amount_cents: int
    remaining_cents: int
    fully_refunded: bool


def full_refund(order: Order) -> RefundReceipt:
    """Refund the whole order."""
    order.refunded_cents = order.total_cents
    receipt = RefundReceipt(
        order_id=order.id,
        amount_cents=order.total_cents,
        remaining_cents=0,
        fully_refunded=True,
    )
    return receipt


def partial_refund(order: Order, amount_cents: int) -> RefundReceipt:
    """Refund part of the remaining refundable balance."""
    if amount_cents <= 0:
        raise ValueError("refund amount must be positive")
    remaining_cents = order.total_cents - order.refunded_cents
    if remaining_cents <= 0:
        raise ValueError("order has no refundable balance")
    if amount_cents > remaining_cents:
        raise ValueError("refund exceeds remaining refundable balance")
    order.refunded_cents += amount_cents
    is_final = order.refunded_cents == order.total_cents
    return RefundReceipt(
        order_id=order.id,
        amount_cents=amount_cents,
        remaining_cents=order.total_cents - order.refunded_cents,
        fully_refunded=is_final,
    )
