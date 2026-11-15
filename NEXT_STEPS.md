# NEXT_STEPS — SiSTM roadmap after v1.2

Prioritized. **P0** = can produce wrong results at a real tournament.
**P1** = FIDE conformance or reliability gaps. **P2** = quality, UX
and packaging. Within a tier, the order is the suggested work order.

Items marked 🧪 already have a strict-xfail test. Fixing the bug makes
that test XPASS, which fails the run until you remove the marker.

Some findings come from a simulation run during the v1.2 work. It
played 105 synthetic events (5–11 players × 15 seeds, rounds =
min(n−1, 7), random results) through `SwissTournament` and checked
every round for absolute-criteria violations.

---

## P0 — Correctness bugs (fix before the next real event)

### ~~P0-1 `Player.color_streak()` double-counts after a trailing bye~~ — fixed in v1.2
`['W','B','bye']` was counted as `('B', 2)`, so players were wrongly
forced to a colour in the round after their bye. `color_streak` now
counts played games only, skipping `'bye'` entries. Both `Player`
copies are fixed. Regression tests:
`test_absolute_criteria.py::test_color_streak_counts_played_games_only`,
`test_bye_eligibility.py::test_five_player_round_4_pairs_legally`.
In the simulation, double byes dropped from 15 to 3. Of the saved
tournaments, only `Test_Big_Problem.json` gets a different next round,
and that difference exposed the colour allocation bug (P1-1, FIDE_DEVIATIONS N5).

### ~~P0-2 Unpairable rounds handed out byes instead of failing~~ — fixed in v1.2
When the last bracket couldn't be paired, `pair_round` gave a
pairing-allocated bye (worth a win) to every leftover player. That
included players who already had one, breaking C2 (Art. 2.1.2) and
Art. 1.9.1. It also silently returned incomplete rounds. Now:
- `can_complete_round` checks up front that a complete round-pairing
  exists (C1–C3, with a C2-eligible bye recipient).
- `pair_round` never assigns extra byes. Any failure raises
  `UnpairableRoundError` (a `ValueError`), with `legal_pairing_exists`
  telling a genuine Art. 1.9.3 case ("the Chief Arbiter shall decide")
  apart from an engine defect.
- The bridge passes the error through unchanged, `SwissTournament`
  rolls the round back, and the GUI shows the message in a dialog.

Simulation (105 events): second byes went from 3 to 0, and rounds with
more than one bye to 0. 14 events hit a genuinely unpairable round and
now get the clear message. Tests: `tests/test_unpairable_round.py`,
`test_bye_eligibility.py::test_unpairable_round_raises_instead_of_handing_out_byes`.

### P0-3 Bracket search misses a legal pairing (FIDE_DEVIATIONS N6) 🧪
- **Where:** `generate_candidates_with_alternations.py` gives up with
  "Big Problem, not pairable", reached via `pair_bracket` →
  `find_valid_candidate`.
- **Status:** no longer a crash. `pair_round` turns it into
  `UnpairableRoundError(legal_pairing_exists=True)`, and the arbiter is
  asked to pair the round by hand. It still happens in 5 of the 105
  simulated events. Pinned case: 11 players, round 6. `assign_bye`
  picks P02, and `is_pairable` confirms the rest can be paired.
- **Likely area:** the C4 downfloat choice in `pair_round` picks
  floaters by a heuristic sort, not by FIDE order. Check whether it
  leaves a bracket that `is_pairable` can pair but the
  transposition/exchange search cannot. N2 (choosing the bye before
  pairing) can produce the same symptom.
- **When fixed:** remove the xfail on
  `test_pairs_whenever_a_legal_pairing_exists`. Delete or adapt
  `test_engine_defect_reaches_the_arbiter_as_a_clear_error`, which
  pins today's fallback.

### P0-4 Decide the late-entry bye policy (FIDE_DEVIATIONS N3)
The project rule "late entrants never get the bye" is stricter than C2
(Art. 2.1.2). FIDE only excludes players who already had the bye or
already scored a win without playing; late entrants with 0 points for
missed rounds stay eligible, at lower priority (C9, Art. 2.4.4).
This is an organizer decision, not a code bug. Either keep the rule
and leave N3 documented, or switch to FIDE: drop the
`had_pairing_bye = True` from `_apply_late_entry_padding` and implement
C9. Then update CLAUDE.md "Late entries" and the late-entry tests.

---

## P1 — FIDE conformance gaps

Each item corresponds to an entry in `docs/FIDE_DEVIATIONS.md`, which
quotes the rule and its article (C.04.3, checked 2026-11-15).

1. **N5 Colour allocation (Art. 5.2)** 🧪. Rewrite
   `assign_colors_to_pair` as the literal 5.2.1–5.2.5 cascade:
   classify each preference as absolute/strong/mild (Art. 1.7); grant
   both, else the stronger one, else alternate to the most recent round
   with differing colours, else the higher-ranked player's
   preference, else the TPN parity with the initial colour. This fixes
   the pinned lone-preference bug
   (`test_color_allocation.py::test_only_preference_present_is_granted`).
   Add one test per sub-article.
2. **N1 Absolute colour preference (Art. 1.7.1, C3, Art. 1.8).** Add the
   colour-difference condition (> +1 / < −1) to
   `check_color_constraint`, and the final-round topscorer exemption.
   The exemption needs `total_rounds` in `TournamentState`, passed
   through the bridge.
3. **N2 Bye selection (Art. 1.9.1, C4, C5, C9).** Short term: in
   `assign_bye`, among eligible candidates in C5 order, take the first
   whose removal leaves the field pairable (`is_pairable`, cheap). Long
   term: let the bye fall out of pairing the last bracket.
4. **N4 Forfeits.** Add `+:-`, `-:+` and `-:-` results. Set
   `had_forfeit_win` (C2); keep forfeits out of the colour history and
   the rematch set. This is a new persistent field, so follow the
   `_recalculate_all_stats` rule in CLAUDE.md.
5. **D2 Quality criteria (C5–C21, Art. 2.3–2.4).** Only colour
   preferences are scored, and they're summed, not compared
   hierarchically. Float history isn't tracked (`floatingHistory` is
   commented out). Order of work: (a) record up/down-floats per round as
   a replayable field; (b) make `how_perfect_is_candidate` return a
   tuple in criterion priority order, compared lexicographically; (c)
   add criteria one at a time, each with a test.
6. **C4 downfloater choice.** `pair_round` sorts C4 candidates by
   (max score, sum score, max rating, sum rating, −min TPN). Compare
   this with the C.04.3 rules for which players float. If it deviates,
   record it as a D/N entry (see D3).
7. **D1/D3.** Expose `STRICT_FIDE_MODE` in the GUI, and narrate when
   the D1 cap actually cut a search short.
8. **Reference cross-check.** Add a TRF(x) exporter and compare
   pairings against bbpPairings or JaVaFo on many generated
   tournaments. This is the only practical way to *demonstrate*
   conformance and to find unknown N-entries.

---

## P1 — Test gaps

1. **Simulation/property test:** play
   hundreds of random tournaments and assert the absolute invariants
   every round. Invariants: no rematch, no third consecutive colour, at
   most one bye and never to a `had_pairing_bye` player, every active
   player paired, and `UnpairableRoundError(legal_pairing_exists=False)`
   only when `can_complete_round` is really False. Mark it `@pytest.mark.slow`.
   `hypothesis` is a good fit. The ad-hoc script that found P0-1 to
   P0-3 is a ready starting point. It lives in this session's history
   and isn't checked in; reconstruct it from `tests/helpers.py`
   (`new_tournament`, `FakeGui`).
2. **Engine internals** currently have no direct tests:
   `Bracket` (S1/S2 split, `add_downfloater`), `generate_transpositions`,
   `generate_exchanges` (FIDE exchange order), `find_valid_candidate`
   (including the D1 cap vs. `STRICT_FIDE_MODE`), `assign_colors_to_pair`
   (initial colour, and allocation beyond the cases in
   `test_color_allocation.py`), `how_perfect_is_candidate`.
3. **Tiebreaks:** `update_player_stats` (Buchholz, progressive score).
   Pin how byes, withdrawn players and late-entry padding count, and
   compare against FIDE tiebreak regulations (virtual opponent for
   unplayed games).
4. **Withdrawals:** withdrawn players are skipped in pairing, but
   there are no tests for reinstating a player, or for withdrawing
   during a round with a pending game.
5. **`load_tournament_from_json` crash** 🧪 (small fix): it passes
   `color_history=` to the engine `Player`, whose field is `colors`.
   It also skips `had_forfeit_win`. Only `scripts/` use it, but it's
   the documented standalone entry point. Also point
   `scripts/_example_pairing.py` at a file that exists in
   `tournaments/`.
6. **GUI smoke tests** with `pytest-qt`: open the window, add players,
   pair round 1, enter results, save and reload.

---

## P2 — GUI improvements

1. **Remove the state → GUI dependency in round 1.**
   `SwissTournament.start_next_round()` calls
   `self.gui.get_rating_of_player(row, 2)` and relies on table row
   order matching dict insertion order. Instead, have the GUI push
   edits through a `SwissTournament.update_player(name, rating, sex)`
   method. Then `SwissTournament` no longer needs a `gui` reference,
   and tests no longer need `FakeGui`.
2. **Manual pairing for unpairable rounds:** since v1.2 the GUI shows
   the `UnpairableRoundError` message (Art. 1.9.3). The arbiter still
   has no way to act on it in the app: add a manual-pairing /
   override dialog.
3. **Result entry:** forfeits (P1-4), requested half-/zero-point byes,
   and withdrawing a player for a single round.
4. **Split `TournamentGUI.py`** (≈1,300 lines, 36 methods) into
   `frontend/widgets/` and `frontend/dialogs/` (player table, round
   view, standings, results dialog, PDF export).
5. **Assets:** the window icon is looked up at `../../figures/` relative
   to `frontend/`, outside the repo, and doesn't exist there now. Move
   the logo into `frontend/assets/` and load it relative to the
   package.
6. **Autosave location** is `./tournaments/` relative to the current
   working directory. Use a stable location instead: next to the
   opened file, or the user's documents/app-data folder.
7. **German UI / i18n** for club use (Qt `tr()` + `.ts` files).
8. **Undo** for result entry and round deletion. The
   `_recalculate_all_stats` replay design makes this cheap: snapshot
   `self.rounds`.

---

## P2 — Packaging & tooling

1. **`pyproject.toml`** with an entry point
   (`sistm = "frontend.main:main"`), version metadata, and pinned
   minimum versions. Keep `requirements.txt` for simple installs or
   generate it.
2. **Windows executable** via PyInstaller (one-folder build including
   assets) so organizers don't need Python.
3. **CI** (GitHub Actions, `windows-latest` + `ubuntu-latest`):
   `pip install -r requirements.txt && python -m pytest`, with
   `QT_QPA_PLATFORM=offscreen` for future GUI tests.
4. **Lint/format:** add `ruff` with a config that matches the existing
   style. Format in one dedicated commit, never mixed into feature
   changes.
5. **Versioning:** a single `__version__` (for example in
   `backend/__init__.py`) shown in the GUI's About dialog and written
   into saved JSON, plus a `CHANGELOG.md`. Saved files already have
   implicit schema versions (`late_entry_missed_rounds` etc. default
   when missing); make that explicit with a `schema_version` key.
6. **Logging:** the engine narrates with `print()`. If replaced, do it
   everywhere at once with `logging` (CLAUDE.md), so the GUI can show
   or hide the pairing log.
