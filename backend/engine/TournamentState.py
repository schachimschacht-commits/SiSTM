"""
FIDE Swiss Pairing System - Core Data Models
"""
from dataclasses import dataclass
from typing import List
from backend.engine.Player import Player

@dataclass
class TournamentState:
    """Complete tournament state"""
    name: str
    round_number: int
    players: List[Player]
    # FIDE C.04.3 Art. 5.1 initial colour ('W'/'B'), if already drawn.
    initial_color: str | None = None
    
    def get_unpaired_players(self) -> List[Player]:
        """Get all players who need to be paired"""
        return [p for p in self.players if p.name != 'BYE']
    
    def __repr__(self):
        return f"Tournament({self.name}, Round {self.round_number}, {len(self.players)} players)"
    
    def recalculateTPN(self):
        self.players = sorted(self.players, key = lambda p: (-p.rating, p.name))
        for i, p in enumerate(self.players):
            p.tpn = i+1
