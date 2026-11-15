"""
Bridge between SwissTournament GUI and FIDE Pairing Engine

This module converts between the GUI's tournament format and the 
pairing engine's format, then converts pairings back.
"""
from typing import List, Dict
from backend.engine.Player import Player as PairingPlayer
from backend.engine.TournamentState import TournamentState
from backend.engine.pair_round import pair_round
from backend.engine.Pairing import Pairing as PairingEngineResult
from backend.engine.UnpairableRoundError import UnpairableRoundError


def convert_to_pairing_format(tournament) -> TournamentState:
    """
    Convert SwissTournament to TournamentState for pairing engine.
    
    Args:
        tournament: SwissTournament instance from GUI
        
    Returns:
        TournamentState ready for pairing
    """
    pairing_players = []
    
    for gui_player in tournament.players.values():
        # Skip withdrawn players
        if tournament.is_withdrawn(gui_player.name):
            continue
            
        # Create pairing engine player
        pairing_player = PairingPlayer(
            name=gui_player.name,
            rating=gui_player.rating,
            sex=gui_player.sex,
            score=gui_player.score,
            tpn=gui_player.tpn,
            opponents=set(gui_player.opponents),
            colors=list(gui_player.colors),
            had_pairing_bye=gui_player.had_pairing_bye,
            had_forfeit_win=gui_player.had_forfeit_win
        )
        
        pairing_players.append(pairing_player)
    
    # Create tournament state
    state = TournamentState(
        name=tournament.name,
        round_number=tournament.current_round,
        players=pairing_players,
        initial_color=getattr(tournament, 'initial_color', None),
    )
    
    return state


def convert_pairings_to_gui_format(pairings: List[PairingEngineResult]) -> List[Dict]:
    """
    Convert pairing engine results to GUI game format.
    
    Args:
        pairings: List of Pairing objects from engine
        
    Returns:
        List of game dictionaries for GUI
    """
    gui_games = []
    
    for pairing in pairings:
        if pairing.black is None:
            # Bye game - automatically set result to 1-0
            game = {
                'white': pairing.white.name,
                'black': 'BYE',
                'result': '1-0'  # Bye games are automatic wins
            }
        else:
            # Regular game
            game = {
                'white': pairing.white.name,
                'black': pairing.black.name,
                'result': None
            }
        
        gui_games.append(game)
    
    return gui_games


def generate_pairings_for_gui(tournament) -> List[Dict]:
    """
    Main integration function: Generate pairings for GUI tournament.
    
    Args:
        tournament: SwissTournament instance
        
    Returns:
        List of game dictionaries ready for GUI
        
    Raises:
        UnpairableRoundError: If the round cannot be completed (a ValueError
            subclass, passed through unchanged; FIDE C.04.3 Art. 1.9.3)
        ValueError: If pairing fails or tournament state is invalid
    """
    # Validate tournament state
    active_players = [p for p in tournament.players.values() 
                     if not tournament.is_withdrawn(p.name)]
    
    if len(active_players) < 2:
        raise ValueError("Need at least 2 active players to generate pairings")
    
    # Convert to pairing format
    try:
        pairing_state = convert_to_pairing_format(tournament)
    except Exception as e:
        raise ValueError(f"Failed to convert tournament format: {e}")
    
    # Generate pairings
    try:
        pairings = pair_round(pairing_state)
    except UnpairableRoundError:
        # Already arbiter-facing (FIDE Art. 1.9.3); keep type and message.
        raise
    except Exception as e:
        raise ValueError(f"Pairing engine failed: {e}")
    
    if not pairings:
        raise ValueError("Pairing engine returned no pairings")
    
    # Convert back to GUI format
    try:
        gui_games = convert_pairings_to_gui_format(pairings)
    except Exception as e:
        raise ValueError(f"Failed to convert pairings to GUI format: {e}")
    
    return gui_games