"""Zero-dependency HTTP/JSON REST API server for the XOX Python backend."""

from __future__ import annotations

import json
import platform
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

from .game import GameError, GameManager, GameNotFoundError
from .metrics import PerformanceMeasurer
from .models import GameMode, Mark


class XOXRequestHandler(BaseHTTPRequestHandler):
    """REST JSON handler backed by a shared GameManager instance."""

    server_version = "XOXPythonBackend/1.0"

    @property
    def manager(self) -> GameManager:
        return self.server.game_manager  # type: ignore[attr-defined]

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        if getattr(self.server, "quiet", False):
            return
        super().log_message(format, *args)

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        self._send_cors_headers()
        self.end_headers()

    def do_GET(self) -> None:
        path = urlparse(self.path).path.rstrip("/") or "/"
        parts = [segment for segment in path.split("/") if segment]

        if path == "/health":
            self._send_json(
                HTTPStatus.OK,
                {
                    "status": "ok",
                    "language": "python",
                    "version": platform.python_version(),
                    "active_games": len(self.manager.list_game_ids()),
                },
            )
            return

        if parts == ["api", "games"]:
            self._send_json(
                HTTPStatus.OK,
                {"games": self.manager.list_game_ids()},
            )
            return

        if len(parts) == 3 and parts[:2] == ["api", "games"]:
            self._handle_get_game(parts[2])
            return

        self._send_error_json(HTTPStatus.NOT_FOUND, "Endpoint not found.")

    def do_POST(self) -> None:
        path = urlparse(self.path).path.rstrip("/") or "/"
        parts = [segment for segment in path.split("/") if segment]

        try:
            body = self._read_json_body()
        except ValueError as exc:
            self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
            return

        if parts == ["api", "games"]:
            self._handle_create_game(body)
            return

        if parts == ["api", "benchmark"]:
            self._handle_benchmark(body)
            return

        if len(parts) == 4 and parts[:2] == ["api", "games"]:
            game_id, action = parts[2], parts[3]
            if action == "move":
                self._handle_move(game_id, body)
                return
            if action == "ai-move":
                self._handle_ai_move(game_id)
                return
            if action == "reset":
                self._handle_reset(game_id, body)
                return

        self._send_error_json(HTTPStatus.NOT_FOUND, "Endpoint not found.")

    def do_DELETE(self) -> None:
        path = urlparse(self.path).path.rstrip("/") or "/"
        parts = [segment for segment in path.split("/") if segment]

        if len(parts) == 3 and parts[:2] == ["api", "games"]:
            game_id = parts[2]
            try:
                self.manager.delete_game(game_id)
            except GameNotFoundError as exc:
                self._send_error_json(HTTPStatus.NOT_FOUND, str(exc))
                return
            self._send_json(HTTPStatus.OK, {"deleted": game_id})
            return

        self._send_error_json(HTTPStatus.NOT_FOUND, "Endpoint not found.")

    def _handle_create_game(self, body: dict[str, Any]) -> None:
        try:
            mode = GameMode(str(body.get("mode", "pve")).lower())
            human_mark_raw = str(body.get("human_mark", "X")).upper()
            if human_mark_raw not in ("X", "O"):
                raise ValueError("human_mark must be 'X' or 'O'.")
            human_mark = Mark(human_mark_raw)
            use_alpha_beta = bool(body.get("use_alpha_beta", False))
            measure_memory = bool(body.get("measure_memory", False))
            auto_first_ai_move = bool(body.get("auto_first_ai_move", True))
        except ValueError as exc:
            self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
            return

        game = self.manager.create_game(
            mode=mode,
            human_mark=human_mark,
            use_alpha_beta=use_alpha_beta,
            measure_memory=measure_memory,
            auto_first_ai_move=auto_first_ai_move,
        )
        self._send_json(HTTPStatus.CREATED, game.get_state().to_dict())

    def _handle_get_game(self, game_id: str) -> None:
        try:
            game = self.manager.get_game(game_id)
        except GameNotFoundError as exc:
            self._send_error_json(HTTPStatus.NOT_FOUND, str(exc))
            return
        self._send_json(HTTPStatus.OK, game.get_state().to_dict())

    def _handle_move(self, game_id: str, body: dict[str, Any]) -> None:
        try:
            game = self.manager.get_game(game_id)
        except GameNotFoundError as exc:
            self._send_error_json(HTTPStatus.NOT_FOUND, str(exc))
            return

        if "row" not in body or "col" not in body:
            self._send_error_json(
                HTTPStatus.BAD_REQUEST, "Request body must include integer 'row' and 'col'."
            )
            return

        row = body["row"]
        col = body["col"]
        if isinstance(row, bool) or isinstance(col, bool) or not isinstance(row, int) or not isinstance(col, int):
            self._send_error_json(
                HTTPStatus.BAD_REQUEST, "'row' and 'col' must be integers."
            )
            return

        auto_ai = bool(body.get("auto_ai", True))
        try:
            if auto_ai:
                snapshot = game.play_human_turn_and_respond(row, col)
            else:
                game.make_human_move(row, col)
                snapshot = game.get_state()
        except GameError as exc:
            self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
            return

        self._send_json(HTTPStatus.OK, snapshot.to_dict())

    def _handle_ai_move(self, game_id: str) -> None:
        try:
            game = self.manager.get_game(game_id)
            game.make_ai_move()
        except GameNotFoundError as exc:
            self._send_error_json(HTTPStatus.NOT_FOUND, str(exc))
            return
        except GameError as exc:
            self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
            return
        self._send_json(HTTPStatus.OK, game.get_state().to_dict())

    def _handle_reset(self, game_id: str, body: dict[str, Any]) -> None:
        try:
            game = self.manager.get_game(game_id)
        except GameNotFoundError as exc:
            self._send_error_json(HTTPStatus.NOT_FOUND, str(exc))
            return

        snapshot = game.reset()
        auto_first_ai_move = bool(body.get("auto_first_ai_move", True))
        if auto_first_ai_move and game.mode is GameMode.PVE and game.current_player.player_type.value == "ai":
            game.make_ai_move()
            snapshot = game.get_state()
        self._send_json(HTTPStatus.OK, snapshot.to_dict())

    def _handle_benchmark(self, body: dict[str, Any]) -> None:
        iterations = body.get("iterations", 5)
        if isinstance(iterations, bool) or not isinstance(iterations, int) or not (1 <= iterations <= 1000):
            self._send_error_json(
                HTTPStatus.BAD_REQUEST, "'iterations' must be an integer between 1 and 1000."
            )
            return

        use_alpha_beta = bool(body.get("use_alpha_beta", False))
        measure_memory = bool(body.get("measure_memory", True))
        result = PerformanceMeasurer.run_empty_board_benchmark(
            iterations=iterations,
            use_alpha_beta=use_alpha_beta,
            measure_memory=measure_memory,
        )
        self._send_json(HTTPStatus.OK, result.to_dict())

    def _read_json_body(self) -> dict[str, Any]:
        length_header = self.headers.get("Content-Length")
        if not length_header:
            return {}
        try:
            length = int(length_header)
        except ValueError as exc:
            raise ValueError("Invalid Content-Length header.") from exc
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON payload: {exc.msg}") from exc
        if not isinstance(data, dict):
            raise ValueError("JSON payload must be an object.")
        return data

    def _send_cors_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _send_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
        encoded = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self._send_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def _send_error_json(self, status: HTTPStatus, message: str) -> None:
        self._send_json(status, {"error": message, "status": status.value})


class XOXHTTPServer(ThreadingHTTPServer):
    """Threaded HTTP server carrying a GameManager instance."""

    def __init__(
        self,
        server_address: tuple[str, int],
        game_manager: GameManager | None = None,
        quiet: bool = False,
    ) -> None:
        self.game_manager = game_manager or GameManager()
        self.quiet = quiet
        super().__init__(server_address, XOXRequestHandler)


def run_server(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Start the blocking XOX REST API server."""
    server = XOXHTTPServer((host, port))
    print(f"XOX Python Backend listening on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down XOX server...")
    finally:
        server.server_close()
