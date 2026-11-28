"""Command-line entry point for the XOX Python OOP Backend."""

from __future__ import annotations

import argparse
import json
import sys

from xox_backend import (
    Game,
    GameMode,
    GameStatus,
    Mark,
    PerformanceMeasurer,
    PlayerType,
)
from xox_backend.server import run_server


def _print_board(grid: list[list[str]]) -> None:
    print("\n    0   1   2")
    print("  +---+---+---+")
    for r, row in enumerate(grid):
        cells = [cell if cell else " " for cell in row]
        print(f"{r} | {cells[0]} | {cells[1]} | {cells[2]} |")
        print("  +---+---+---+")


def _run_interactive_cli(mode: GameMode, human_mark: Mark, use_alpha_beta: bool) -> int:
    game = Game(
        mode=mode,
        human_mark=human_mark,
        use_alpha_beta=use_alpha_beta,
        measure_memory=True,
    )
    print(
        f"XOX Baslatildi | Mod: {mode.value.upper()} | "
        f"Alpha-Beta: {'Acik' if use_alpha_beta else 'Kapali'}"
    )

    while game.status is GameStatus.IN_PROGRESS:
        snapshot = game.get_state()
        _print_board(snapshot.board)
        print(f"Sira: {game.current_turn.value} ({game.current_player.name})")

        if game.current_player.player_type is PlayerType.AI:
            move, metrics = game.make_ai_move()
            print(
                f"AI hamlesi: ({move.row}, {move.col}) | "
                f"Sure: {metrics.elapsed_ms:.4f} ms | "
                f"Dugum: {metrics.nodes_visited} | "
                f"Peak Bellek: {metrics.peak_memory_bytes} B"
            )
            continue

        raw = input("Hamle girin (satir sutun, ornek '1 1', cikis 'q'): ").strip()
        if raw.lower() in {"q", "quit", "exit"}:
            print("Oyundan cikildi.")
            return 0
        parts = raw.split()
        if len(parts) != 2:
            print("Lutfen iki sayi girin (0-2 arasi). Ornek: 1 1")
            continue
        try:
            row, col = int(parts[0]), int(parts[1])
            game.make_human_move(row, col)
        except Exception as exc:  # noqa: BLE001
            print(f"Gecersiz hamle: {exc}")

    final = game.get_state()
    _print_board(final.board)
    print(f"Oyun Bitti! Sonuc: {final.status.value}")
    return 0


def _run_benchmark(iterations: int, compare_alpha_beta: bool, as_json: bool) -> int:
    pure = PerformanceMeasurer.run_empty_board_benchmark(
        iterations=iterations,
        use_alpha_beta=False,
        measure_memory=True,
    )
    results = [pure.to_dict()]
    if compare_alpha_beta:
        ab = PerformanceMeasurer.run_empty_board_benchmark(
            iterations=iterations,
            use_alpha_beta=True,
            measure_memory=True,
        )
        results.append(ab.to_dict())

    if as_json:
        print(json.dumps({"benchmarks": results}, indent=2))
        return 0

    for item in results:
        label = "Minimax + Alpha-Beta" if item["use_alpha_beta"] else "Saf Minimax"
        print(f"\n=== {label} (Python {item['python_version']}) ===")
        print(f"Tekrar sayisi       : {item['iterations']}")
        print(f"Dugum / calistirma  : {item['nodes_visited_per_run']}")
        print(f"Ortalama sure (ms)  : {item['avg_elapsed_ms']}")
        print(f"Medyan sure (ms)    : {item['median_elapsed_ms']}")
        print(f"Min / Max (ms)      : {item['min_elapsed_ms']} / {item['max_elapsed_ms']}")
        print(f"Peak bellek (bytes) : {item['peak_memory_bytes']}")
        print(f"Board nesne boyutu  : {item['board_shallow_bytes']} bytes")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="XOX OOP Python Backend (HTTP API, CLI ve Benchmark)"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    serve_cmd = subparsers.add_parser("serve", help="Yerel HTTP/JSON API sunucusunu baslat")
    serve_cmd.add_argument("--host", default="127.0.0.1", help="Dinlenecek IP/host")
    serve_cmd.add_argument("--port", type=int, default=8000, help="Dinlenecek port")

    play_cmd = subparsers.add_parser("play", help="Terminal uzerinden XOX oyna")
    play_cmd.add_argument(
        "--mode", choices=["pvp", "pve"], default="pve", help="Oyun modu"
    )
    play_cmd.add_argument(
        "--mark", choices=["X", "O"], default="X", help="PvE modunda insan sembolu"
    )
    play_cmd.add_argument(
        "--alpha-beta", action="store_true", help="Alpha-Beta budamasini etkinlestir"
    )

    bench_cmd = subparsers.add_parser(
        "benchmark", help="Minimax sure ve bellek benchmark testi calistir"
    )
    bench_cmd.add_argument(
        "--iterations", type=int, default=5, help="Olcum tekrar sayisi"
    )
    bench_cmd.add_argument(
        "--compare-alpha-beta",
        action="store_true",
        help="Saf Minimax ile Alpha-Beta budamali Minimax'i karsilastir",
    )
    bench_cmd.add_argument(
        "--json", action="store_true", help="Ciktiyi JSON formatinda yazdir"
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "serve":
        run_server(host=args.host, port=args.port)
        return 0
    if args.command == "play":
        return _run_interactive_cli(
            mode=GameMode(args.mode),
            human_mark=Mark(args.mark),
            use_alpha_beta=args.alpha_beta,
        )
    if args.command == "benchmark":
        return _run_benchmark(
            iterations=args.iterations,
            compare_alpha_beta=args.compare_alpha_beta,
            as_json=args.json,
        )
    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
