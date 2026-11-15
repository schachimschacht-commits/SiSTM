"""
FIDE Swiss Pairing System - Scoregroup Construction
Scoregroups are STATIC classifications by score, sorted by TPN.
"""
from collections import defaultdict
from typing import Dict, List
from backend.engine.Player import Player


def build_scoregroups(players: List[Player]) -> Dict[float, List[Player]]:
    """
    Build static scoregroups from current standings.
    
    Groups players by score, sorted by TPN within each group.
    These groups are immutable during the pairing process.
    
    Args:
        players: List of all players to pair
        
    Returns:
        Dictionary mapping score -> list of players (sorted by TPN)
    """
    groups = defaultdict(list)
    
    for player in players:
        groups[player.score].append(player)
    
    # Sort each group by TPN (lower TPN = higher priority)
    for score in groups:
        groups[score].sort(key=lambda p: p.tpn)
    
    # Return as regular dict, sorted by score descending
    return dict(sorted(groups.items(), reverse=True))