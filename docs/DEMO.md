# Demo

## Demo target: `demo/checkout`

A small, realistic Python payments service. Keep the whole suite under 2 seconds.

* `checkout/orders.py`: `Order` with line items, totals in integer cents
* `checkout/discounts.py`: percentage and fixed discounts
* `checkout/refunds.py`: full and partial refunds, tracks amount already refunded
* `tests/`: about 15 tests that are green and look reasonable but are weak in specific places:
  * no test that a discount cannot push the total below zero
  * no test refunding exactly the remaining amount, or one cent over
  * a test that calls `partial_refund` but only asserts it does not raise

Commit history for the demo: a base commit with the service, then the demo task is performed live: "Add partial refunds with a cap at the remaining refundable amount."

## Two minute script

| Time | On screen | Say |
|---|---|---|
| 0:00 | Factory floor, empty line | "Agents now ship code nobody reads. In healthcare payments, an unread refund bug is real money. A green suite does not prove the tests would catch it." |
| 0:15 | Ticket enters intake, Claude Code via Nexus builds partial refunds | "Our builder is Claude through Nexus. It says done, tests green." |
| 0:30 | Inspection: swarm dots, heat building on refund lines | "Andon releases a swarm of Ultra-fast open models. They share a scent board, so they pile onto the lines the tests do not protect." |
| 0:50 | Cord pulls, line goes red, rework orders appear | "Three bugs got through. The line stops and the builder gets rework orders, not a patch." |
| 1:05 | Claude writes the missing tests, re-inspection, ticket ships, receipt | "Builder closes the gaps, the swarm comes back, everything is caught. Receipt: attacks, seconds, cents." |
| 1:25 | Side by side: same run without Ultra-fast | "Without Ultra-fast this takes about a minute. With it, it fits inside the agent's turn." |
| 1:40 | Nexus dashboard screenshot, architecture slide | "Frontier model builds, open swarm inspects. Two different systems, so no shared blind spots." |
| 1:55 | Logo + line | "Software factories turned off the lights. Andon is the inspection that works in the dark." |

## Video checklist

* Record at 1080p, terminal font 16 px or larger
* Pre-warm the coverage cache before recording
* Record a full backup run and keep `fixtures/events/demo_run.jsonl` from it for replay if anything fails live
* Nexus dashboard screenshot taken after the bulk of the build week
* Every teammate appears or narrates a section
