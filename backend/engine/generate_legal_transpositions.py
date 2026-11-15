from typing import Iterator, List

from backend.engine.Player import Player
from backend.engine.can_assign_colors import can_assign_colors
from backend.engine.check_no_rematch import check_no_rematch


def generate_legal_transpositions(S1: List[Player], S2: List[Player]) -> Iterator[List[Player]]:
    """
    Yield the transpositions of S2 that pair legally with S1, in FIDE order.

    FIDE C.04.3 Art. 4.2: transpositions of S2 are tried in lexicographic
    order (generate_transpositions yields them via itertools.permutations).
    A candidate zip(S1, transposition) is only usable if every pair
    satisfies the absolute criteria checked by validate_candidate_with_colors
    (no rematch, a legal colour assignment exists). Both checks are per pair,
    so this generator yields **exactly** the subsequence of
    generate_transpositions(S2) whose candidates would pass that validation,
    in the same order - it just never builds the rejected ones.

    Performance: plain permutations are (n)! even when the very first pair
    is already illegal. Here, each position only tries legal partners, and
    a prefix is abandoned as soon as the remaining S1 players cannot all be
    matched to remaining S2 players (bipartite matching check), so no time
    is spent in dead ends.

    Args:
        S1: Top half, in pairing order. Must be the same length as S2.
        S2: Bottom half, in its original (pre-transposition) order.

    Yields:
        Transposed copies of S2 (lists), legal against S1 position by position.
    """
    n = len(S2)
    if len(S1) != n:
        raise ValueError("generate_legal_transpositions needs len(S1) == len(S2)")
    if n == 0:
        yield []
        return

    # legal[i] = bitmask of S2 indices that S1[i] may be paired with.
    legal: List[int] = []
    for i in range(n):
        mask = 0
        for j in range(n):
            if check_no_rematch(S1[i], S2[j]) and can_assign_colors(S1[i], S2[j]):
                mask |= 1 << j
        legal.append(mask)

    def can_complete(start: int, free_mask: int) -> bool:
        """Can S1[start:] be matched into the S2 indices in free_mask?

        Kuhn's augmenting-path algorithm for bipartite perfect matching.
        """
        match_of_s2 = {}
        visited = [0]  # bitmask of S2 indices visited in the current augmentation

        def augment(i: int) -> bool:
            options = legal[i] & free_mask
            while options:
                low_bit = options & -options
                options ^= low_bit
                if visited[0] & low_bit:
                    continue
                visited[0] |= low_bit
                j = low_bit.bit_length() - 1
                if j not in match_of_s2 or augment(match_of_s2[j]):
                    match_of_s2[j] = i
                    return True
            return False

        for i in range(start, n):
            visited[0] = 0
            if not augment(i):
                return False
        return True

    chosen: List[int] = []

    def extend(position: int, free_mask: int) -> Iterator[List[Player]]:
        if position == n:
            yield [S2[j] for j in chosen]
            return
        # Lexicographic order: try free S2 indices in ascending order.
        options = legal[position] & free_mask
        while options:
            low_bit = options & -options
            j = low_bit.bit_length() - 1
            options ^= low_bit
            remaining = free_mask & ~low_bit
            if not can_complete(position + 1, remaining):
                continue
            chosen.append(j)
            yield from extend(position + 1, remaining)
            chosen.pop()

    full_mask = (1 << n) - 1
    if can_complete(0, full_mask):
        yield from extend(0, full_mask)
