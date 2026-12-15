# Swarm algorithm

The swarm is what makes Andon more than parallel mutation testing. Three mechanisms, each simple on its own, produce visible collective behaviour: the attackers find the weak spots in the tests without being told where they are.

## Parameters (env overridable)

| Name | Default | Meaning |
|---|---|---|
| `ANDON_GENERATIONS` | 3 | generations per inspection |
| `ANDON_POPULATION` | 40 | attacker calls per generation |
| `ANDON_EVAPORATION` | 0.5 | share of pheromone that remains after each generation |
| `ANDON_DEPOSIT` | 1.0 | pheromone added per survivor per line it touched |
| `ANDON_EXPLORE` | 0.25 | share of each generation sampled uniformly, ignoring scent |
| `ANDON_BREED_SHARE` | 0.3 | share of generation 2+ seeded from survivors |
| `ANDON_MAX_ROUNDS` | 2 | rework rounds before escalating |

## 1. Scent board (stigmergy)

State: a float per changed line, `scent[file:line]`, initialised to a small uniform value (0.1).

Each generation:

1. **Sample targets.** `(1 - EXPLORE)` of attackers pick a target line with probability proportional to `scent + 0.1`; the rest pick uniformly. An attacker gets a window of the target line plus 3 lines of context on either side, clipped to the hunk.
2. **After judging,** for every survivor, add `DEPOSIT` to each line in `line_start..line_end`. Killed mutants deposit nothing.
3. **Evaporate:** multiply every value by `EVAPORATION`, then add the new deposits.
4. Emit `scent.updated`.

Effect: lines whose tests are weak accumulate scent and attract more attackers. Lines with strong tests fade. The dashboard heat map is this board.

## 2. Specialists (emergent roles)

Attack styles:

| Style | Example |
|---|---|
| `boundary` | `>` to `>=`, off by one, empty and max sizes |
| `arithmetic` | rounding, sign, wrong operand, integer vs float money |
| `logic` | inverted condition, wrong branch, short circuit |
| `state` | skipped update, double apply, wrong order of side effects |
| `guard` | removed or weakened validation, auth or permission check |
| `time` | timezone, inclusive vs exclusive dates, now vs then |
| `null` | missing value handling, default swaps |

Every style starts with equal weight. After each generation:

```
survival_rate[s] = (survivors[s] + 1) / (valid[s] + 2)       # Laplace smoothing
weight[s] = 0.5 * weight[s] + 0.5 * survival_rate[s]
normalise; floor every weight at 0.05 so no style dies out
```

Attackers in the next generation get a style sampled from these weights. Emit `specialists.updated`. Nobody assigns roles; the population shifts toward whatever kind of bug these tests miss.

## 3. Breeding (evolution)

From generation 2, `BREED_SHARE` of the population is seeded from the previous generation's survivors instead of fresh attacks:

* **Escalate (single parent):** ask the model for a subtler variant of a survivor that is harder to notice in review but still changes behaviour.
* **Crossover (two parents):** when two survivors touch the same function, ask the model to combine both faults into one plausible change.

Bred mutants record `parent_ids`. If there are no survivors, the whole generation is fresh attacks.

## Judging pipeline (per mutant)

1. **Validity (local, no model):** `original` occurs exactly once in the file, lies inside a changed hunk, `replacement != original`, and the patched file passes `ast.parse`. Otherwise `invalid`.
2. **Dedup:** normalised `(file, replacement)` hash already seen this run means drop silently.
3. **Equivalence (model, fast):** the judge prompt decides whether the change can alter observable behaviour. Equivalent means drop.
4. **Test run:** apply in a sandbox, run only the covering tests from `coverage_map`. Any failure means `killed`; all pass means `survived`. Timeouts count as `killed` (the change hangs the code, the suite notices).

## Generation loop (pseudo code)

```python
for gen in range(1, G + 1):
    bred = breed(survivors_prev) if gen > 1 else []
    fresh = [spawn_attacker(pick_line(scent), pick_style(weights))
             for _ in range(POP - len(bred))]
    candidates = await gather_limited(bred + fresh)      # Fireworks, parallel
    valid = [m for m in candidates if is_valid(m) and not seen(m)]
    valid = await filter_equivalent(valid)               # Fireworks, parallel
    results = await run_tests_parallel(valid)            # process pool
    survivors = [m for m in results if m.status == "survived"]
    scent.update(survivors); weights.update(results)
    emit(gen_finished)
```

The gate verdict uses all survivors across generations, deduplicated by line range and style.

## Rework orders

Each survivor becomes one plain language order for the builder, produced by the rework prompt in `PROMPTS.md`, for example:

> Your tests cannot tell if a partial refund exceeds the remaining refundable amount. In `checkout/refunds.py` lines 41 to 43, changing `>` to `>=` was not caught. Add a test that refunds exactly the remaining amount and one cent over it.

Orders never include the mutated code as a patch to apply; they describe the gap in the tests.

## Stretch: defender swarm (T12)

A second population that writes candidate tests against survivors, keeps tests that kill survivors without failing on the real code, and offers them to the builder as suggestions. Only start this after the demo path is solid.
