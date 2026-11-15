"""
FIDE Swiss Pairing System - Bracket Logic
Brackets are DYNAMIC working sets used for pairing.
"""
from typing import List
from backend.engine.Player import Player


class Bracket:
    """
    Dynamic bracket for pairing operations.
    
    A bracket starts from a scoregroup but can include floaters
    from higher or lower scoregroups as needed.
    """
    
    def __init__(self, players: List[Player], original_score: float):
        """
        Initialize bracket with players from a scoregroup.
        
        Args:
            players: Initial players (from a scoregroup)
            original_score: The score this bracket started from
        """
        self.players: List[Player] = list(players)  # Mutable copy
        self.original_score = original_score
        self.downfloaters: List[Player] = []  # Players floated down from higher scores
        self.upfloaters: List[Player] = []    # Players floated up from lower scores
    
    def is_even(self) -> bool:
        """Check if bracket has even number of players"""
        return len(self.players) % 2 == 0
    
    def add_downfloater(self, player: Player):
        """Add a player floated down from a higher scoregroup"""
        self.downfloaters.append(player)
        self.players.append(player)
    
    def add_upfloater(self, player: Player):
        """Add a player floated up from a lower scoregroup"""
        self.upfloaters.append(player)
        self.players.append(player)
    
    def get_available_for_float(self) -> List[Player]: # get_resident_players
        """
        Get players available to float down to next bracket.
        Returns lowest TPN players who aren't already floaters.
        """
        # In FIDE, we typically float the lowest-ranked (highest TPN)
        # from the original scoregroup members
        original_members = [p for p in self.players 
                          if p not in self.downfloaters 
                          and p not in self.upfloaters]
        
        if not original_members:
            return []
        
        # Return lowest ranked (highest TPN)
        return sorted(original_members, key=lambda p: p.tpn, reverse=True)
    
    def split_s1_s2(self) -> tuple[List[Player], List[Player]]:
        """
        Split bracket into S1 (top half) and S2 (bottom half) for pairing.
        S1 players are paired with S2 players.
        """
        if len(self.players) < 2:
            return [], []
        
        mid = len(self.players) // 2
        S1 = self.players[:mid]
        S2 = self.players[mid:]
        
        return S1, S2

    def has_legal_opponent(self, player):
        for other in self.players:
            if other is player:
                continue
            if player.has_played(other.name):
                continue
            # absolute color impossibility only
            # if not self.color_rules.allow(player, other):
            #     continue
            return True
        return False
    
    def __repr__(self):
        return (f"Bracket(score={self.original_score}, "
                f"players={len(self.players)}, "
                f"downfloats={len(self.downfloaters)}, "
                f"upfloats={len(self.upfloaters)})")
    
    def print_bracket(self):
        """Debug print of bracket contents"""
        print(f"\n{self}")
        S1, S2 = self.split_s1_s2()
        
        print("Players in bracket:")
        for i, p in enumerate(self.players, 1):
            float_mark = "↓" if p in self.downfloaters else "↑" if p in self.upfloaters else " "
            color_hist = ''.join(p.color_history[-4:]) if p.color_history else "----"
            print(f"  {i:2d}. {float_mark} TPN{p.tpn:2d} {p.name:15s} {p.rating:4d} [{color_hist}]")
        
        print(f"\nS1 (Top {len(S1)}):")
        for p in S1:
            float_mark = "↓" if p in self.downfloaters else "↑" if p in self.upfloaters else " "
            print(f"  {float_mark} TPN{p.tpn:2d} {p.name:15s} Opponents: {', '.join(p.opponents)}")
        print(f"S2 (Bottom {len(S2)}):")
        for p in S2:
            float_mark = "↓" if p in self.downfloaters else "↑" if p in self.upfloaters else " "
            print(f"  {float_mark} TPN{p.tpn:2d} {p.name:15s} Opponents: {', '.join(p.opponents)}")