"""
FIDE Swiss Pairing System - Unpairable round signal
"""
from typing import List


class UnpairableRoundError(ValueError):
    """Raised when a round-pairing cannot be completed.

    FIDE C.04.3 Art. 1.9.3: "If it is impossible to complete a
    round-pairing, the Chief Arbiter shall decide what to do." The engine
    therefore never invents a way out (e.g. extra byes, which would break
    C2 / Art. 2.1.2 and Art. 1.9.1); it stops and reports.

    Subclasses ValueError so existing callers that catch ValueError from
    pairing keep working.

    Attributes:
        round_number: The round that could not be paired.
        unpaired: Names of the players left without an opponent.
        legal_pairing_exists: False if no pairing satisfying the absolute
            criteria exists at all (a genuine Art. 1.9.3 case); True if one
            exists but the engine failed to find it (an engine defect).
    """

    def __init__(self, round_number: int, unpaired: List[str], legal_pairing_exists: bool) -> None:
        self.round_number = round_number
        self.unpaired = list(unpaired)
        self.legal_pairing_exists = legal_pairing_exists

        players = ", ".join(self.unpaired) if self.unpaired else "(none identified)"
        if legal_pairing_exists:
            message = (
                f"Round {round_number}: the pairing engine could not complete the pairing, "
                f"although a pairing satisfying the absolute criteria exists. "
                f"Players left unpaired: {players}. "
                f"This is a software limitation - please pair these players manually "
                f"and report the tournament file. (FIDE C.04.3 Art. 1.9.3: the Chief "
                f"Arbiter decides.)"
            )
        else:
            message = (
                f"Round {round_number} cannot be paired: no pairing exists without a rematch, "
                f"an illegal colour, or a second pairing-allocated bye "
                f"(FIDE C.04.3 absolute criteria C1-C3). Players affected: {players}. "
                f"Per FIDE C.04.3 Art. 1.9.3 the Chief Arbiter shall decide what to do."
            )
        super().__init__(message)
