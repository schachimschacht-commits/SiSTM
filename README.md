# SiSTM — Schach im Schacht Tournament Manager

A desktop application for running Swiss-system chess tournaments, with a
pairing engine that follows the **FIDE Dutch System**
([FIDE Handbook C.04.3](https://handbook.fide.com/chapter/C0403202602)).

Built for club events of the *Schach im Schacht* chess group: register
players, pair rounds, enter results, print pairing lists, and export
standings, all from one window.

## Features

- **FIDE Dutch System pairings**: score brackets, floaters, no
  rematches, absolute colour preferences (C1–C3), colour allocation per
  Art. 5.2, pairing-allocated bye per C2.
- **Honest about impossible rounds**: if a round can't be paired under
  the absolute criteria, the program says so and leaves the decision to
  the Chief Arbiter (Art. 1.9.3). It never hands out extra byes or drops
  players.
- **Late entries and withdrawals** during the tournament.
- **Result corrections**: edit any past result or delete rounds and
  re-pair; all scores and tiebreaks are recomputed from the round
  history.
- **Standings** with Buchholz and progressive score.
- **PDF output**: pairing list for the current round (Ctrl+P) and a
  full tournament report (Ctrl+E).
- **Autosave** after every change; tournaments are plain JSON files.
- Fast: a 100-player round pairs in 1–2 seconds, 150 players in a few seconds.

## FIDE conformance

The engine aims at the FIDE rules but isn't certified. Every known
difference is documented in [`docs/FIDE_DEVIATIONS.md`](docs/FIDE_DEVIATIONS.md),
including one deliberate organizer policy: **late entrants never receive
the pairing-allocated bye.** For FIDE-rated events, have the arbiter
check pairings against endorsed software (e.g. JaVaFo or bbpPairings).

## Installation

Requires Python 3.10 or newer.

```bash
git clone <repository-url> sistm
cd sistm
pip install -r requirements.txt
```

Or install it as a package, which provides a `sistm` launcher:

```bash
pip install .
sistm
```

## Running

From the project folder:

```bash
python main.py
```

### Typical workflow

1. **Setup**: enter the tournament name and number of rounds, then
   *Create Tournament* (or *Load Tournament* / *File → Open* to continue
   a saved one).
2. **Players**: add players with sex and rating. Ratings can still be
   corrected in the table until round 1 starts.
3. **Current Round**: *Start Next Round* pairs the round. *Print
   Pairings (PDF)* creates the list for the venue wall. Double-click a
   game to enter its result, then *Submit Round Results*.
4. **Standings**: live ranking; *Export to PDF* for the final report.
5. **History Editing**: correct earlier results or delete rounds to
   re-pair them.

### Where files are saved

- Autosaves go to `./tournaments/` if that folder exists in the
  directory you start the program from, otherwise to
  `Documents/SiSTM` in your home folder. The status bar shows each
  autosave and reports failures.
- *File → Save* writes a copy wherever you choose.

## Development

```bash
pip install -r requirements.txt
python -m pytest            # ~260 tests, a few seconds
```

- `CLAUDE.md` describes the architecture, the layering rules, and the
  domain invariants (bye eligibility, late entries, replay of results).
- `NEXT_STEPS.md` is the prioritized roadmap and list of known bugs.
- `docs/project_structure.txt` is a tree of the source; regenerate it
  with `python docs/project_structure.py`.

```
frontend/         PySide6 GUI
backend/state/    tournament state, save/load, result replay
backend/bridge/   converts state <-> engine
backend/engine/   FIDE Dutch pairing engine (pure Python, no GUI)
tests/            pytest suite
tournaments/      your saved tournaments (local only, not in git)
```

## License

To be decided by the maintainers. Until a license is added, all rights
are reserved.
