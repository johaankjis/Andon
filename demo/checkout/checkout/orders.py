"""Orders for the checkout demo. All money values are integer cents."""


class LineItem:
    """A physical order line: sku, quantity and unit price in cents."""

    def __init__(self, sku: str, quantity: int, unit_cents: int) -> None:
        if quantity <= 0:
            raise ValueError("quantity must be positive")
        if unit_cents < 0:
            raise ValueError("unit_cents cannot be negative")
        self.sku = sku
        self.quantity = quantity
        self.unit_cents = unit_cents

    def line_total_cents(self) -> int:
        """Line total in integer cents."""
        return self.quantity * self.unit_cents


class Order:
    """An order with line items and a running refunded total in cents."""

    def __init__(self, order_id: str, line_items: list[LineItem]) -> None:
        if not order_id:
            raise ValueError("order_id is required")
        self.id = order_id
        self.line_items = line_items
        self.refunded_cents = 0

    @property
    def subtotal_cents(self) -> int:
        """Sum of line totals, in integer cents."""
        return sum(item.line_total_cents() for item in self.line_items)

    @property
    def total_cents(self) -> int:
        """Order total in integer cents."""
        return self.subtotal_cents
