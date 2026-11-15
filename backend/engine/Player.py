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
        Returns the current color streak over games actually played.

        Rounds without a colour ('bye' entries, including late-entry
        padding) are skipped, as FIDE colour history ignores unplayed
        rounds: W, bye, W counts as two Whites in a row.

        Returns: (color, length) - e.g., ('W', 2) means 2 whites in a row;
        ('', 0) if no game has been played yet.
        """
        played_colors = [c for c in self.colors if c != 'bye']
        if not played_colors:
            return ('', 0)

        last_color = played_colors[-1]
        streak = 0
        for color in reversed(played_colors):
            if color != last_color:
                break
            streak += 1

        return (last_color, streak)
    
    def has_played(self, opponent_name: str) -> bool:
        """Check if player has played against opponent"""
        return opponent_name in self.opponents
    
    def __repr__(self):
        return f"Player({self.name}, {self.rating}, {self.score})"
    
    def __hash__(self):
        return hash(self.name)
