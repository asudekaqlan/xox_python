"""Performance and memory measurement utilities for Python vs C++ comparison."""

from __future__ import annotations

import platform
import statistics
import sys
import time
import tracemalloc
from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Any

from .board import Board
from .minimax import MinimaxStrategy, SearchResult
from .models import Mark, MoveMetrics


@dataclass(frozen=True, slots=True)
class BenchmarkResult:
    """Aggregated timing and memory telemetry for a Minimax benchmark run."""

    language: str
    python_version: str
    platform: str
    iterations: int
    use_alpha_beta: bool
    nodes_visited_per_run: int
    total_elapsed_ms: float
    avg_elapsed_ms: float
    min_elapsed_ms: float
    max_elapsed_ms: float
    median_elapsed_ms: float
    peak_memory_bytes: int | None
    current_memory_bytes: int | None
    board_shallow_bytes: int

    def to_dict(self) -> dict[str, Any]:
        """Serialize benchmark results to a JSON-compatible dictionary."""
        return asdict(self)


class PerformanceMeasurer:
    """Measures execution time and optional Python heap allocations."""

    @staticmethod
    def measure_search(
        search_fn: Callable[[], SearchResult],
        measure_memory: bool = False,
    ) -> tuple[SearchResult, MoveMetrics]:
        """Time search_fn cleanly, then optionally profile memory separately.

        Timing is captured first without tracemalloc active so memory-tracing
        overhead does not distort execution duration.
        """
        start_ns = time.perf_counter_ns()
        result = search_fn()
        elapsed_ns = time.perf_counter_ns() - start_ns

        current_mem: int | None = None
        peak_mem: int | None = None
        if measure_memory:
            was_tracing = tracemalloc.is_tracing()
            if not was_tracing:
                tracemalloc.start()
            else:
                tracemalloc.reset_peak()
            try:
                _ = search_fn()
                current_mem, peak_mem = tracemalloc.get_traced_memory()
            finally:
                if not was_tracing:
                    tracemalloc.stop()

        metrics = MoveMetrics(
            elapsed_ns=elapsed_ns,
            elapsed_ms=round(elapsed_ns / 1_000_000.0, 4),
            nodes_visited=result.nodes_visited,
            algorithm=result.algorithm,
            used_alpha_beta=result.used_alpha_beta,
            current_memory_bytes=current_mem,
            peak_memory_bytes=peak_mem,
        )
        return result, metrics

    @staticmethod
    def run_empty_board_benchmark(
        iterations: int = 5,
        use_alpha_beta: bool = False,
        measure_memory: bool = True,
    ) -> BenchmarkResult:
        """Benchmark worst-case first-move Minimax search from an empty board."""
        if iterations < 1:
            raise ValueError("iterations must be at least 1.")

        board = Board()
        strategy = MinimaxStrategy(use_alpha_beta=use_alpha_beta)
        timings_ms: list[float] = []
        nodes_visited = 0

        for _ in range(iterations):
            start_ns = time.perf_counter_ns()
            result = strategy.find_best_move(board, Mark.X)
            elapsed_ns = time.perf_counter_ns() - start_ns
            timings_ms.append(elapsed_ns / 1_000_000.0)
            nodes_visited = result.nodes_visited

        current_mem: int | None = None
        peak_mem: int | None = None
        if measure_memory:
            was_tracing = tracemalloc.is_tracing()
            if not was_tracing:
                tracemalloc.start()
            else:
                tracemalloc.reset_peak()
            try:
                _ = strategy.find_best_move(board, Mark.X)
                current_mem, peak_mem = tracemalloc.get_traced_memory()
            finally:
                if not was_tracing:
                    tracemalloc.stop()

        return BenchmarkResult(
            language="python",
            python_version=platform.python_version(),
            platform=platform.platform(),
            iterations=iterations,
            use_alpha_beta=use_alpha_beta,
            nodes_visited_per_run=nodes_visited,
            total_elapsed_ms=round(sum(timings_ms), 4),
            avg_elapsed_ms=round(statistics.fmean(timings_ms), 4),
            min_elapsed_ms=round(min(timings_ms), 4),
            max_elapsed_ms=round(max(timings_ms), 4),
            median_elapsed_ms=round(statistics.median(timings_ms), 4),
            peak_memory_bytes=peak_mem,
            current_memory_bytes=current_mem,
            board_shallow_bytes=sys.getsizeof(board),
        )
