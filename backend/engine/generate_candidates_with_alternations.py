from typing import Iterator, Tuple, List

from backend.engine.Bracket import Bracket
from backend.engine.Player import Player

from backend.engine.generate_transpositions import generate_transpositions
from backend.engine.generate_exchanges import generate_exchanges


def generate_candidates_with_alternations(bracket: Bracket) -> Iterator[Tuple[List[Tuple[Player, Player]], str]]:
    """
    Generate pairing candidates with transpositions and exchanges.
    
    FIDE Article 3.6: For homogeneous brackets:
    1. Try all transpositions of S2
    2. If no valid pairing, do an exchange and restart transpositions
    
    Args:
        bracket: The bracket to generate pairings for
        
    Yields:
        (candidate, method) tuples where method describes what was altered
    """
    if len(bracket.players) < 2:
        return
    if not bracket.is_even():
        print(f"Bracket must have at least 2 players and be even to generate candidates.")
        return
        raise ValueError("Bracket must have at least 2 players and be even to generate candidates.")
    
    resident_players = sorted(bracket.get_available_for_float(), key = lambda p: (-p.tpn))
    
    if len(bracket.downfloaters) > len(resident_players):
        print(resident_players)
        print(bracket.downfloaters)
        raise ValueError("Big Problem, not pairable")

    if len(bracket.players) == len(resident_players):
        S1_orig, S2_orig = bracket.split_s1_s2()

        # Try original S1/S2 with all transpositions
        for S2_transposed in generate_transpositions(S2_orig):
            candidate = list(zip(S1_orig, S2_transposed))
            yield (candidate, "original S1/S2")
        
        # Try exchanges
        for new_S1, new_S2 in generate_exchanges(S1_orig, S2_orig):
            # For each exchange, try all transpositions
            for S2_transposed in generate_transpositions(new_S2):
                candidate = list(zip(new_S1, S2_transposed))
                yield (candidate, "exchange")
    else:
        S1_orig = bracket.downfloaters
        S2_orig = resident_players[:len(bracket.downfloaters)]

        rest = resident_players[len(bracket.downfloaters):]

        mid = len(rest)// 2
        R1 = rest[:mid]
        R2 = rest[mid:]

        # Try original with all transpositions
        for S2_transposed in generate_transpositions(S2_orig):
            candidate_part1 = list(zip(S1_orig, S2_transposed))
            for R2_transposed in generate_transpositions(R2):
                candidate_part2 = list(zip(R1, R2_transposed))
                yield (candidate_part1 + candidate_part2, "original S1/S2")
            for new_R1, new_R2 in generate_exchanges(R1, R2):
                for R2_transposed in generate_transpositions(new_R2):
                    candidate_part2 = list(zip(new_R1, R2_transposed))
                    yield (candidate_part1 + candidate_part2, "exchange")
        
        # Try exchanges
        for new_S2, new_rest in generate_exchanges(S2_orig, rest):
            R1 = new_rest[:mid]
            R2 = new_rest[mid:]
            for S2_transposed in generate_transpositions(new_S2):
                candidate_part1 = list(zip(S1_orig, S2_transposed))
            for R2_transposed in generate_transpositions(R2):
                candidate_part2 = list(zip(R1, R2_transposed))
                yield (candidate_part1 + candidate_part2, "exchange")
            for new_R1, new_R2 in generate_exchanges(R1, R2):
                for R2_transposed in generate_transpositions(new_R2):
                    candidate_part2 = list(zip(new_R1, R2_transposed))
                    yield (candidate_part1 + candidate_part2, "exchange")