
import time
from typing import Tuple, List

from backend.engine.config import STRICT_FIDE_MODE, MAX_CANDIDATES_AFTER_FIRST_VALID

from backend.engine.Bracket import Bracket
from backend.engine.Player import Player

from backend.engine.generate_candidates_with_alternations import generate_candidates_with_alternations
from backend.engine.validate_candidate_with_colors import validate_candidate_with_colors
from backend.engine.how_perfect_is_candidate import how_perfect_is_candidate

def find_valid_candidate(bracket, max_candidates_after_first_valid=MAX_CANDIDATES_AFTER_FIRST_VALID):
    
    start = time.perf_counter()
    checked = 0
    valid = 0
    possible_candidate = None
    perfectness_of_possible_candidate = None
    checked_since_first_valid = 0

    for candidate, method in generate_candidates_with_alternations(bracket):
        checked += 1
        if checked % 5000 == 0:
            print(f"  [find_valid_candidate] checked={checked} valid={valid} "
                  f"elapsed={time.perf_counter()-start:.1f}s")
        if validate_candidate_with_colors(candidate):
            valid += 1
        else:
            continue

        perfectness = how_perfect_is_candidate(candidate)
        if sum(perfectness) == 0:
            return (candidate, method)

        if possible_candidate is None:
            possible_candidate = (candidate, method)
            perfectness_of_possible_candidate = perfectness
        else:
            checked_since_first_valid += 1
            for c, pc in zip(perfectness, perfectness_of_possible_candidate):
                if pc < c:
                    possible_candidate = (candidate, method)
                    perfectness_of_possible_candidate = perfectness
                    break
            if not STRICT_FIDE_MODE and checked_since_first_valid >= max_candidates_after_first_valid:
                break  # good enough, stop paying for diminishing returns

    return possible_candidate