"""
FIDE Swiss Pairing System - Core Data Models
"""
from dataclasses import dataclass
from backend.engine.Player import Player

# Option 1: Make black optional
@dataclass
class Pairing:
    white: Player
    black: Player | None = None  # Allow None for byes
    
    def __repr__(self):
        if self.black is None:
            return f"{self.white.name} (BYE)"
        return f"{self.white.name} (W) vs {self.black.name} (B)"