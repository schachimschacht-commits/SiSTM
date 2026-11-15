# FIDE Rule Deviations

This file tracks every place the pairing engine intentionally departs
from a strict reading of the FIDE Handbook
(https://handbook.fide.com/chapter/C0403202602) for performance
reasons, and documents how to get strict behavior back.

**Audience:** tournament organizers/arbiters deciding whether pairings
from this software are safe to use for a FIDE-rated event, and
developers deciding whether an approximation is still acceptable as
the codebase grows. This is *not* the same as CLAUDE.md's "Known rough
edges" — that list is for the AI coding agent; this one is a
compliance record for humans running real tournaments.

**Default mode:** approximate/fast (`config.STRICT_FIDE_MODE = False`).
Set `STRICT_FIDE_MODE = True` before pairing a round if full handbook
conformance is required (e.g. an official rated event, or a dispute
where pairings must be independently reproducible by strict-rules
software like JaVaFo/bbpPairings).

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

## Adding a new deviation

If you introduce another performance approximation anywhere in the
pairing engine:

1. Add an entry here in the same format (strict rule / what we do
   instead / why / correctness impact / toggle).
2. Gate it behind `config.STRICT_FIDE_MODE` if at all feasible, so
   strict conformance stays one flag away.
3. Cite the specific FIDE article being relaxed, same as this repo's
   existing convention of citing articles in docstrings/comments.
