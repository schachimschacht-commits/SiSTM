"""
FIDE Swiss Pairing System - Main Engine
Orchestrates the complete pairing process.
"""

# Miscellaneous Modules
import time
from typing import List, Set

# Own classes
from backend.engine.Player import Player
from backend.engine.Bracket import Bracket
from backend.engine.Pairing import Pairing
from backend.engine.TournamentState import TournamentState

# Own functions
from backend.engine.assign_bye import assign_bye
from backend.engine.build_scoregroups import build_scoregroups
from backend.engine.pair_bracket import pair_bracket
from backend.engine.get_initial_color import get_initial_color
from backend.engine import config
import random
from backend.engine.is_pairable import is_pairable
from itertools import combinations

def pair_round(state: TournamentState) -> List[Pairing]:
    if state.round_number == 1:
        config.initial_color = random.choice(['W', 'B'])
        print(f"Initial color is {config.initial_color}")
        state.recalculateTPN()
    print(f"\n{'='*60}")
    print(f"PAIRING ROUND {state.round_number}")
    print(f"{'='*60}")

    scoregroups = build_scoregroups(state.players)
    scores = sorted(scoregroups.keys(), reverse=True)
    
    unpaired: Set[Player] = set(state.get_unpaired_players())
    all_pairings: List[Pairing] = []
    pending_downfloaters: List[Player] = []

    # Handle odd number of players first
    if len(unpaired) % 2 != 0:
        bye_player = assign_bye(unpaired)
        print(f"Assigned bye to: {bye_player.name}")
        
        bye_player.had_pairing_bye = True
        unpaired.remove(bye_player)
        all_pairings.append(Pairing(white=bye_player, black=None))
    
    # Process each scoregroup from highest to lowest
    for i, score in enumerate(scores):
        print(f'\n--- Processing score group: {score} points ---')
        
        scoregroup_players = [p for p in scoregroups[score] if p in unpaired]
        
        if not scoregroup_players and not pending_downfloaters:
            continue
        
        # Create bracket
        bracket = Bracket(scoregroup_players, score)
        
        # Add downfloaters from previous bracket
        for floater in pending_downfloaters:
            print(f"Adding downfloater: {floater.name} (TPN {floater.tpn})")
            bracket.add_downfloater(floater)
        pending_downfloaters = []
        
        # C4
        # calculate downfloaters due to completion criterion and uneven
        # in case of uneven search for lowest tpn/score
        c4_start = time.perf_counter()

        remaining_players = [x for x in unpaired if x not in bracket.players]
        successFlag = False
        downfloatCandidates = []
        for i in range(0, len(bracket.players)+1):
            if not (i+len(remaining_players))%2 == 0:
                continue
            if i == 0:
                possible_candidates_for_downfloating = []
                if is_pairable(remaining_players) and is_pairable(bracket.players):
                    successFlag = True
            else:
                possible_candidates_for_downfloating = [list(c) for c in combinations(bracket.players, i)]
                for c in possible_candidates_for_downfloating:
                    if is_pairable(remaining_players+c) and is_pairable([p for p in bracket.players if p not in c]):
                        downfloatCandidates = downfloatCandidates + [c]
                        successFlag = True
            if successFlag:
                break
        if not successFlag:
            print(f"the C4 algortihm did not find suitable downfloaters")
        c4floater = []
        if successFlag and len(downfloatCandidates) == 0:
            print(f"C4 was very smart and saw that no downfloater is needed")
        if successFlag and len(downfloatCandidates) > 0:
            print(f"these are the candidates to downfloat due to C4:")
            print(downfloatCandidates)
            c4floater = sorted(downfloatCandidates, key = lambda p: (
                max(q.score for q in p), 
                sum(q.score for q in p),
                max(q.rating for q in p), 
                sum(q.rating for q in p),
                -min(q.tpn for q in p)
                ))[0]
            print("chosen floater(s)")
            print(c4floater)
            for p in c4floater:
                if p in bracket.downfloaters:
                    bracket.downfloaters.remove(p)
                if p in bracket.upfloaters:
                    bracket.upfloaters.remove(p)
                if p in bracket.players:
                    bracket.players.remove(p)
        
        print(f"  [C4] i={i} combos_tried={len(possible_candidates_for_downfloating)} "
              f"elapsed={time.perf_counter()-c4_start:.1f}s")

        # Pair the bracket
        # Sort bracket like this: bracket.sort_players()
        pairings, new_downfloaters, _ = pair_bracket(bracket)
        new_downfloaters = new_downfloaters + c4floater

        # Add pairings to results
        all_pairings.extend(pairings)
        
        # Remove paired players from unpaired set
        for pairing in pairings:
            if pairing.white in unpaired:
                unpaired.remove(pairing.white)
            if pairing.black and pairing.black in unpaired:
                unpaired.remove(pairing.black)
        
        # Carry downfloaters to next scoregroup
        pending_downfloaters = new_downfloaters

        if score == scores[-1] and pending_downfloaters:
            print(f"\n--- Final downfloaters remaining get a bye ---")
            for p in pending_downfloaters:
                print(f"Assigning bye to downfloater: {p.name} (TPN {p.tpn})")
                p.had_pairing_bye = True
                unpaired.remove(p)
                all_pairings.append(Pairing(white=p, black=None))
        
            if unpaired:
                print('Warning: Unpaired players remain after processing scoregroups:')
                print(', '.join([p.name for p in unpaired]))
    

    #sorting pairings
    pairings_with_players = [p for p in all_pairings if p.white and p.black]
    pairings_without_players = [p for p in all_pairings if not (p.white and p.black)]
    sorted_pairings = sorted(
        pairings_with_players,
        key=lambda pairing: (-max(pairing.white.score, pairing.black.score),
                            -(pairing.white.score + pairing.black.score),
                            min(pairing.white.tpn, pairing.black.tpn))
    )
    all_pairings = sorted_pairings + pairings_without_players

    print(f"\n{'='*60}")
    print(f"PAIRING COMPLETE: {len(all_pairings)} pairings generated")
    print(f"{'='*60}")
    
    return all_pairings