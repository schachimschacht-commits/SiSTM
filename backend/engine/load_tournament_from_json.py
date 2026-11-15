
from backend.engine.Player import Player
from backend.engine.TournamentState import TournamentState
import json


def load_tournament_from_json(filename: str) -> TournamentState:
    """
    Load tournament state from JSON file.
    
    Args:
        filename: Path to JSON file
        
    Returns:
        TournamentState initialized from JSON
    """
    with open(filename, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    # Create players
    players = []
    player_data = data['players']
    
    # Assign TPN based on initial rating order
    # TPN 1 = highest rated, TPN N = lowest rated
    sorted_names = sorted(player_data.keys(), 
                         key=lambda name: player_data[name]['rating'], 
                         reverse=True)
    
    tpn_map = {name: i+1 for i, name in enumerate(sorted_names)}
    
    for name, pdata in player_data.items():
        player = Player(
            name=name,
            rating=pdata['rating'],
            sex=pdata['sex'],
            score=pdata['score'],
            tpn=tpn_map[name],
            opponents=set(pdata['opponents']),
            color_history=list(pdata['colors']),
            had_pairing_bye='bye' in pdata['colors']
        )
        players.append(player)
    
    # Create tournament state
    state = TournamentState(
        name=data['name'],
        round_number=data['current_round'],  # Next round to pair
        players=players
    )
    
    return state