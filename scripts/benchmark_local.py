"""Measure local pytest mutation throughput using the reviewed checkout fixture."""

import argparse
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from mock_demo import prepare

from andon.config import Settings
from andon.coverage_map import collect_coverage
from andon.diff import read_hunks
from andon.events import EventLog
from andon.models import Mutant, MutantStatus
from andon.sandbox import evaluate_mutant, validate_mutant
from andon.swarm.catalog import load_catalog
from andon.swarm.engine import covering_tests


async def profile(generations: int, workers: int) -> dict:
    with TemporaryDirectory(prefix="andon-benchmark-") as tmp:
        root = Path(tmp)
        repo = root / "checkout"
        prepare(repo)
        settings = Settings(
            inference_mode="mock", data_dir=root / "andon", max_test_workers=workers
        )
        started = perf_counter()
        hunks = await read_hunks(repo, "HEAD")
        diff_ms = (perf_counter() - started) * 1000
        started = perf_counter()
        coverage = await collect_coverage(repo, hunks, settings)
        cold = (perf_counter() - started) * 1000
        if not coverage.ok:
            raise RuntimeError(coverage.message)
        started = perf_counter()
        cached = await collect_coverage(repo, hunks, settings)
        warm = (perf_counter() - started) * 1000
        if not cached.ok:
            raise RuntimeError(cached.message)
        catalog = load_catalog(coverage.reviewed_catalog, hunks)
        cases = create_cases(repo, hunks, coverage, catalog)
        measurements = [
            await workload(repo, settings, cases, population, generations, workers)
            for population in (1, 10, 20, 40)
        ]
        return {
            "runtime": "reviewed fixture subprocesses",
            "inference_calls": 0,
            "simulated_inference_ms": 0,
            "distinct_fixture_cases": len(cases),
            "worker_limit": workers,
            "diff_ms": diff_ms,
            "cold_coverage_ms": cold,
            "warm_coverage_ms": warm,
            "cold_coverage_details_ms": coverage.timings,
            "workloads": measurements,
        }


def create_cases(repo, hunks, coverage, catalog):
    cases = []
    for item in catalog:
        candidate = item.candidate
        mutant = Mutant(
            id=item.key,
            generation=1,
            style=candidate.style,
            file=candidate.file,
            original=candidate.original,
            replacement=candidate.replacement,
            rationale=candidate.rationale,
            line_start=item.line_start,
            line_end=item.line_end,
        )
        tests = covering_tests(coverage, mutant)
        if not tests or candidate.equivalent:
            continue
        try:
            cases.append((mutant, tests, validate_mutant(repo, hunks, mutant)))
        except ValueError:
            continue
    if not cases:
        raise RuntimeError("No reviewed benchmark cases matched")
    return cases


async def workload(repo, settings, cases, population: int, generations: int, workers: int):
    slots = asyncio.Semaphore(workers)
    log = EventLog(settings.data_dir)
    start = perf_counter()
    active = peak = event_ms = 0
    phases: dict[str, float] = {}
    waves = []

    async def run_case(generation: int, slot: int):
        nonlocal active, peak, event_ms
        mutant, tests, patched = cases[slot % len(cases)]
        ident = f"m_{generation}_{slot}"
        mutant = mutant.model_copy(update={"id": ident, "generation": generation})
        async with slots:
            active += 1
            peak = max(peak, active)
            timing: dict[str, float] = {}
            try:
                result = await evaluate_mutant(
                    repo,
                    mutant,
                    patched,
                    tests,
                    settings,
                    reviewed=True,
                    timings=timing,
                )
            finally:
                active -= 1
        for phase, elapsed in timing.items():
            phases[phase] = phases.get(phase, 0.0) + elapsed
        if result.status not in (MutantStatus.KILLED, MutantStatus.SURVIVED):
            raise RuntimeError(f"Benchmark case {ident} produced {result.status.value}")
        emission = perf_counter()
        kind = f"mutant.{result.status.value}"
        await log.emit(f"benchmark_{population}", kind, {"id": ident, "test_ms": result.latency_ms})
        event_ms += (perf_counter() - emission) * 1000

    for generation in range(1, generations + 1):
        wave = perf_counter()
        await asyncio.gather(*(run_case(generation, slot) for slot in range(population)))
        waves.append((perf_counter() - wave) * 1000)
    return {
        "population": population,
        "generations": generations,
        "case_executions": population * generations,
        "peak_concurrency": peak,
        "wall_ms": (perf_counter() - start) * 1000,
        "generation_ms": waves,
        "parallel_worker_phase_sums_ms": phases,
        "event_emit_sum_ms": event_ms,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generations", type=int, choices=range(1, 4), default=3)
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    encoded = json.dumps(asyncio.run(profile(args.generations, args.workers)), indent=2) + "\n"
    if args.output:
        args.output.write_text(encoded)
    else:
        print(encoded, end="")


if __name__ == "__main__":
    main()
