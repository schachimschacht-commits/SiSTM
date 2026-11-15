"""
FIDE Swiss Pairing System - Core Data Models
"""
from dataclasses import dataclass, field
from typing import List


@dataclass
class Player:
    """Represents a player in the tournament"""
    name: str
    rating: int
    sex: str
    score: float
    tpn: int  # Tournament Pairing Number (initial ranking)
    buchholz: float = 0.0
    sum_points: float = 0.0
    opponents: List[str] = field(default_factory=list)
    colors: List[str] = field(default_factory=list)  # 'W', 'B', or 'bye'
    had_pairing_bye: bool = False
    had_forfeit_win: bool = False
    late_entry_missed_rounds: int = 0
    
    def color_preference(self) -> int:
        """
        Calculate color preference.
        Returns: positive = prefers white, negative = prefers black, 0 = equal
        """
        if not self.colors:
            return 0
        
        white_count = self.colors.count('W')
        black_count = self.colors.count('B')
        return black_count - white_count
    
    def color_streak(self) -> tuple[str, int]:
        """
        Returns the current color streak.
        Returns: (color, length) - e.g., ('W', 2) means 2 whites in a row
        """
        if not self.colors:
            return ('', 0)
        
        last_color = self.colors[-1]
        if last_color == 'bye':
            if len(self.colors) < 2:
                return ('', 0)
            last_color = self.colors[-2]
        
        streak = 1
        for i in range(len(self.colors) - 2, -1, -1):
            if self.colors[i] == last_color:
                streak += 1
            elif self.colors[i] != 'bye':
                break
        
        return (last_color, streak)
    
    def has_played(self, opponent_name: str) -> bool:
        """Check if player has played against opponent"""
        return opponent_name in self.opponents
    
    def __repr__(self):
        return f"Player({self.name}, {self.rating}, {self.score})"
    
    def __hash__(self):
        return hash(self.name)
