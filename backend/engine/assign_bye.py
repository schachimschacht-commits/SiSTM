
def assign_bye(unpaired):
    """
    Selects the Dutch-system pairing-allocated bye.
    Returns the chosen Player.
    """

    candidates = [
        p for p in unpaired
        if not p.had_pairing_bye
        and not p.had_forfeit_win
    ]

    if not candidates:
        raise RuntimeError("No eligible player for pairing-allocated bye")

    bye_player = min(candidates, key=lambda p: (p.score, -p.tpn))
    return bye_player
