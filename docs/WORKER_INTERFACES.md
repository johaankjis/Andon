# Overnight interfaces

All workers use `andon.models` and `andon.config.Settings`. The manager owns
these files, the CLI, docs, integration scripts, and cross-module tests.

- Infrastructure exports async `andon.diff.read_hunks(repo, base) -> list[Hunk]`.
  Paths are relative to the supplied repo path, even for monorepos.
- Infrastructure exports async `andon.coverage_map.collect_coverage(repo, hunks, settings)`
  returning a result with `tests_by_line: dict[tuple[str,int],list[str]]`,
  `uncovered: list[str]`, `ok: bool`, and `message: str`.
- Infrastructure exports `andon.sandbox.validate_mutant(repo, hunks, mutant) -> str`
  returning patched text or raising ValueError, and async
  `evaluate_mutant(repo, mutant, patched, tests, settings, *, reviewed=False) -> Mutant`.
  The reviewed fallback must check a repository-owned catalog and trusted demo
  inputs. Process isolation prefers any available network-disabled sandbox.
- Infrastructure exports `EventLog(data_dir)`, async
  `emit(run_id, type, data) -> Event`, and async replay and reads. Server exports
  `create_app(data_dir)`. Dashboard consumes `GET /events/stream`, `GET /runs`,
  and `GET /runs/{id}`. SSE data is the JSON event envelope; replay delivers fresh
  run identifiers with original ordering. `run.started` includes `inference_mode`;
  `GET /runs/{id}` can build code rows from `run.started.data.hunks`.
- Infrastructure exports `write_receipt(data_dir, result) -> tuple[Path, Path]`
  (Markdown first).
- Swarm exports async `andon.swarm.engine.inspect_swarm(repo, hunks, coverage,
  task, settings, *, ultra, emit) -> SwarmResult` with `mutants`, `metrics`,
  `message`, and `orders` fields. `emit(type, data)` is awaitable.
  The manager owns the integration against these infrastructure interfaces.
- Demo owns `demo/checkout/**` only. Provide `checkout/refunds.py`, weak tests,
  test-only improvements outside default discovery, and a reviewed
  `mutation_catalog.json` list of objects with file, original, replacement,
  rationale, style, optional key and parents (a list of keys).
