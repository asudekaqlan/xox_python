"""XOX (Tic-Tac-Toe) OOP Python Backend Package."""

from .board import Board
from .game import Game, GameManager
from .metrics import BenchmarkResult, PerformanceMeasurer
from .minimax import MinimaxStrategy, SearchResult, SearchStrategy
from .models import (
    GameMode,
    GameStateSnapshot,
    GameStatus,
    Mark,
    Move,
    MoveMetrics,
    PlayerType,
)
from .player import AIPlayer, HumanPlayer, Player

__all__ = [
    "AIPlayer",
    "BenchmarkResult",
    "Board",
    "Game",
    "GameManager",
    "GameMode",
    "GameStateSnapshot",
    "GameStatus",
    "HumanPlayer",
    "Mark",
    "MinimaxStrategy",
    "Move",
    "MoveMetrics",
    "PerformanceMeasurer",
    "Player",
    "PlayerType",
    "SearchResult",
    "SearchStrategy",
]
