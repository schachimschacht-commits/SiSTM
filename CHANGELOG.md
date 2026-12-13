# Changelog

## 1.3.0 — unreleased

### Pairing engine
- **Much faster candidate search with identical pairings.** Illegal
  transpositions are skipped instead of generated and rejected. Worst
  round for 75 players went from 112 s to 0.6 s; 150 players now take
  about 4 s per round.
- **Colour allocation follows FIDE Art. 5.2** (absolute/strong/mild
  preferences, alternation, ranking, initial colour). Previously a
  player's only colour preference could be overridden.
- **Absolute colour preference by colour difference** (|W−B| > 1,
  C3 / Art. 1.7.1) is now enforced, not only "two in a row". In
  simulations, players ending with a colour imbalance of 3 or more
  dropped from 32 to 0.
- **Limbo handling** (Art. 3.2.4): surplus moved-down players float on
  instead of crashing with "Big Problem, not pairable".
- The initial colour (Art. 5.1) is saved with the tournament.
- TPNs are fixed from round 1, even after rating corrections in the
  player table.

### GUI
- Printable pairing list (PDF, Ctrl+P).
- Standings show rank, rating, points, Buchholz, progressive score.
- **Player edits are saved immediately.** Name, sex and rating changes
  in the player table go straight to the tournament (and the next
  autosave). Before, they only reached it when round 1 started, so
  saving earlier lost them. Invalid values are rejected on entry.
- **Players can be renamed** at any time (double-click the name), also
  after the start: pairings, history, standings and withdrawals follow.
  Ratings are locked once round 1 is paired; sex stays editable.
- Sex is chosen from M / W / D (F is accepted as W).
- Creating a tournament whose name already has an autosave asks before
  overwriting it. Before, the default name "Swiss Tournament" silently
  replaced the previous tournament of that name.
- File menu: Open (Ctrl+O), Print Pairings, Export Report (Ctrl+E).
  Help → About.
- Autosave falls back to `Documents/SiSTM` when `./tournaments` doesn't
  exist, and failures are reported in the status bar.

### Project
- `pyproject.toml` (installable, `sistm` launcher), README, GitHub
  Actions workflow.
- Late entrants never receive the pairing-allocated bye: recorded as a
  deliberate organizer policy (FIDE_DEVIATIONS N3).

## 1.2.0

- Restructured into `frontend/`, `backend/state/`, `backend/bridge/`,
  `backend/engine/`; pytest suite; `requirements.txt`.
- Fixed: colour streak counted twice after a bye, wrongly forcing
  colours in the round after a bye.
- Fixed: unpairable rounds handed out extra byes (worth a point each),
  including second byes. Now the round is refused with a clear message
  for the Chief Arbiter (FIDE Art. 1.9.3), and the GUI shows it.
- `docs/FIDE_DEVIATIONS.md` lists all known non-conformances with
  article references.

## 1.1.0

- Initial version (flat file layout).
