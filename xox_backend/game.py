"""Game orchestrator and thread-safe session manager."""

from __future__ import annotations

import threading
import uuid

from .board import Board, InvalidMoveError
from .minimax import MinimaxStrategy
from .models import GameMode, GameStateSnapshot, GameStatus, Mark, Move, MoveMetrics
from .player import AIPlayer, HumanPlayer, Player


class GameError(ValueError):
    """Raised on invalid game-level actions such as moving out of turn."""


class Game:
    """Coordinates a single XOX match via Board and polymorphic Players."""

    def __init__(
        self,
        game_id: str | None = None,
        mode: GameMode = GameMode.PVE,
        human_mark: Mark = Mark.X,
        use_alpha_beta: bool = False,
        measure_memory: bool = False,
    ) -> None:
        if human_mark is Mark.EMPTY:
            raise GameError("human_mark must be X or O.")

        self._game_id = game_id or uuid.uuid4().hex[:12]
        self._mode = mode
        self._human_mark = human_mark
        self._use_alpha_beta = use_alpha_beta
        self._measure_memory = measure_memory
        self._board = Board()
        self._current_turn = Mark.X
        self._move_history: list[Move] = []
        self._last_ai_metrics: MoveMetrics | None = None
        self._players: dict[Mark, Player] = self._build_players()

    def _build_players(self) -> dict[Mark, Player]:
        if self._mode is GameMode.PVP:
            return {
                Mark.X: HumanPlayer(Mark.X, name="Player X"),
                Mark.O: HumanPlayer(Mark.O, name="Player O"),
            }

        ai_mark = self._human_mark.opponent()
        strategy = MinimaxStrategy(use_alpha_beta=self._use_alpha_beta)
        return {
            self._human_mark: HumanPlayer(self._human_mark, name="Human"),
            ai_mark: AIPlayer(
                ai_mark,
                strategy=strategy,
                measure_memory=self._measure_memory,
                name="Minimax AI",
            ),
        }

    @property
    def game_id(self) -> str:
        return self._game_id

    @property
    def mode(self) -> GameMode:
        return self._mode

    @property
    def board(self) -> Board:
        return self._board

    @property
    def current_turn(self) -> Mark:
        return self._current_turn

    @property
    def status(self) -> GameStatus:
        return self._board.status

    @property
    def current_player(self) -> Player:
        return self._players[self._current_turn]

    def make_human_move(self, row: int, col: int) -> Move:
        """Apply a human player's move at (row, col)."""
        if self._board.is_terminal():
            raise GameError("Game is already finished.")

        player = self.current_player
        if not isinstance(player, HumanPlayer):
            raise GameError(
                f"It is currently {player.mark.value} ({player.player_type.value})'s turn."
            )

        try:
            move, _ = player.choose_move(self._board, pending_coords=(row, col))
            self._board.place_mark(move.row, move.col, move.mark)
        except (ValueError, InvalidMoveError) as exc:
            raise GameError(str(exc)) from exc

        self._move_history.append(move)
        if not self._board.is_terminal():
            self._current_turn = self._current_turn.opponent()
        return move

    def make_ai_move(self) -> tuple[Move, MoveMetrics]:
        """Compute and apply the AI player's move for the current turn."""
        if self._board.is_terminal():
            raise GameError("Game is already finished.")

        player = self.current_player
        if not isinstance(player, AIPlayer):
            raise GameError(
                f"It is currently {player.mark.value} ({player.player_type.value})'s turn."
            )

        move, metrics = player.choose_move(self._board)
        self._board.place_mark(move.row, move.col, move.mark)
        self._move_history.append(move)
        self._last_ai_metrics = metrics
        if not self._board.is_terminal():
            self._current_turn = self._current_turn.opponent()
        return move, metrics

    def play_human_turn_and_respond(self, row: int, col: int) -> GameStateSnapshot:
        """Apply human move and automatically trigger AI reply if applicable."""
        self.make_human_move(row, col)
        if not self._board.is_terminal() and isinstance(self.current_player, AIPlayer):
            self.make_ai_move()
        return self.get_state()

    def reset(self) -> GameStateSnapshot:
        """Reset the match while keeping mode and player configuration."""
        self._board.reset()
        self._current_turn = Mark.X
        self._move_history.clear()
        self._last_ai_metrics = None
        return self.get_state()

    def get_state(self) -> GameStateSnapshot:
        """Return an immutable snapshot of the current match state."""
        return GameStateSnapshot(
            game_id=self._game_id,
            mode=self._mode,
            status=self._board.status,
            current_turn=self._current_turn,
            board=self._board.to_list(),
            winning_line=self._board.winning_line,
            move_count=self._board.move_count,
            move_history=list(self._move_history),
            last_ai_metrics=self._last_ai_metrics,
            players={
                mark.value: player.player_type.value
                for mark, player in self._players.items()
            },
        )


class GameNotFoundError(KeyError):
    """Raised when a requested game_id does not exist in GameManager."""


class GameManager:
    """Thread-safe registry managing active XOX game sessions."""

    def __init__(self) -> None:
        self._games: dict[str, Game] = {}
        self._lock = threading.Lock()

    def create_game(
        self,
        mode: GameMode = GameMode.PVE,
        human_mark: Mark = Mark.X,
        use_alpha_beta: bool = False,
        measure_memory: bool = False,
        auto_first_ai_move: bool = True,
    ) -> Game:
        """Create and store a new Game; optionally run opening AI move if human is O."""
        game = Game(
            mode=mode,
            human_mark=human_mark,
            use_alpha_beta=use_alpha_beta,
            measure_memory=measure_memory,
        )
        if auto_first_ai_move and isinstance(game.current_player, AIPlayer):
            game.make_ai_move()

        with self._lock:
            self._games[game.game_id] = game
        return game

    def get_game(self, game_id: str) -> Game:
        """Fetch an existing Game by ID or raise GameNotFoundError."""
        with self._lock:
            game = self._games.get(game_id)
        if game is None:
            raise GameNotFoundError(f"Game '{game_id}' was not found.")
        return game

    def delete_game(self, game_id: str) -> None:
        """Remove an existing Game session."""
        with self._lock:
            if game_id not in self._games:
                raise GameNotFoundError(f"Game '{game_id}' was not found.")
            del self._games[game_id]

    def list_game_ids(self) -> list[str]:
        """Return all active game IDs."""
        with self._lock:
            return list(self._games.keys())
