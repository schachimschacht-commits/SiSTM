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
    tournament.gui = window            # round 1 reads ratings from this table
    window.tournament = tournament
    window.update_players_list()
    return tournament


def test_bad_rating_blocks_round_one(window) -> None:
    tournament = _gui_tournament(window)
    window.players_table.item(2, 2).setText("15OO")
    window.start_round()
    assert tournament.current_round == 0
    assert not tournament.tournament_started
    kind, _, text = window.shown[-1]
    assert kind == "warning"
    assert "15OO" in text


def test_valid_table_starts_round_and_locks_ratings(window) -> None:
    tournament = _gui_tournament(window)
    window.players_table.item(3, 2).setText("2500")      # correction before start
    window.start_round()
    assert tournament.current_round == 1
    assert tournament.players["P03"].rating == 2500
    assert tournament.players["P03"].tpn == 1
    window.update_players_list()
    for row in range(window.players_table.rowCount()):
        for col in (0, 1, 2):
            flags = window.players_table.item(row, col).flags()
            assert not flags & Qt.ItemIsEditable


def test_names_are_never_editable_before_start(window) -> None:
    _gui_tournament(window)
    assert not window.players_table.item(0, 0).flags() & Qt.ItemIsEditable
    assert window.players_table.item(0, 2).flags() & Qt.ItemIsEditable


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
