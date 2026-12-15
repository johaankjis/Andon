# Demo checkout

Small integer-cent payments service used as the Andon demo target.

## Layout

- `checkout/orders.py` - `LineItem` and `Order`; line totals and order totals in
  integer cents, `Order.refunded_cents` tracks refunds already applied.
- `checkout/discounts.py` - `apply_percentage` (percent off, rounded down to
  whole cents) and `apply_fixed_discount` (coupon off, clamped at zero).
- `checkout/refunds.py` - `RefundReceipt`, `full_refund`, and `partial_refund`
  with a cap: a partial refund may not exceed the remaining refundable
  balance. This is the post-change implementation.
- `tests/` - the weak baseline tests (15 of them). They are green on the
  original code but deliberately miss the cap boundary, the clamp boundary,
  refund accumulation, and receipt field details.
- `rework/rework_refund_boundaries.py` - the test-only rework overlay. The
  file name does not match pytest's default `test_*.py` collection pattern,
  so it is outside default discovery; run it explicitly.
- `mutation_catalog.json` - reviewed catalog of the scoped mutations, with
  `key`, `file`, `original`, `replacement`, `rationale`, `style`, `parents`
  and `status` (`killed`, `survived`, or `rejected`).

## Running the tests

Base weak tests (run with an explicit path):

```bash
uv run pytest demo/checkout/tests
```

Rework overlay (outside default discovery, run explicitly):

```bash
uv run pytest demo/checkout/rework/rework_refund_boundaries.py
```

Both suites pass on the original code. Every mutant recorded as `survived`
in `mutation_catalog.json` is killed by the rework overlay.

## Mutation catalog notes

- `killed` mutants fail at least one baseline test.
- `survived` mutants pass the baseline tests and are killed by the rework
  overlay.
- `rejected` mutants are invalid or equivalent (for example a no-op
  replacement).
- Escalation entries carry one parent key; the crossover entry carries two.

The integrated demo runner uses `scenarios/refunds_base.py` and
`scenarios/refund_tests_base.py` as the pre-change Git baseline.
It then restores the current checkout implementation and weak suite
before the first Andon inspection. Test rework is copied into the
disposable checkout from `rework/rework_refund_boundaries.py`.
