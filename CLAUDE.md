# CLAUDE.md

Guidance for working in this repository — a Swiss-tournament manager
("Schach im Schacht") with a PySide6 GUI and a from-scratch FIDE Dutch-
system Swiss pairing engine.

## General

Creating a modern-looking PySide-Application for an intuitive chess-tournament generation.
Obey the FIDE handbook regulations from https://handbook.fide.com/chapter/C0403202602

## Project overview

Two layers that only talk to each other through one file:

- **GUI / state layer** — `SwissTournament.py`, `Player.py`, `Game.py`,
  `TournamentGUI.py`, `main.py`. Owns the tournament as the organizer
  edits it: players, rounds, results, standings, save/load, late
  entries, withdrawals.
- **Pairing engine** — everything else except `integration_bridge.py`.
  A stateless, pure-function implementation of FIDE Swiss pairing rules.
  Input: `TournamentState`. Output: `List[Pairing]`. No PySide6 imports
  belong in this layer, ever.
- **`integration_bridge.py`** — the only file allowed to import from
  both layers. Converts GUI `Player`/`SwissTournament` → engine
  `Player`/`TournamentState`, calls `pair_round()`, converts results
  back to `Game` dicts.

If a change requires importing GUI code into the engine (or vice versa
outside the bridge), stop and reconsider — that's a sign the change
belongs in `integration_bridge.py` instead.

## Commands

No test suite or lint config exists yet in this repo.

- Run the app: `python main.py` (requires PySide6, reportlab).
- Exercise the pairing engine standalone against a saved tournament:
  `python _example_pairing.py` or `test.ipynb`.
- There is no CI, formatter config, or `pyproject.toml`/`requirements.txt`
  checked in — if you add dependencies or tooling, add them and update
  this file.

## Code style

Follow the conventions already established in this codebase; don't
introduce a second style.

- **One function per file, filename == function name** (e.g.
  `assign_bye.py` defines `assign_bye`). This is the dominant pattern in
  the pairing engine — preserve it for new engine functions instead of
  bundling helpers into shared utility modules. GUI/model classes
  (`Player`, `Game`, `Pairing`, `TournamentState`, `SwissTournament`,
  `Bracket`) are the exception and live one-class-per-file under a
  matching filename.
- **Type hints on every function signature**, including return types.
  Use `List`/`Dict`/`Tuple`/`Set` from `typing` (this codebase predates
  relying solely on builtin generics) and `Player | None` style unions
  where optional (see `Pairing.py`).
- **Docstrings on every public function**: one-line summary, then
  `Args:` / `Returns:` blocks for anything non-trivial. Pairing-engine
  functions additionally cite the relevant FIDE article/rule in the
  docstring or a comment when implementing a specific rule (see
  `check_color_constraint.py`, `generate_exchanges.py`).
- **Dataclasses for data models** (`Player`, `Game`, `Pairing`,
  `TournamentState`), plain classes for stateful/behavioral objects
  (`Bracket`, `SwissTournament`).
- **snake_case** for functions/variables/files, **PascalCase** for
  classes, matching existing usage throughout.
- Prefer explicit `for`/`if` loops with named intermediate variables over
  dense comprehensions in pairing logic — this code is dense FIDE-rule
  logic and needs to stay readable/debuggable over being terse. (Simple
  filters like `[p for p in players if ...]` are fine and used
  throughout; avoid nesting multiple comprehensions or conditionals into
  one line.)
- Don't add a logging framework speculatively — the engine currently
  uses `print()` for pairing-process narration (bracket contents,
  floater decisions, etc.). Match that unless asked to replace it
  everywhere at once.
- New engine functions should stay pure (no mutation of players/brackets
  passed in, except where mutation is already the established contract —
  e.g. `Bracket.add_downfloater` mutates by design). New GUI-side
  mutation goes through `SwissTournament` methods, never directly on
  `self.tournament.players[...]` from `TournamentGUI`.

## Domain rules (do not violate silently)

- **TPN** (Tournament Pairing Number) = initial rating-based ranking,
  used as the pairing tiebreaker throughout. Recalculated at round 1 via
  `TournamentState.recalculateTPN()`; maintained incrementally by
  `SwissTournament.add_player`/`remove_player` before the tournament
  starts.
- **Absolute criteria** (must never be violated by any candidate
  pairing): no rematches (`check_no_rematch`), no forced illegal color
  assignment after 2-in-a-row same color (`check_color_constraint`).
- **Quality criteria** are best-effort, scored by
  `how_perfect_is_candidate` (`[cp, scp]`; all-zero = perfect). Never
  promote a quality criterion to reject a candidate outright — that's
  what absolute criteria are for.
- **Bye eligibility**: a player must be excluded from ever receiving
  another pairing-allocated bye once `had_pairing_bye == True`. This
  includes byes from joining the tournament late, not just real
  assigned byes — see "Late entries" below. If you touch bye logic,
  preserve this invariant.
- **`SwissTournament._recalculate_all_stats()`** is the single source of
  truth rebuild: resets all derived player stats to zero, then replays
  `self.rounds` from scratch. It's called after editing a past result or
  deleting rounds. **Anything not stored in `self.rounds` is lost on
  this reset** unless explicitly re-applied inside this method. Any new
  per-player state that must survive history edits needs the same
  treatment as `late_entry_missed_rounds` below — a permanent field on
  `Player`, reapplied at the top of `_recalculate_all_stats()`, not a
  one-time mutation at creation time.

## Late entries (joining after round 1)

When `add_player()` is called after `tournament_started`, the new
player missed rounds already played. This is **not** modeled as real
bye `Game`s in `self.rounds` (that would award free points on replay).
Instead:

- `Player.late_entry_missed_rounds` (persistent field, saved/loaded)
  records how many rounds were missed at join time.
- `SwissTournament._apply_late_entry_padding(player)` pads
  `opponents`/`colors` with `'bye'` entries for those rounds and sets
  `had_pairing_bye = True`.
- `_recalculate_all_stats()` calls `_apply_late_entry_padding()` for
  every player immediately after resetting stats, before replaying
  `self.rounds` — so the padding, and the bye-ineligibility it encodes,
  survives result edits, round deletion/re-pairing, and save/load.

There's intentionally no UI path to unset `late_entry_missed_rounds` —
late entry is only reachable once `tournament_started` is true, so it
never needs reverting.

## Pairing flow (per round), for context when debugging

1. `build_scoregroups` groups active players by score.
2. Odd field → `assign_bye` picks the pairing-allocated bye (lowest
   score, then highest TPN, among players not yet `had_pairing_bye`/
   `had_forfeit_win`).
3. Per scoregroup, highest first: build `Bracket`, merge in prior
   downfloaters, run the C4 downfloat check (`is_pairable` +
   combinations) to keep both this bracket and the remaining pool
   pairable, then `pair_bracket` → `find_valid_candidate` searches
   transpositions/exchanges for a legal pairing, `assign_colors_to_candidate`
   assigns colors.
4. Leftover downfloaters after the last scoregroup get a bye.
5. Output sorted by score, combined score, then TPN.

## Known rough edges (don't "clean up" silently in unrelated changes)

- Dead/commented branches exist (e.g. `find_valid_candidate.py`) —
  leave as-is unless the task is specifically to clean them up.
- `is_pairable`'s C4 downfloat search is exponential in the worst case;
  fine at club-tournament sizes, flag if a task pushes toward large
  fields.
- GUI and engine each define their own `Player` class by design — don't
  "simplify" by merging them; that's what the bridge is for.
- Performance approximations that deviate from strict FIDE conformance
  (candidate-search early exit, partial quality-criteria scoring) are
  tracked in `FIDE_DEVIATIONS.md`, not here — check it before touching
  `find_valid_candidate.py` or `how_perfect_is_candidate.py`.