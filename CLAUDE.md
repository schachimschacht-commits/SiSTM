# CLAUDE.md

Guidance for working in this repository — a Swiss-tournament manager
("Schach im Schacht") with a PySide6 GUI and a from-scratch FIDE Dutch-
system Swiss pairing engine.

## General

Creating a modern-looking PySide-Application for an intuitive chess-tournament generation.
Obey the FIDE handbook regulations from https://handbook.fide.com/chapter/C0403202602

## Project overview

```
main.py                 thin shim -> frontend.main.main()  (keeps `python main.py` working)
frontend/               PySide6 GUI: TournamentGUI.py, main.py
backend/state/          tournament state: SwissTournament.py, Player.py, Game.py
backend/bridge/         integration_bridge.py
backend/engine/         FIDE Dutch pairing engine (pure; one function per file)
tests/                  pytest suite for the backend (see "Testing")
scripts/                dev scratch: _example_pairing.py, test.ipynb
docs/                   FIDE_DEVIATIONS.md, project_structure.{py,txt}
tournaments/            local saved tournaments: real event data, NOT in git (*.json/*.pdf are ignored)
NEXT_STEPS.md           prioritized roadmap and known bugs
README.md, CHANGELOG.md user-facing docs; pyproject.toml packaging (`sistm` launcher)
```

Version: `backend.__version__` is the single source (read by
`pyproject.toml`, shown in the window title and About dialog). Bump it
and add a CHANGELOG entry for each release.

Layers and the only allowed import directions:

```
frontend  ->  backend.state  ->  backend.bridge  ->  backend.engine
```

- **GUI** (`frontend/`) — widgets, dialogs, PDF export. Imports only
  from `backend.state` (and `backend.__version__`). All mutation goes
  through `SwissTournament` methods. `TournamentGUI.py` is already large:
  put new self-contained GUI helpers in their own module, one function
  per file like the engine (`create_pairings_pdf.py`,
  `autosave_directory.py`), so they're testable without Qt.
- **State** (`backend/state/`) — owns the tournament as the organizer
  edits it: players, rounds, results, standings, save/load, late
  entries, withdrawals. Reaches the engine only via
  `backend.bridge.integration_bridge.generate_pairings_for_gui`.
- **Pairing engine** (`backend/engine/`) — a stateless, pure-function
  implementation of FIDE Swiss pairing rules. Input: `TournamentState`.
  Output: `List[Pairing]`. Never imports from `backend.state`,
  `backend.bridge`, `frontend`, or PySide6.
- **Bridge** (`backend/bridge/integration_bridge.py`) — the only module
  that knows both sides. Converts the state-side `SwissTournament` and
  its `Player`s (duck-typed, not imported) → engine
  `Player`/`TournamentState`, calls `pair_round()`, converts results
  back to `Game` dicts.

These rules are enforced by `tests/test_architecture.py`. If a change
requires importing state/GUI code into the engine (or engine code into
state/GUI), stop and reconsider — that belongs in the bridge instead.

**Two `Player` classes:** `backend/state/Player.py` and
`backend/engine/Player.py` are separate classes. In v1.2 they started
as identical copies; before that, a single `Player.py` was shared by
both layers. They may now diverge. The bridge copies fields explicitly,
so a new field needed by the engine must be added to the engine
`Player` *and* passed in `convert_to_pairing_format`. Bug fixes to
shared methods (`color_streak`, `color_preference`, `has_played`) go
into both copies, so they never disagree on the same history. Only the
engine calls them today.

## Commands

- Install: `pip install -r requirements.txt` (PySide6, reportlab,
  networkx, pytest), or `pip install .` for the `sistm` launcher
  (`pip install .[dev]` adds pytest).
- Run the app: `python main.py` from the repo root (or
  `python -m frontend.main`, or `sistm` once installed). Autosaves go to
  `./tournaments/` if it exists in the working directory, otherwise
  `~/Documents/SiSTM` (`frontend/autosave_directory.py`).
- Run tests: `python -m pytest` (config in `pytest.ini`; puts the repo
  root on `sys.path`; ~2 s). Single file: `python -m pytest tests/test_bye_eligibility.py`.
- Exercise the engine standalone: `python -m scripts._example_pairing`
  or `scripts/test.ipynb` (both currently broken by the
  `load_tournament_from_json` bug, see NEXT_STEPS.md).
- Regenerate the tree in `docs/project_structure.txt`:
  `python docs/project_structure.py`.
- CI: `.github/workflows/tests.yml` (Windows + Ubuntu, Python 3.11/3.13,
  Qt offscreen). No formatter or linter config yet. If you add
  dependencies, update `requirements.txt`, `pyproject.toml` and this file.

## Testing

- `tests/helpers.py` has the builders: `make_player`/`make_state`
  (engine players, opponents as a `set` like the bridge produces),
  `new_tournament` + `FakeGui` (a placeholder for the `gui` slot;
  the state never reads from the GUI), `play_round_white_wins`, `player_snapshot`, and
  `assert_valid_round` (validates a `pair_round` result against an
  untouched copy of its input — `pair_round` mutates `had_pairing_bye`
  and TPN on the players it receives).
- `conftest.py` seeds `random` and restores `config.initial_color`
  per test, since round 1 pairing randomizes it globally.
- Every `tests/fixtures/*.json` (tracked, dummy names only) and, if
  present, every local `tournaments/*.json` is automatically a fixture
  for pairing, replay and save/load tests. A new fixture is a new
  regression case. Don't add files that are expected to fail there.
- **Never commit real tournament data.** The GitHub repo is public and
  event files contain participants' names. `.gitignore` ignores
  `*.json`/`*.pdf` except `tests/fixtures/`; anonymize a file before
  adding it there.
- **Tests must never write to `tournaments/` or `tests/fixtures/`.**
  `tournaments/` is untracked, so there is no git copy to restore. A
  session fixture in `conftest.py` fingerprints both folders and
  fails the run if anything changed. Write to `tmp_path`. GUI tests use
  the `window` fixture in `tests/test_gui_smoke.py`, which stubs
  autosave (`closeEvent` autosaves) and records message boxes instead
  of blocking.
- GUI smoke tests run headless with `QT_QPA_PLATFORM=offscreen`. For
  screenshots with readable text, also set
  `QT_QPA_FONTDIR=C:/Windows/Fonts`.
- Known bugs are pinned as `@pytest.mark.xfail(strict=True)` tests
  with reasons pointing to NEXT_STEPS.md. When you fix one, the test
  XPASSes, which strict mode reports as a failure. Remove the marker
  in the same change.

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
- **Absolute, package-qualified imports** of the single function/class
  from its file: `from backend.engine.check_no_rematch import check_no_rematch`.
  No relative imports, no flat `from pair_round import ...`. Keep
  package `__init__.py` files docstring-only (no re-exports — a
  re-exported `pair_round` function would shadow the `pair_round`
  module). Exception: `config` is imported as a module
  (`from backend.engine import config`) wherever its values are mutated
  at runtime (`config.initial_color`), so all readers see the update.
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
  pairing): no rematches (`check_no_rematch`), and no colour against an
  absolute colour preference (`check_color_constraint`: two in a row,
  or |colour difference| > 1; FIDE C3 / Art. 1.7.1).
- **Candidate order is FIDE order.** `generate_legal_transpositions`
  must yield exactly the transpositions that
  `validate_candidate_with_colors` would accept, in
  `itertools.permutations` order (pinned by
  `tests/test_generate_legal_transpositions.py`). If validation gains a
  new per-pair check, add it to the generator's `legal` mask too.
  If it gains a non-pairwise check, the generator's equivalence breaks.
- **Quality criteria** are best-effort, scored by
  `how_perfect_is_candidate` (`[cp, scp]`; all-zero = perfect). Never
  promote a quality criterion to reject a candidate outright — that's
  what absolute criteria are for.
- **Bye eligibility**: a player must be excluded from ever receiving
  another pairing-allocated bye once `had_pairing_bye == True`. This
  includes byes from joining the tournament late, not just real
  assigned byes — see "Late entries" below. If you touch bye logic,
  preserve this invariant.
- **Late entrants never receive a pairing-allocated bye.** This is a
  deliberate organizer decision, confirmed 2026-11-15. It is stricter
  than FIDE C2 (Art. 2.1.2), which would still allow it, and it is
  documented as N3 in `docs/FIDE_DEVIATIONS.md`. Don't "fix" it
  towards FIDE, and don't suggest switching unless the organizer asks.
- **Unpairable rounds** (FIDE C.04.3 Art. 1.9.3): the engine never
  completes an impossible round by improvising (extra byes, dropped
  players, relaxed absolute criteria). It raises `UnpairableRoundError`,
  the bridge passes it through unchanged, `SwissTournament` rolls the
  round back, and the GUI shows the message. Keep that chain intact.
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
4. Before step 2, `can_complete_round` checks that a complete legal
   round-pairing exists. If it doesn't, or if any player is left
   unpaired after the last scoregroup, or if bracket candidate
   generation gives up, `pair_round` raises `UnpairableRoundError`
   (FIDE Art. 1.9.3: the Chief Arbiter decides). It never hands out
   extra byes.
5. Output sorted by score, combined score, then TPN.

## Known rough edges (don't "clean up" silently in unrelated changes)

- Dead/commented branches exist (e.g. `find_valid_candidate.py`) —
  leave as-is unless the task is specifically to clean them up.
- `pair_round`'s C4 downfloat search (combinations × `is_pairable`)
  is exponential in the worst case. It's fine up to ~150 players in
  simulation (see NEXT_STEPS.md "Performance"); flag it if a task
  pushes beyond that.
- State and engine each have their own `Player` class (see "Project
  overview") — don't "simplify" by merging them; that's what the
  bridge is for.
- Every departure from FIDE C.04.3 is tracked in
  `docs/FIDE_DEVIATIONS.md`: D-entries for intentional performance
  approximations, N-entries for unimplemented rules, defects and policy
  choices (e.g. N3: late entrants never get the bye, which is stricter
  than C2). Check it before touching pairing, colour or bye logic. If
  you add or close a deviation, update it in the same change and cite
  the article.
- Confirmed bugs (each pinned by a strict-xfail test) and the roadmap
  live in `NEXT_STEPS.md`. Fix them as their own task, not as a side
  effect of unrelated changes.