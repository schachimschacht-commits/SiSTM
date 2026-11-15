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
from backend.engine.can_complete_round import can_complete_round
from backend.engine.UnpairableRoundError import UnpairableRoundError
from itertools import combinations

def pair_round(state: TournamentState) -> List[Pairing]:
    """
    Pair one round.

    Returns:
        All pairings for the round; a bye is a Pairing with black=None.

    Raises:
        UnpairableRoundError: if the round-pairing cannot be completed.
            FIDE C.04.3 Art. 1.9.3 leaves that case to the Chief Arbiter,
            so the engine never hands out extra or repeated byes instead
            (C2 / Art. 2.1.2, Art. 1.9.1).
    """
    # Art. 5.1: the initial colour is drawn once before round 1. Use the
    # caller's drawn colour if given (persisted by SwissTournament); draw
    # here only for engine-only callers that don't supply one.
    if state.initial_color is not None:
        config.initial_color = state.initial_color
    if state.round_number == 1:
        if state.initial_color is None:
            config.initial_color = random.choice(['W', 'B'])
            state.initial_color = config.initial_color
        print(f"Initial color is {config.initial_color}")
        state.recalculateTPN()
    print(f"\n{'='*60}")
    print(f"PAIRING ROUND {state.round_number}")
    print(f"{'='*60}")

    # Art. 1.9.3 / C4 (Art. 2.2.1): stop early if no complete legal
    # round-pairing exists at all, instead of failing somewhere inside.
    players_to_pair = state.get_unpaired_players()
    if not can_complete_round(players_to_pair):
        print("No complete round-pairing satisfies the absolute criteria (Art. 1.9.3)")
        raise UnpairableRoundError(
            round_number=state.round_number,
            unpaired=[p.name for p in players_to_pair],
            legal_pairing_exists=False,
        )

    scoregroups = build_scoregroups(state.players)
    scores = sorted(scoregroups.keys(), reverse=True)

    unpaired: Set[Player] = set(players_to_pair)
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
        try:
            pairings, new_downfloaters, _ = pair_bracket(bracket)
        except ValueError as e:
            # Candidate generation gave up ("Big Problem, not pairable",
            # NEXT_STEPS.md P0-3) although the up-front check proved a legal
            # round-pairing exists. Report it to the arbiter (Art. 1.9.3).
            print(f"Bracket pairing failed: {e}")
            raise UnpairableRoundError(
                round_number=state.round_number,
                unpaired=sorted(p.name for p in unpaired),
                legal_pairing_exists=True,
            ) from e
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

    # Art. 1.9.1: everyone except the single bye assignee (already handled
    # above) must be paired. Leftover players used to receive extra byes
    # here, which broke C2 (Art. 2.1.2) and handed out free points. The
    # up-front check proved a legal pairing exists, so a leftover means the
    # engine failed to find it: report it to the arbiter (Art. 1.9.3).
    if unpaired:
        leftover_names = sorted(p.name for p in unpaired)
        print('Unpaired players remain after processing scoregroups:')
        print(', '.join(leftover_names))
        raise UnpairableRoundError(
            round_number=state.round_number,
            unpaired=leftover_names,
            legal_pairing_exists=True,
        )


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