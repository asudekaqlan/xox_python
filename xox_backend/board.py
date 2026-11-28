"""Encapsulated 3x3 XOX board state and win/draw evaluation logic."""

from __future__ import annotations

from .models import GameStatus, Mark, Move

WINNING_LINES: tuple[tuple[tuple[int, int], tuple[int, int], tuple[int, int]], ...] = (
    # Rows
    ((0, 0), (0, 1), (0, 2)),
    ((1, 0), (1, 1), (1, 2)),
    ((2, 0), (2, 1), (2, 2)),
    # Columns
    ((0, 0), (1, 0), (2, 0)),
    ((0, 1), (1, 1), (2, 1)),
    ((0, 2), (1, 2), (2, 2)),
    # Diagonals
    ((0, 0), (1, 1), (2, 2)),
    ((0, 2), (1, 1), (2, 0)),
)


class InvalidMoveError(ValueError):
    """Raised when an illegal board move is attempted."""


class Board:
    """Represents a 3x3 Tic-Tac-Toe board with encapsulated grid state."""

    SIZE: int = 3

    def __init__(self) -> None:
        self._grid: list[list[Mark]] = [
            [Mark.EMPTY for _ in range(self.SIZE)] for _ in range(self.SIZE)
        ]
        self._move_count: int = 0
        self._winner: Mark = Mark.EMPTY
        self._winning_line: tuple[tuple[int, int], ...] | None = None

    @property
    def move_count(self) -> int:
        """Return total number of marks currently placed on the board."""
        return self._move_count

    @property
    def winner(self) -> Mark:
        """Return the winning mark, or Mark.EMPTY if none."""
        return self._winner

    @property
    def winning_line(self) -> list[tuple[int, int]] | None:
        """Return coordinates of the winning 3-in-a-row, if any."""
        return list(self._winning_line) if self._winning_line is not None else None

    @property
    def status(self) -> GameStatus:
        """Return the current game status derived from the board state."""
        if self._winner is Mark.X:
            return GameStatus.X_WINS
        if self._winner is Mark.O:
            return GameStatus.O_WINS
        if self.is_full():
            return GameStatus.DRAW
        return GameStatus.IN_PROGRESS

    def is_full(self) -> bool:
        """Return True when all 9 cells are occupied."""
        return self._move_count >= self.SIZE * self.SIZE

    def is_terminal(self) -> bool:
        """Return True if the game has ended in a win or draw."""
        return self._winner is not Mark.EMPTY or self.is_full()

    def get_cell(self, row: int, col: int) -> Mark:
        """Return the mark at (row, col) after bounds validation."""
        self._validate_bounds(row, col)
        return self._grid[row][col]

    def is_valid_move(self, row: int, col: int) -> bool:
        """Check whether (row, col) is inside the board and empty."""
        return (
            0 <= row < self.SIZE
            and 0 <= col < self.SIZE
            and self._grid[row][col] is Mark.EMPTY
        )

    def place_mark(self, row: int, col: int, mark: Mark) -> None:
        """Place X or O at (row, col) if valid and game is not terminal."""
        if mark is Mark.EMPTY:
            raise InvalidMoveError("Cannot place Mark.EMPTY on the board.")
        if self.is_terminal():
            raise InvalidMoveError("Cannot make a move after the game has ended.")
        self._validate_bounds(row, col)
        if self._grid[row][col] is not Mark.EMPTY:
            raise InvalidMoveError(f"Cell ({row}, {col}) is already occupied.")

        self._grid[row][col] = mark
        self._move_count += 1
        self._recompute_winner()

    def undo_mark(self, row: int, col: int) -> None:
        """Revert a cell back to empty (used by search algorithms)."""
        self._validate_bounds(row, col)
        if self._grid[row][col] is Mark.EMPTY:
            raise InvalidMoveError(f"Cell ({row}, {col}) is already empty.")
        self._grid[row][col] = Mark.EMPTY
        self._move_count -= 1
        self._winner = Mark.EMPTY
        self._winning_line = None

    def available_positions(self) -> list[tuple[int, int]]:
        """Return all empty (row, col) coordinates in row-major order."""
        return [
            (r, c)
            for r in range(self.SIZE)
            for c in range(self.SIZE)
            if self._grid[r][c] is Mark.EMPTY
        ]

    def available_moves(self, mark: Mark) -> list[Move]:
        """Return all legal Move objects for the given mark."""
        return [Move(row=r, col=c, mark=mark) for r, c in self.available_positions()]

    def reset(self) -> None:
        """Clear the board to its initial empty state."""
        for r in range(self.SIZE):
            for c in range(self.SIZE):
                self._grid[r][c] = Mark.EMPTY
        self._move_count = 0
        self._winner = Mark.EMPTY
        self._winning_line = None

    def clone(self) -> Board:
        """Create an independent deep copy of this board."""
        copy = Board()
        copy._grid = [row[:] for row in self._grid]
        copy._move_count = self._move_count
        copy._winner = self._winner
        copy._winning_line = self._winning_line
        return copy

    def to_list(self) -> list[list[str]]:
        """Export the board grid as a 3x3 list of string mark values."""
        return [[cell.value for cell in row] for row in self._grid]

    def _validate_bounds(self, row: int, col: int) -> None:
        if not (0 <= row < self.SIZE and 0 <= col < self.SIZE):
            raise InvalidMoveError(
                f"Coordinates ({row}, {col}) are out of bounds for 3x3 board."
            )

    def _recompute_winner(self) -> None:
        for line in WINNING_LINES:
            a, b, c = line
            mark = self._grid[a[0]][a[1]]
            if (
                mark is not Mark.EMPTY
                and mark is self._grid[b[0]][b[1]]
                and mark is self._grid[c[0]][c[1]]
            ):
                self._winner = mark
                self._winning_line = line
                return
        self._winner = Mark.EMPTY
        self._winning_line = None
