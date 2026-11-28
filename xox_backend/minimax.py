"""Search strategies and Minimax algorithm implementation for XOX AI."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from .board import Board
from .models import Mark, Move


@dataclass(frozen=True, slots=True)
class SearchResult:
    """Result returned by an AI search strategy."""

    move: Move
    score: int
    nodes_visited: int
    algorithm: str
    used_alpha_beta: bool


class SearchStrategy(ABC):
    """Abstract base strategy for selecting an AI move."""

    @abstractmethod
    def find_best_move(self, board: Board, ai_mark: Mark) -> SearchResult:
        """Evaluate the board and return the optimal Move for ai_mark."""


class MinimaxStrategy(SearchStrategy):
    """Optimal Minimax search with optional Alpha-Beta pruning.

    Uses depth-adjusted terminal scoring (10 - depth for AI win, depth - 10
    for opponent win) so the AI wins as fast as possible and delays losses.
    """

    WIN_SCORE: int = 10
    NEG_INF: int = -10_000
    POS_INF: int = 10_000

    def __init__(self, use_alpha_beta: bool = False) -> None:
        self._use_alpha_beta = use_alpha_beta

    @property
    def use_alpha_beta(self) -> bool:
        """Return whether Alpha-Beta pruning is enabled."""
        return self._use_alpha_beta

    def find_best_move(self, board: Board, ai_mark: Mark) -> SearchResult:
        """Compute the optimal move on a cloned board without mutating input."""
        if ai_mark is Mark.EMPTY:
            raise ValueError("AI mark must be Mark.X or Mark.O.")
        if board.is_terminal():
            raise ValueError("Cannot search for a move on a terminal board.")

        search_board = board.clone()
        opponent_mark = ai_mark.opponent()
        nodes_visited = 0

        best_score = self.NEG_INF
        best_move: Move | None = None
        alpha = self.NEG_INF
        beta = self.POS_INF

        def minimax(depth: int, is_maximizing: bool, a: int, b: int) -> int:
            nonlocal nodes_visited
            nodes_visited += 1

            winner = search_board.winner
            if winner is ai_mark:
                return self.WIN_SCORE - depth
            if winner is opponent_mark:
                return depth - self.WIN_SCORE
            if search_board.is_full():
                return 0

            if is_maximizing:
                value = self.NEG_INF
                for row, col in search_board.available_positions():
                    search_board.place_mark(row, col, ai_mark)
                    score = minimax(depth + 1, False, a, b)
                    search_board.undo_mark(row, col)
                    if score > value:
                        value = score
                    if self._use_alpha_beta:
                        if value > a:
                            a = value
                        if b <= a:
                            break
                return value

            value = self.POS_INF
            for row, col in search_board.available_positions():
                search_board.place_mark(row, col, opponent_mark)
                score = minimax(depth + 1, True, a, b)
                search_board.undo_mark(row, col)
                if score < value:
                    value = score
                if self._use_alpha_beta:
                    if value < b:
                        b = value
                    if b <= a:
                        break
            return value

        for row, col in search_board.available_positions():
            search_board.place_mark(row, col, ai_mark)
            move_score = minimax(0, False, alpha, beta)
            search_board.undo_mark(row, col)

            if move_score > best_score:
                best_score = move_score
                best_move = Move(row=row, col=col, mark=ai_mark)

            if self._use_alpha_beta and move_score > alpha:
                alpha = move_score

        if best_move is None:
            raise RuntimeError("Minimax failed to find a valid move.")

        return SearchResult(
            move=best_move,
            score=best_score,
            nodes_visited=nodes_visited,
            algorithm="minimax_alpha_beta" if self._use_alpha_beta else "minimax",
            used_alpha_beta=self._use_alpha_beta,
        )
