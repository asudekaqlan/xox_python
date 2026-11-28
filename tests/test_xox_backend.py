"""Comprehensive unit and HTTP integration tests for xox_backend."""

from __future__ import annotations

import json
import threading
import unittest
import urllib.error
import urllib.request

from xox_backend import (
    AIPlayer,
    Board,
    Game,
    GameManager,
    GameMode,
    GameStatus,
    HumanPlayer,
    Mark,
    MinimaxStrategy,
    PerformanceMeasurer,
)
from xox_backend.board import InvalidMoveError
from xox_backend.game import GameError
from xox_backend.server import XOXHTTPServer


class TestBoard(unittest.TestCase):
    def test_initial_state(self) -> None:
        board = Board()
        self.assertEqual(board.status, GameStatus.IN_PROGRESS)
        self.assertEqual(board.move_count, 0)
        self.assertEqual(len(board.available_positions()), 9)
        self.assertIsNone(board.winning_line)

    def test_win_detection_row_col_diag(self) -> None:
        # Row win
        b_row = Board()
        for c in range(3):
            b_row.place_mark(1, c, Mark.X)
        self.assertEqual(b_row.status, GameStatus.X_WINS)
        self.assertEqual(b_row.winning_line, [(1, 0), (1, 1), (1, 2)])

        # Diagonal win
        b_diag = Board()
        b_diag.place_mark(0, 2, Mark.O)
        b_diag.place_mark(1, 1, Mark.O)
        b_diag.place_mark(2, 0, Mark.O)
        self.assertEqual(b_diag.status, GameStatus.O_WINS)
        self.assertEqual(b_diag.winning_line, [(0, 2), (1, 1), (2, 0)])

    def test_draw_detection(self) -> None:
        board = Board()
        moves = [
            (0, 0, Mark.X), (0, 1, Mark.O), (0, 2, Mark.X),
            (1, 0, Mark.X), (1, 1, Mark.O), (1, 2, Mark.O),
            (2, 0, Mark.O), (2, 1, Mark.X), (2, 2, Mark.X),
        ]
        for r, c, m in moves:
            board.place_mark(r, c, m)
        self.assertEqual(board.status, GameStatus.DRAW)
        self.assertTrue(board.is_terminal())

    def test_invalid_moves_raise(self) -> None:
        board = Board()
        board.place_mark(0, 0, Mark.X)
        with self.assertRaises(InvalidMoveError):
            board.place_mark(0, 0, Mark.O)
        with self.assertRaises(InvalidMoveError):
            board.place_mark(3, 0, Mark.O)
        with self.assertRaises(InvalidMoveError):
            board.place_mark(0, 1, Mark.EMPTY)


class TestMinimax(unittest.TestCase):
    def test_ai_takes_immediate_win(self) -> None:
        board = Board()
        board.place_mark(0, 0, Mark.O)
        board.place_mark(0, 1, Mark.O)
        board.place_mark(1, 0, Mark.X)
        board.place_mark(2, 2, Mark.X)

        result = MinimaxStrategy(use_alpha_beta=False).find_best_move(board, Mark.O)
        self.assertEqual((result.move.row, result.move.col), (0, 2))
        self.assertGreater(result.score, 0)

    def test_ai_blocks_opponent_immediate_win(self) -> None:
        board = Board()
        board.place_mark(0, 0, Mark.X)
        board.place_mark(1, 1, Mark.X)
        board.place_mark(0, 2, Mark.O)

        result = MinimaxStrategy(use_alpha_beta=True).find_best_move(board, Mark.O)
        self.assertEqual((result.move.row, result.move.col), (2, 2))

    def test_alpha_beta_pruning_reduces_nodes_and_matches_score(self) -> None:
        board = Board()
        board.place_mark(0, 0, Mark.X)

        pure = MinimaxStrategy(use_alpha_beta=False).find_best_move(board, Mark.O)
        ab = MinimaxStrategy(use_alpha_beta=True).find_best_move(board, Mark.O)

        self.assertEqual(pure.score, ab.score)
        self.assertLess(ab.nodes_visited, pure.nodes_visited)

    def test_ai_vs_ai_always_draws(self) -> None:
        board = Board()
        ai_x = AIPlayer(Mark.X, strategy=MinimaxStrategy(use_alpha_beta=True))
        ai_o = AIPlayer(Mark.O, strategy=MinimaxStrategy(use_alpha_beta=True))
        turn = ai_x

        while not board.is_terminal():
            move, metrics = turn.choose_move(board)
            self.assertGreater(metrics.nodes_visited, 0)
            self.assertGreaterEqual(metrics.elapsed_ns, 0)
            board.place_mark(move.row, move.col, move.mark)
            turn = ai_o if turn is ai_x else ai_x

        self.assertEqual(board.status, GameStatus.DRAW)


class TestGameAndMetrics(unittest.TestCase):
    def test_pvp_flow(self) -> None:
        game = Game(mode=GameMode.PVP)
        game.make_human_move(0, 0)
        game.make_human_move(1, 0)
        game.make_human_move(0, 1)
        game.make_human_move(1, 1)
        game.make_human_move(0, 2)

        snapshot = game.get_state()
        self.assertEqual(snapshot.status, GameStatus.X_WINS)
        self.assertEqual(snapshot.move_count, 5)
        with self.assertRaises(GameError):
            game.make_human_move(2, 2)

    def test_pve_human_and_ai_turn(self) -> None:
        game = Game(mode=GameMode.PVE, human_mark=Mark.X, use_alpha_beta=True, measure_memory=True)
        self.assertIsInstance(game.current_player, HumanPlayer)

        snapshot = game.play_human_turn_and_respond(1, 1)
        self.assertEqual(snapshot.move_count, 2)
        self.assertIsNotNone(snapshot.last_ai_metrics)
        assert snapshot.last_ai_metrics is not None
        self.assertIsNotNone(snapshot.last_ai_metrics.peak_memory_bytes)

    def test_benchmark_runner(self) -> None:
        result = PerformanceMeasurer.run_empty_board_benchmark(
            iterations=2, use_alpha_beta=True, measure_memory=True
        )
        self.assertEqual(result.language, "python")
        self.assertEqual(result.iterations, 2)
        self.assertGreater(result.nodes_visited_per_run, 0)
        self.assertIsNotNone(result.peak_memory_bytes)


class TestHTTPServer(unittest.TestCase):
    def setUp(self) -> None:
        self.manager = GameManager()
        self.server = XOXHTTPServer(("127.0.0.1", 0), game_manager=self.manager, quiet=True)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def _request(
        self, method: str, path: str, payload: dict | None = None
    ) -> tuple[int, dict]:
        url = f"http://127.0.0.1:{self.port}{path}"
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {"Content-Type": "application/json"} if payload is not None else {}
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            with err:
                return err.code, json.loads(err.read().decode("utf-8"))

    def test_full_http_game_lifecycle(self) -> None:
        status, health = self._request("GET", "/health")
        self.assertEqual(status, 200)
        self.assertEqual(health["language"], "python")

        status, created = self._request(
            "POST",
            "/api/games",
            {"mode": "pve", "human_mark": "X", "use_alpha_beta": True, "measure_memory": True},
        )
        self.assertEqual(status, 201)
        game_id = created["game_id"]

        status, after_move = self._request(
            "POST",
            f"/api/games/{game_id}/move",
            {"row": 1, "col": 1},
        )
        self.assertEqual(status, 200)
        self.assertEqual(after_move["move_count"], 2)
        self.assertIsNotNone(after_move["last_ai_metrics"])

        # Duplicate move on (1, 1) must fail cleanly with 400
        status, err = self._request(
            "POST",
            f"/api/games/{game_id}/move",
            {"row": 1, "col": 1},
        )
        self.assertEqual(status, 400)
        self.assertIn("error", err)

        status, reset_state = self._request("POST", f"/api/games/{game_id}/reset", {})
        self.assertEqual(status, 200)
        self.assertEqual(reset_state["move_count"], 0)

        status, deleted = self._request("DELETE", f"/api/games/{game_id}")
        self.assertEqual(status, 200)
        self.assertEqual(deleted["deleted"], game_id)

    def test_http_benchmark_endpoint(self) -> None:
        status, data = self._request(
            "POST",
            "/api/benchmark",
            {"iterations": 2, "use_alpha_beta": True, "measure_memory": True},
        )
        self.assertEqual(status, 200)
        self.assertEqual(data["language"], "python")
        self.assertEqual(data["iterations"], 2)


if __name__ == "__main__":
    unittest.main()
