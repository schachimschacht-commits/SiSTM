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

## N1 — Absolute colour preference only partly enforced (C3, Art. 1.7.1, 1.8)

- **Rule:** C3 (Art. 2.1.3): non-topscorers with the same absolute
  colour preference shall not meet. Art. 1.7.1: a player has an
  absolute colour preference when their colour difference (Art. 1.6,
  Whites minus Blacks) is greater than +1 or less than −1, **or** when
  they had the same colour in the two latest rounds they played.
  Topscorers (Art. 1.8: over 50 % of the maximum possible score) are
  exempt, and only when pairing the final round.
- **What we do:** `check_color_constraint` enforces only the "same
  colour in the two latest played rounds" half. The colour-difference
  half isn't checked. Example: W, W, B, W has difference +2, so FIDE
  gives an absolute preference for Black, but the engine also allows
  White. The final-round topscorer exemption isn't implemented, so the
  engine is stricter than FIDE there.
- **Impact:** a player can receive a colour that FIDE forbids (after
  unbalanced histories, typically involving byes or long tournaments).
  In the final round, topscorers may get a worse pairing than FIDE
  allows.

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

## N5 — Colour allocation differs from Art. 5.2 🧪

- **Rule:** for each pair, in descending priority (Art. 5.2):
  5.2.1 grant both colour preferences; 5.2.2 grant the stronger
  preference (absolute > strong > mild, Art. 1.7; if both absolute,
  the wider colour difference); 5.2.3 alternate the colours with
  respect to the most recent round in which one player had White and
  the other Black; 5.2.4 grant the preference of the higher-ranked
  player (Art. 1.2); 5.2.5 if the higher-ranked player has an odd TPN
  give them the initial colour, otherwise the opposite.
- **What we do (`assign_colors_to_pair`):** after the absolute
  constraints, it compares the raw preference values (difference ≥ 2
  wins) rather than the absolute/strong/mild categories. The due-colour
  step only fires when *both* players have a due colour, so a lone
  strong preference can be overridden (pinned in
  `test_color_allocation.py`). Alternation uses only the lower-TPN
  player's last colour, not the most recent round with differing
  colours. Ranking uses TPN only, and the last resort is rating rather
  than TPN parity with the initial colour.
- **Impact:** colours differ from reference software in a noticeable
  share of pairings, mostly when preferences are equal or only one
  player has one. Absolute constraints are still respected, subject to
  N1.

## N6 — Bracket candidate search can miss a legal pairing (Art. 2.2.1, 3.8.1) 🧪

- **Rule:** if a legal pairing exists, the round must be completed
  (C4, Art. 2.2.1). If no candidate is perfect, the best available
  candidate is chosen (Art. 3.8.1).
- **What we do:** in some states, bracket candidate generation gives up
  ("Big Problem, not pairable") even though `can_complete_round` proves
  a legal round-pairing exists. Since v1.2 the engine then refuses the
  round with an `UnpairableRoundError` saying a legal pairing exists,
  and asks for manual pairing. It no longer crashes or hands out byes.
- **Impact:** the arbiter has to pair that round by hand. In a
  simulation of 105 small synthetic events (5–11 players, up to
  n−1 rounds), this happened in 5.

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
