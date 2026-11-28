"""Domain models, enums, and immutable value objects for the XOX game."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any


class Mark(str, Enum):
    """Cell mark representing a player symbol or an empty cell."""

    EMPTY = ""
    X = "X"
    O = "O"

    def opponent(self) -> Mark:
        """Return the opposing mark for X or O."""
        if self is Mark.X:
            return Mark.O
        if self is Mark.O:
            return Mark.X
        raise ValueError("EMPTY mark has no opponent.")


class GameStatus(str, Enum):
    """Lifecycle status of an XOX match."""

    IN_PROGRESS = "in_progress"
    X_WINS = "x_wins"
    O_WINS = "o_wins"
    DRAW = "draw"


class GameMode(str, Enum):
    """Supported match modes."""

    PVP = "pvp"
    PVE = "pve"


class PlayerType(str, Enum):
    """Kind of player controlling a mark."""

    HUMAN = "human"
    AI = "ai"


@dataclass(frozen=True, slots=True)
class Move:
    """Immutable representation of a single board placement."""

    row: int
    col: int
    mark: Mark

    def to_dict(self) -> dict[str, Any]:
        """Serialize move to a JSON-compatible dictionary."""
        return {
            "row": self.row,
            "col": self.col,
            "mark": self.mark.value,
        }


@dataclass(frozen=True, slots=True)
class MoveMetrics:
    """Performance and resource telemetry recorded for a move calculation."""

    elapsed_ns: int
    elapsed_ms: float
    nodes_visited: int
    algorithm: str
    used_alpha_beta: bool
    current_memory_bytes: int | None = None
    peak_memory_bytes: int | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize metrics to a JSON-compatible dictionary."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class GameStateSnapshot:
    """Serializable snapshot of the current game state."""

    game_id: str
    mode: GameMode
    status: GameStatus
    current_turn: Mark
    board: list[list[str]]
    winning_line: list[tuple[int, int]] | None
    move_count: int
    move_history: list[Move]
    last_ai_metrics: MoveMetrics | None
    players: dict[str, str]

    def to_dict(self) -> dict[str, Any]:
        """Serialize snapshot to a JSON-compatible dictionary."""
        return {
            "game_id": self.game_id,
            "mode": self.mode.value,
            "status": self.status.value,
            "current_turn": self.current_turn.value,
            "board": self.board,
            "winning_line": (
                [list(coord) for coord in self.winning_line]
                if self.winning_line is not None
                else None
            ),
            "move_count": self.move_count,
            "move_history": [move.to_dict() for move in self.move_history],
            "last_ai_metrics": (
                self.last_ai_metrics.to_dict()
                if self.last_ai_metrics is not None
                else None
            ),
            "players": self.players,
        }
