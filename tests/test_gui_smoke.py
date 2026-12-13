"""Headless GUI smoke tests (Qt offscreen platform, no pytest-qt needed)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path
from typing import List

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

import frontend.TournamentGUI as gui_module
from backend import __version__
from backend.state.SwissTournament import SwissTournament
from frontend.create_pairings_pdf import _format_points, _scores_before_last_round, create_pairings_pdf
from tests.conftest import TOURNAMENTS_DIR
from tests.helpers import new_tournament

SOMMERFEST = TOURNAMENTS_DIR / "Schach im Schacht Sommerfest 2026_autosave.json"
WITH_PENDING_BYE_ROUND = TOURNAMENTS_DIR / "Swiss Tournament_autosave.json"


@pytest.fixture(scope="module")
def app() -> QApplication:
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(app, monkeypatch):
    # Never block on dialogs; record them instead.
    shown: List[tuple] = []
    for kind in ("information", "warning", "critical"):
        monkeypatch.setattr(gui_module.QMessageBox, kind,
                            staticmethod(lambda parent, title, text, *a, _k=kind: shown.append((_k, title, text))))
    monkeypatch.setattr(gui_module.QMessageBox, "about",
                        staticmethod(lambda parent, title, text: shown.append(("about", title, text))))
    w = gui_module.TournamentGUI()
    w.auto_save_timer.stop()
    # Never autosave from tests: closeEvent() autosaves too, and a test
    # tournament named like a real one would overwrite tournaments/*.json.
    w.schedule_auto_save = lambda: None
    w.auto_save = lambda: None
    w.shown = shown
    yield w
    w.close()


def _load(window, path: Path, monkeypatch) -> None:
    monkeypatch.setattr(gui_module.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(path), "")))
    window.load_tournament()


def test_window_title_shows_version(window) -> None:
    assert __version__ in window.windowTitle()


def test_about_dialog_mentions_version_and_fide(window) -> None:
    window.show_about()
    kind, _, text = window.shown[-1]
    assert kind == "about"
    assert __version__ in text
    assert "handbook.fide.com" in text


def test_file_menu_has_open_print_and_export(window) -> None:
    from PySide6.QtGui import QAction
    texts = [a.text() for a in window.findChildren(QAction)]
    assert "Open Tournament..." in texts
    assert "Print Pairings (PDF)..." in texts
    assert "Export Tournament Report (PDF)..." in texts


def test_standings_columns(window, monkeypatch) -> None:
    _load(window, SOMMERFEST, monkeypatch)
    window.update_standings()
    table = window.standings_table
    headers = [table.horizontalHeaderItem(c).text() for c in range(table.columnCount())]
    assert headers == ["Rk", "Name", "Rating", "Points", "Buchholz", "Progressive", "Status"]
    standings = window.tournament.get_standings()
    assert table.rowCount() == len(standings)
    for row, player in enumerate(standings):
        assert table.item(row, 0).text() == str(row + 1)
        assert table.item(row, 1).text() == player.name
        assert float(table.item(row, 5).text()) == player.sum_points


def test_pairings_pdf_is_written(tmp_path: Path) -> None:
    tournament = SwissTournament.load_from_file(str(SOMMERFEST))
    out = tmp_path / "pairings.pdf"
    create_pairings_pdf(tournament, str(out))
    assert out.read_bytes().startswith(b"%PDF")


def test_pairings_pdf_uses_scores_before_the_round() -> None:
    # Round 4 of this file: 'dxs' got the bye, already scored (+1) on pairing.
    tournament = SwissTournament.load_from_file(str(WITH_PENDING_BYE_ROUND))
    before = _scores_before_last_round(tournament)
    assert before["dxs"] == tournament.players["dxs"].score - 1


def test_pairings_pdf_needs_a_round(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        create_pairings_pdf(new_tournament(2, 1), str(tmp_path / "x.pdf"))


@pytest.mark.parametrize("points, text", [(0, "0"), (0.5, "½"), (2.0, "2"), (3.5, "3½")])
def test_format_points(points: float, text: str) -> None:
    assert _format_points(points) == text


def _gui_tournament(window, n: int = 4) -> SwissTournament:
    tournament = new_tournament(n, 3)
    tournament.gui = window
    window.tournament = tournament
    window.update_players_list()
    return tournament


def _row_of(window, name: str) -> int:
    for row in range(window.players_table.rowCount()):
        if window._player_name_at(row) == name:
            return row
    raise LookupError(name)


def test_table_edits_reach_the_tournament_immediately(window, tmp_path: Path) -> None:
    # The v1.3 bug: edits lived only in the table until round 1, so a save
    # before the start lost them.
    tournament = _gui_tournament(window)
    window.players_table.item(_row_of(window, "P03"), 2).setText("2500")
    window.players_table.item(_row_of(window, "P02"), 1).setText("w")
    window.players_table.item(_row_of(window, "P01"), 0).setText("Anna Example")
    assert tournament.players["P03"].rating == 2500
    assert tournament.players["P03"].tpn == 1
    assert tournament.players["P02"].sex == "W"
    assert "Anna Example" in tournament.players and "P01" not in tournament.players

    path = tmp_path / "t.json"
    tournament.save_to_file(str(path))
    loaded = SwissTournament.load_from_file(str(path))
    assert loaded.players["P03"].rating == 2500
    assert loaded.players["P02"].sex == "W"
    assert "Anna Example" in loaded.players


def test_bad_rating_is_rejected_and_reset(window, app) -> None:
    tournament = _gui_tournament(window)
    row = _row_of(window, "P02")
    old = tournament.players["P02"].rating
    window.players_table.item(row, 2).setText("15OO")
    kind, _, text = window.shown[-1]
    assert kind == "warning" and "15OO" in text
    assert tournament.players["P02"].rating == old
    app.processEvents()                                  # deferred table reset
    assert window.players_table.item(_row_of(window, "P02"), 2).text() == str(old)


def test_duplicate_name_is_rejected(window) -> None:
    tournament = _gui_tournament(window)
    window.players_table.item(_row_of(window, "P01"), 0).setText("P02")
    assert window.shown[-1][0] == "warning"
    assert set(tournament.players) == {"P00", "P01", "P02", "P03"}


def test_after_start_only_ratings_are_locked(window) -> None:
    tournament = _gui_tournament(window)
    window.start_round()
    assert tournament.current_round == 1
    window.update_players_list()
    for row in range(window.players_table.rowCount()):
        assert window.players_table.item(row, 0).flags() & Qt.ItemIsEditable
        assert window.players_table.item(row, 1).flags() & Qt.ItemIsEditable
        assert not window.players_table.item(row, 2).flags() & Qt.ItemIsEditable


def test_rename_after_start_updates_round_views(window, app) -> None:
    tournament = _gui_tournament(window)
    window.start_round()
    window.players_table.item(_row_of(window, "P00"), 0).setText("Bob")
    app.processEvents()
    games = tournament.rounds[-1]
    assert any("Bob" in (g.white, g.black) for g in games)
    shown_names = set()
    for row in range(window.standings_table.rowCount()):
        shown_names.add(window.standings_table.item(row, 1).text())
    assert "Bob" in shown_names and "P00" not in shown_names


def _create(window, monkeypatch, tmp_path: Path, answer) -> List[str]:
    asked: List[str] = []
    monkeypatch.setattr(gui_module, "autosave_directory", lambda: tmp_path)
    monkeypatch.setattr(gui_module.QMessageBox, "question",
                        staticmethod(lambda parent, title, text, *a: asked.append(text) or answer))
    window.name_entry.setText("Club Night")
    window.rounds_entry.setText("5")
    window.create_tournament()
    return asked


def test_create_tournament_warns_before_overwriting_an_autosave(window, monkeypatch, tmp_path: Path) -> None:
    (tmp_path / "Club Night_autosave.json").write_text("{}")
    asked = _create(window, monkeypatch, tmp_path, gui_module.QMessageBox.No)
    assert len(asked) == 1 and "Club Night" in asked[0]
    assert window.tournament is None


def test_create_tournament_with_new_name_does_not_ask(window, monkeypatch, tmp_path: Path) -> None:
    asked = _create(window, monkeypatch, tmp_path, gui_module.QMessageBox.No)
    assert asked == []
    assert window.tournament.name == "Club Night"


def test_add_player_rejects_bad_rating(window) -> None:
    tournament = _gui_tournament(window)
    window.player_name_entry.setText("New")
    window.player_rating_entry.setText("abc")
    window.add_player()
    assert "New" not in tournament.players
    assert window.shown[-1][0] == "warning"


def test_autosave_directory_prefers_local_tournaments_folder(tmp_path: Path, monkeypatch) -> None:
    from frontend.autosave_directory import autosave_directory
    monkeypatch.chdir(tmp_path)
    (tmp_path / "tournaments").mkdir()
    assert autosave_directory() == Path("tournaments")


def test_autosave_directory_falls_back_to_documents(tmp_path: Path, monkeypatch) -> None:
    from frontend.autosave_directory import autosave_directory
    workdir = tmp_path / "somewhere"
    workdir.mkdir()
    home = tmp_path / "home"
    monkeypatch.chdir(workdir)
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("HOME", str(home))
    result = autosave_directory()
    assert result == home / "Documents" / "SiSTM"
    assert result.is_dir()
    assert not (workdir / "tournaments").exists()


def test_failed_autosave_is_reported_in_status_bar(window, monkeypatch) -> None:
    window.tournament = new_tournament(2, 1)

    def boom(filename):
        raise PermissionError("read-only")
    monkeypatch.setattr(window.tournament, "save_to_file", boom)
    gui_module.TournamentGUI.auto_save(window)     # the real method (fixture stubs it)
    assert "AUTOSAVE FAILED" in window.statusBar().currentMessage()
