# FIDE Rule Deviations

This file tracks every place the pairing engine departs from a strict
reading of the FIDE Handbook, Dutch System C.04.3
(https://handbook.fide.com/chapter/C0403202602):

- **D-entries:** intentional performance approximations, and how to get
  strict behavior back.
- **N-entries:** known non-conformances, meaning rules that aren't
  implemented, defects, and project policy choices. No flag fixes these.

Article numbers refer to C.04.3 as published on the handbook site
(checked 2026-11-15).

**Audience:** tournament organizers/arbiters deciding whether pairings
from this software are safe to use for a FIDE-rated event, and
developers deciding whether an approximation is still acceptable as
the codebase grows. This is *not* the same as CLAUDE.md's "Known rough
edges" — that list is for the AI coding agent; this one is a
compliance record for humans running real tournaments.

**Default mode:** approximate/fast (`config.STRICT_FIDE_MODE = False`).
Set `STRICT_FIDE_MODE = True` before pairing a round to remove the D1
approximation (e.g. for an official rated event, or a dispute where
pairings must be reproducible by strict-rules software like
JaVaFo/bbpPairings). **This does not make the engine fully conformant:**
the N-entries below apply in both modes. Until they are closed, have
the arbiter check pairings for rated events against reference
software.

---

## D1 — Early-exit candidate search (`find_valid_candidate.py`)

- **Strict rule:** Article 3.4.1 says a candidate is accepted
  immediately only if it's *perfect* (satisfies all of C1–C21).
  Article 3.8.1 says that if no perfect candidate exists, you must
  compare **every** generated candidate hierarchically by criterion
  priority and take the true best one.
- **What we do instead:** once at least one valid candidate has been
  found, stop after checking `STRICT_FIDE_MODE`-controlled cap
  (`MAX_CANDIDATES_AFTER_FIRST_VALID`, default 500) further candidates
  and return the best of those checked, not the global best.
- **Why:** for large odd/odd-scoregroup fields (e.g. 15@1.0 + 15@0.0),
  the transposition × exchange search space can reach tens of millions
  of candidates. Exhausting it can turn a round's pairing into a
  multi-minute (or longer) operation.
- **Correctness impact:** the returned pairing satisfies all absolute
  criteria (no rematches, legal colors) always — that's never
  relaxed. What can differ from the "official" answer is which
  specific candidate wins on quality criteria (C6–C21) when no perfect
  candidate exists. In practice this means occasionally a slightly
  less-than-optimal but still legal pairing (e.g. one extra player not
  getting their color preference) versus what strict-mode /
  reference software would produce.
- **Toggle:** `config.STRICT_FIDE_MODE = True` disables the cap and
  restores exhaustive search + true hierarchical best-candidate
  selection.

## D2 — Partial quality-criteria scoring (`how_perfect_is_candidate.py`)

- **Strict rule:** Articles 2.4.1–2.4.16 define quality criteria
  C6–C21, applied hierarchically (compare on the highest-priority
  differentiating criterion first; only fall through to the next on a
  tie).
- **What we do instead:** only C12/C13-equivalent criteria (color
  preference / strong color preference) are scored, combined into a
  single summed `[cp, scp]` pair rather than compared hierarchically
  criterion-by-criterion.
- **Why:** predates the performance investigation — this is a
  pre-existing simplification, not one introduced for speed.
- **Correctness impact:** C6–C11 and C14–C21 (float history,
  topscorer color-difference limits, upfloat/downfloat repetition
  minimization, etc.) are not enforced as quality criteria at all
  currently. Absolute criteria (no rematch, no illegal forced color)
  are unaffected.
- **Toggle:** none yet — this is independent of `STRICT_FIDE_MODE`
  and would need real implementation work (not just a flag) to close.
  Listed here so it isn't lost track of.

## D3 — C4 downfloat search (`pair_round.py`)

- **Status:** not yet changed, but flagged as a candidate for the same
  kind of early-exit optimization discussed for D1 (currently tries
  *all* combinations at a given downfloat size `i` before concluding,
  via `is_pairable`, rather than stopping at the first success).
  If this gets optimized, it must also respect `STRICT_FIDE_MODE` and
  get an entry here with the same shape as D1, since which player(s)
  float is a tiebreak decision, not a free choice.
- Already noted in CLAUDE.md's "Known rough edges" as exponential
  worst-case; this entry exists so that if/when it's optimized, the
  optimization gets recorded here too, not just silently applied.

---

# Known non-conformances (N-entries)

Each entry gives the FIDE rule, what the engine does, and the practical
impact. Tracking and fix plans are in `NEXT_STEPS.md`. Entries marked 🧪
are pinned by a strict-xfail test.

## Conforming behavior worth knowing: unpairable rounds (Art. 1.9.3)

- **Rule:** Art. 1.9.3: "If it is impossible to complete a
  round-pairing, the Chief Arbiter shall decide what to do."
- **What we do (since v1.2):** before pairing, the engine checks that a
  complete round-pairing exists under C1–C3 with a C2-eligible bye
  recipient (`can_complete_round`). If none exists, or if the engine
  fails to find one that does exist, it pairs **nothing** and raises
  `UnpairableRoundError`. The GUI shows the message, which says which
  case applies, and the round is not started. Up to v1.1 the engine
  instead gave pairing-allocated byes to all leftover players. That
  broke C2 (Art. 2.1.2) and Art. 1.9.1 (at most one unpaired player)
  and awarded free points.

## N1 — Topscorer exemption from C3 not implemented (Art. 1.8)

- **Rule:** C3 (Art. 2.1.3): non-topscorers with the same absolute
  colour preference shall not meet. Art. 1.7.1: the preference is
  absolute when the colour difference is beyond ±1, or after the same
  colour in the two latest rounds played. Topscorers (Art. 1.8: over
  50 % of the maximum possible score) are exempt, and only when
  pairing the final round.
- **What we do:** both conditions of Art. 1.7.1 are enforced for
  everyone (`check_color_constraint`; the colour-difference part was
  added in v1.3). The final-round topscorer exemption isn't
  implemented, because the engine doesn't know `total_rounds`.
- **Impact:** in the final round only, topscorers whose absolute
  preferences clash can't be paired with each other, although FIDE
  would allow it. This is stricter than FIDE and can change who meets
  whom at the top in the last round.

## N2 — Pairing-allocated bye chosen before pairing (Art. 1.9.1, C4, C5, C9)

- **Rule:** the bye goes to the one player who downfloats from the last
  bracket (Art. 1.9.1, 1.4.3). The choice is subject to completion (C4,
  Art. 2.2.1), minimising the assignee's score (C5, Art. 2.3.1) and
  then their number of unplayed games (C9, Art. 2.4.4).
- **What we do:** `assign_bye` picks the bye *before* pairing: lowest
  score, then highest TPN, among C2-eligible players. It doesn't check
  whether the rest of the field can be completed, and it ignores C9.
- **Impact:** usually the same player FIDE would choose. But if the
  chosen bye leaves the remaining field unpairable while another
  choice would not, the round fails with an "engine defect"
  `UnpairableRoundError` where FIDE would pair it.

## N3 — Late entrants are never eligible for the bye (organizer policy vs. C2, C9)

- **Rule:** C2 (Art. 2.1.2) excludes only players who already received
  a pairing-allocated bye, or who already scored a win's points in one
  round without playing. A late entrant who scored **0** for the
  rounds they missed would still be eligible under FIDE; C9
  (Art. 2.4.4) only gives them lower priority.
- **What we do:** late entrants are marked `had_pairing_bye = True` for
  the rounds they missed, so they never receive the bye.
- **Status:** **deliberate organizer policy** for Schach im Schacht
  tournaments (decided 2026-11-15). It won't be changed towards FIDE.
- **Impact:** stricter than FIDE. In a small field it can make a round
  harder to complete, or move the bye to a different player. Arbiters
  of FIDE-rated events who need the strict C2 behavior should be aware
  of it.

## N4 — Forfeits and "scored without playing" not modeled (C2, C1)

- **Rule:** C2 also excludes from the bye anyone who has already scored
  a win's points without playing.
- **What we do:** the GUI has no forfeit results. `had_forfeit_win` is
  stored and checked, but nothing ever sets it.
- **Impact:** a forfeit currently has to be entered as a normal
  1-0/0-1. The game then counts as played (rematch history, colours,
  tiebreaks), and the winner stays eligible for a later bye.

## N5 — Colour allocation (Art. 5.2): closed in v1.3

`assign_colors_to_pair` now implements Art. 5.2.1–5.2.5 literally:
preferences are classified as absolute/strong/mild (Art. 1.7) and
granted by the cascade, ranking per Art. 1.2 (score, then TPN). The
initial colour (Art. 5.1) is drawn once before round 1 and saved with
the tournament (since v1.3). Files saved earlier have none; for them,
5.2.5 falls back to "Black" when 5.2.1–5.2.4 can't decide. TPNs are
fixed from round 1 on, even if ratings were corrected in the player
table before the start. Residual detail:
- **Players with missing rounds.** For 5.2.3, the colour histories are
  aligned by round from the end. A withdrawn-and-reinstated player
  has no entries for the rounds missed, so alignment can be off for
  them. The General Handling Rules (Art. 3.4), which define this, are
  not yet consulted.

## N6 — Some rounds with a legal pairing are refused (Art. 2.2.1) 🧪

- **Rule:** if a legal pairing exists, the round must be completed
  (C4, Art. 2.2.1). A bracket consists of residents from a non-empty
  scoregroup plus moved-down players (Art. 1.3.2); MDPs are paired
  against residents, and the excess MDPs float on (Limbo,
  Art. 3.2.4/3.3.4).
- **What we do:** the Limbo is handled since v1.3. Still open: the bye
  is assigned before pairing (N2), so the lowest scoregroup can lose
  its only resident. Moved-down players then reach a "bracket" with no
  residents and have nobody to be paired with. The engine's C4 check
  (`is_pairable`, a general matching that lets MDPs pair each other)
  is also weaker than the bracket structure, so upper brackets can
  float too many players. The engine then refuses the round with an
  `UnpairableRoundError` saying a legal pairing exists, and asks for
  manual pairing. It never hands out byes or drops players.
- **Impact:** the arbiter has to pair that round by hand. In
  simulations it appears in very small fields (5–11 players, close to
  n−1 rounds). No occurrences in 50–150-player simulations after the
  v1.3 Limbo fix.

---

## Adding a new deviation

If you introduce another performance approximation anywhere in the
pairing engine:

1. Add an entry here in the same format (strict rule / what we do
   instead / why / correctness impact / toggle).
2. Gate it behind `config.STRICT_FIDE_MODE` if at all feasible, so
   strict conformance stays one flag away.
3. Cite the specific FIDE article being relaxed, same as this repo's
   existing convention of citing articles in docstrings/comments.
