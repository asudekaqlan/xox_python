"""Player hierarchy demonstrating OOP abstraction, inheritance, and polymorphism."""

from __future__ import annotations

from abc import ABC, abstractmethod

from .board import Board
from .metrics import PerformanceMeasurer
from .minimax import MinimaxStrategy, SearchStrategy
from .models import Mark, Move, MoveMetrics, PlayerType


class Player(ABC):
    """Abstract base class for all XOX players."""

    def __init__(self, mark: Mark, name: str | None = None) -> None:
        if mark is Mark.EMPTY:
            raise ValueError("Player mark must be X or O.")
        self._mark = mark
        self._name = name or f"Player {mark.value}"

    @property
    def mark(self) -> Mark:
        """Return the mark (X or O) assigned to this player."""
        return self._mark

    @property
    def name(self) -> str:
        """Return the human-readable player name."""
        return self._name

    @property
    @abstractmethod
    def player_type(self) -> PlayerType:
        """Return whether this player is HUMAN or AI."""

    @abstractmethod
    def choose_move(
        self,
        board: Board,
        pending_coords: tuple[int, int] | None = None,
    ) -> tuple[Move, MoveMetrics | None]:
        """Select a move for the given board state."""


class HumanPlayer(Player):
    """Human player whose move coordinates are supplied externally."""

    @property
    def player_type(self) -> PlayerType:
        return PlayerType.HUMAN

    def choose_move(
        self,
        board: Board,
        pending_coords: tuple[int, int] | None = None,
    ) -> tuple[Move, MoveMetrics | None]:
        if pending_coords is None:
            raise ValueError("HumanPlayer requires (row, col) coordinates.")
        row, col = pending_coords
        if not board.is_valid_move(row, col):
            raise ValueError(f"Cell ({row}, {col}) is not a valid move.")
        return Move(row=row, col=col, mark=self._mark), None


class AIPlayer(Player):
    """Computer player powered by a pluggable SearchStrategy (default: Minimax)."""

    def __init__(
        self,
        mark: Mark,
        strategy: SearchStrategy | None = None,
        measure_memory: bool = False,
        name: str | None = None,
    ) -> None:
        super().__init__(mark=mark, name=name or f"Minimax AI ({mark.value})")
        self._strategy: SearchStrategy = strategy or MinimaxStrategy()
        self._measure_memory = measure_memory

    @property
    def player_type(self) -> PlayerType:
        return PlayerType.AI

    @property
    def strategy(self) -> SearchStrategy:
        """Return the active search strategy."""
        return self._strategy

    def choose_move(
        self,
        board: Board,
        pending_coords: tuple[int, int] | None = None,
    ) -> tuple[Move, MoveMetrics]:
        del pending_coords  # Unused for AI players.
        result, metrics = PerformanceMeasurer.measure_search(
            lambda: self._strategy.find_best_move(board, self._mark),
            measure_memory=self._measure_memory,
        )
        return result.move, metrics
