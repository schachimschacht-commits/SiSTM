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

### P0-3 Rounds with a legal pairing can be refused (FIDE_DEVIATIONS N6) 🧪
- **Status (v1.3):** the "Big Problem" crash is gone. Excess MDPs now
  go to the Limbo (Art. 3.2.4) in `pair_bracket`, and 50–150-player
  simulations complete. Small fields can still hit it: when the
  pre-assigned bye (N2) empties the lowest scoregroup, MDPs end up with
  no residents. The arbiter gets an `UnpairableRoundError` saying "a
  legal pairing exists, pair manually".
- **Real fix:** let the bye fall out of pairing the last bracket (N2),
  and make the C4 look-ahead respect the bracket structure (MDPs pair
  residents, Art. 3.3.3) rather than a general matching. That's a
  rework of `pair_round`'s bracket loop and needs a reference
  cross-check (P1-8).
- **When fixed:** remove the xfail on
  `test_pairs_whenever_a_legal_pairing_exists`. Delete or adapt
  `test_engine_defect_reaches_the_arbiter_as_a_clear_error`.

### ~~P0-4 Decide the late-entry bye policy~~ — decided 2026-11-15
Late entrants never receive a pairing-allocated bye. This is a
deliberate organizer policy, stricter than C2. It is documented as N3
in `docs/FIDE_DEVIATIONS.md` and as a domain rule in CLAUDE.md. No
change planned.

---

## P1 — FIDE conformance gaps

Each item corresponds to an entry in `docs/FIDE_DEVIATIONS.md`, which
quotes the rule and its article (C.04.3, checked 2026-11-15).

1. ~~**N5 Colour allocation (Art. 5.2)**~~: done in v1.3, with tests per
   sub-article in `test_color_allocation.py`. Also done in v1.3: the
   initial colour (Art. 5.1) is saved with the tournament
   (`SwissTournament.initial_color` → bridge → `TournamentState`), and
   GUI TPNs are recomputed at round 1, so they equal the engine's
   numbering even after rating corrections in the table. Before that,
   TPNs could change between round 1 and round 2.
2. **N1 Topscorer exemption (Art. 1.8).** The colour-difference half of
   the absolute preference is enforced since v1.3. Still missing: the
   final-round exemption for topscorers, which needs `total_rounds` in
   `TournamentState`, passed through the bridge.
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

## P1 — Engine bugs found in v1.3 (behavior kept as-is for now)

1. **Heterogeneous exchange loop not nested**
   (`generate_candidates_with_alternations.py`, "Try exchanges" block of
   the heterogeneous branch). The loop over transpositions of `new_S2`
   only assigns `candidate_part1`, so only the *last* transposition is
   ever combined with the remainder candidates. Legal MDP pairings
   after an S2↔remainder exchange are skipped. Fixing it changes
   pairings in heterogeneous brackets, so do it with a reference
   cross-check. A comment in the code marks the spot.
2. **`generate_exchanges` materializes all combinations of a size**
   before sorting. For very large brackets (≈40+ players in one
   scoregroup) exchanges of size ≥ 3 would mean millions of entries.
   It isn't reached in the 150-player simulations (the legal
   transposition search succeeds first), but it should become a lazy
   generator if fields grow.

## Performance (v1.3)

`generate_legal_transpositions` replaced the brute-force walk over
permutations, giving identical pairings. Worst round per field size
(7 rounds, random results):

| Players | Before | After |
|---|---|---|
| 50 | 4.1 s | 0.4 s |
| 75 | 112 s | 0.6 s |
| 100 | did not finish | 1.3 s |
| 150 | did not finish | 4.0 s |

Remaining hot spots: `is_pairable` (networkx general matching, called
for every C4 combination) and the D1 cap of 500 scored candidates.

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
   `tests/fixtures/`.
6. **GUI smoke tests** with `pytest-qt`: open the window, add players,
   pair round 1, enter results, save and reload.

---

## P2 — GUI improvements

1. ✅ **Done in 1.3.0: state → GUI dependency removed.** The GUI pushes
   edits through `update_player` / `rename_player`. Leftover cleanup:
   `SwissTournament` still accepts and stores an unused `gui`
   argument (and tests pass a `FakeGui`); drop both in one change.
   **Player roster (later):** a club-wide player list reused across
   tournaments (pick instead of type). That's where a small database
   (SQLite) or a roster JSON fits; the per-tournament JSON stays.
   Before that, give players a stable ID instead of using the name as
   key, so renames don't have to rewrite every reference.
2. **Manual pairing for unpairable rounds** (most important GUI gap):
   since v1.2 the GUI shows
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
   the logo into `frontend/assets/`, load it relative to the package,
   and include it as package data in `pyproject.toml`.
6. ~~**Autosave location**~~: done in v1.3 (`./tournaments` if present,
   else `~/Documents/SiSTM`; failures shown in the status bar).
   ~~Pairing list PDF, fuller standings, rating validation, About~~:
   done in v1.3.
6b. **Crosstable** view/PDF (players × rounds with opponent, colour and
   result), the usual final document for club events.
6c. **Round tab scores** show the live score, which already includes a
   bye point awarded at pairing time. Show pre-round scores as the
   pairing list PDF does (`_scores_before_last_round`).
7. **German UI / i18n** for club use (Qt `tr()` + `.ts` files).
8. **Undo** for result entry and round deletion. The
   `_recalculate_all_stats` replay design makes this cheap: snapshot
   `self.rounds`.

---

## P2 — Packaging & tooling

0. **Decide a license** before publishing (e.g. GPL-3.0 or MIT). The
   README currently says "all rights reserved" until one is added. This
   is the maintainers' decision.
1. ~~**`pyproject.toml`**~~: done in v1.3 (`sistm` GUI launcher,
   version from `backend.__version__`; wheel build and install
   verified). **Before uploading to PyPI**, move the packages under a
   `sistm` namespace (`sistm.backend`, `sistm.frontend`): the top-level
   names `backend`/`frontend` would collide with other packages.
   It's a mechanical import rewrite, the same as the v1.2 move.
2. **Windows executable** via PyInstaller (one-folder build including
   assets) so organizers don't need Python.
3. ~~**CI**~~: `.github/workflows/tests.yml` added in v1.3. It hasn't
   run yet, because the repo has no remote; check the first run,
   especially the Linux Qt libraries step.
4. **Lint/format:** add `ruff` with a config that matches the existing
   style. Format in one dedicated commit, never mixed into feature
   changes.
5. **Versioning:** `backend.__version__` + `CHANGELOG.md` done in
   v1.3. Still open: write the version into saved JSON. Saved files already have
   implicit schema versions (`late_entry_missed_rounds` etc. default
   when missing); make that explicit with a `schema_version` key.
6. **Logging:** the engine narrates with `print()`. If replaced, do it
   everywhere at once with `logging` (CLAUDE.md), so the GUI can show
   or hide the pairing log.
