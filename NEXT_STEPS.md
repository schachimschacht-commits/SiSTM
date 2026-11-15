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

### P0-1 `Player.color_streak()` double-counts after a trailing bye 🧪
- **Where:** `backend/engine/Player.py` (and the identical copy in
  `backend/state/Player.py`).
- **Bug:** when `colors[-1] == 'bye'`, `last_color = colors[-2]`, but the
  counting loop also starts at index `len-2`, so that color is counted
  twice. `['W','B','bye']` → `('B', 2)` instead of `('B', 1)`.
- **Effect:** in the round right after their bye, every player is
  treated as having two of the same color in a row.
  `check_color_constraint` then forbids a color that is actually legal.
  Legal pairings get rejected, which feeds P0-2 and P0-3.
- **Fix:** compute the streak over `[c for c in colors if c != 'bye']`.
- **Tests:** `test_absolute_criteria.py::test_single_color_before_trailing_bye_is_not_a_streak`.

### P0-2 Fallback hands out byes to bye-ineligible players (and many per round) 🧪
- **Where:** `backend/engine/pair_round.py`, the "Final downfloaters
  remaining get a bye" block.
- **Bug:** when the last bracket can't be paired, every leftover
  downfloater gets a bye. That block ignores `had_pairing_bye`
  (breaking the CLAUDE.md invariant) and can produce several byes in
  one round. Each bye is scored `1-0` immediately by
  `SwissTournament.start_next_round`, so these are **free points**.
- **Evidence:** 15 players received a second bye across the 105
  simulated events. Pinned case: 5 players, round 4, where a legal
  pairing exists but all five players get a bye.
- **Fix, in two parts:**
  1. The fallback must never award a bye. Raise a clear, arbiter-facing
     error instead, for example "Round N cannot be paired without
     breaking an absolute criterion; players X, Y, Z remain".
  2. Root-cause why `pair_bracket` misses the legal pairing for the
     bracket `[P03 + downfloater P00]` in the pinned state. Fixing P0-1
     removes most cases: in the simulation, double byes dropped from
     15 to 3. The remainder is still to be explained.
- **Tests:** `test_bye_eligibility.py::test_failed_bracket_does_not_hand_out_second_byes`.

### P0-3 "Big Problem, not pairable" although a legal pairing exists 🧪
- **Where:** raised in `generate_candidates_with_alternations.py`,
  reached via `pair_bracket` → `find_valid_candidate`.
- **Evidence:** in an 11-player event, round 6 crashes. `is_pairable`
  confirms a legal pairing exists once P02 has the bye, and P02 is
  exactly who `assign_bye` picks. In the simulation, 14 of the 105
  events crashed; this number did not improve with the P0-1 fix. Some
  of those crashes are genuine: in 6 players/5 rounds the remaining
  field has no legal pairing at all. Those still need the clear error
  message from P0-2.
- **Likely area:** the interaction of the C4 downfloat choice in
  `pair_round` (picks floaters by a heuristic sort, not by FIDE
  order) with bracket-level candidate generation. Start by checking
  whether the C4 floater selection leaves a bracket that is pairable
  by `is_pairable` but not by the transposition/exchange search.
- **Tests:** `test_pair_round_saved_tournaments.py::test_pairs_whenever_a_legal_pairing_exists`.

### P0-4 Tell arbiters about P0-1…P0-3
`docs/FIDE_DEVIATIONS.md` currently lists only *intentional*
approximations. Until P0-1 to P0-3 are fixed, add a short "Known
defects" section there so organizers deciding whether to trust the
pairings for a rated event can see them.

---

## P1 — FIDE conformance gaps

Verify each item against the current handbook text
(https://handbook.fide.com/chapter/C0403202602) before implementing.
Article numbers below are deliberately omitted where not yet checked.

1. **Absolute colour preference is only half-implemented.**
   `check_color_constraint` enforces "not the same colour three times
   in a row" only. The Dutch system also treats a colour difference
   beyond ±1 as an absolute preference: two players with the same
   absolute preference must not meet. It also has a topscorer
   exception in the final round. Neither is implemented.
2. **The bye is chosen before pairing, outside the completion check.**
   `assign_bye` runs first: lowest score, then highest TPN. In FIDE
   Dutch, the pairing-allocated bye falls out of pairing the lowest
   bracket and must keep the round completable. At minimum, only
   choose a bye whose removal leaves the field `is_pairable`. That's
   cheap, because `is_pairable` already exists.
3. **Forfeits aren't modeled.** There is no forfeit result in the GUI.
   `had_forfeit_win` is saved/loaded and checked by `assign_bye` but
   never set. Forfeited games would currently count as played for
   rematch purposes and for Buchholz. Add `+:-`, `-:+` and `-:-`
   results; set `had_forfeit_win` (and "scored without playing") for
   bye eligibility; exclude forfeits from colour history and from the
   no-rematch set as FIDE specifies. This needs a new persistent field
   per the `_recalculate_all_stats` rule in CLAUDE.md.
4. **D2: quality criteria (C6–C21).** Only colour preferences are
   scored, and they're summed rather than compared hierarchically.
   Float history isn't tracked at all (`floatingHistory` is commented
   out in `_recalculate_all_stats`). Implementation order: (a) record
   up/down-floats per round as a replayable field; (b) make
   `how_perfect_is_candidate` return a tuple ordered by criterion
   priority, compared lexicographically; (c) add the criteria one at a
   time, each with a test.
5. **C4 downfloater choice.** `pair_round` sorts C4 candidates by
   (max score, sum score, max rating, sum rating, −min TPN). Check this
   against the FIDE rule for choosing which players float. It's a
   tie-break decision, and per D3 it must be recorded in
   `docs/FIDE_DEVIATIONS.md` if it deviates.
6. **D1/D3 performance approximations.** Keep them, but expose
   `STRICT_FIDE_MODE` in the GUI (for example under Tournament
   settings), and print a note in the pairing narration when the D1
   cap actually cut a search short.
7. **Reference cross-check.** Add a TRF(x) exporter and compare
   SiSTM's pairings against bbpPairings or JaVaFo on many generated
   tournaments. This is the only practical way to *demonstrate*
   conformance; the unit tests can only check the rules we already
   know about.

---

## P1 — Test gaps

1. **Simulation/property test** (once P0-1/P0-2 are fixed): play
   hundreds of random tournaments and assert the absolute invariants
   every round. The invariants are: no rematch, no third consecutive
   colour, at most one bye, never to a `had_pairing_bye` player, and
   every active player paired. Mark it `@pytest.mark.slow`.
   `hypothesis` is a good fit. The ad-hoc script that found P0-1 to
   P0-3 is a ready starting point.
2. **Engine internals** currently have no direct tests:
   `Bracket` (S1/S2 split, `add_downfloater`), `generate_transpositions`,
   `generate_exchanges` (FIDE exchange order), `find_valid_candidate`
   (including the D1 cap vs. `STRICT_FIDE_MODE`), `assign_colors_to_pair`
   (colour allocation rules, initial colour), `how_perfect_is_candidate`.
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
2. **Pairing failures:** show the arbiter what went wrong and what to
   do (see P0-2), not a raw exception string. Offer "pair manually /
   override" for genuinely unpairable rounds.
3. **Result entry:** forfeits (P1-3), requested half-/zero-point byes,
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
