import os
from datetime import datetime
from PySide6.QtWidgets import (QMainWindow, QTabWidget, QWidget, QVBoxLayout, 
                               QHBoxLayout, QLabel, QLineEdit, QPushButton, 
                               QTableWidget, QTableWidgetItem, QMessageBox, 
                               QFileDialog, QDialog, QRadioButton, QButtonGroup,
                               QGroupBox, QHeaderView, QSpinBox, QComboBox, QMenu,
                               QApplication)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QColor, QAction, QKeySequence, QIcon

from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from PySide6.QtWidgets import QHeaderView

from backend import __version__
from backend.state.SwissTournament import SwissTournament, ALLOWED_SEXES, MAX_RATING
from frontend.autosave_directory import autosave_directory
from frontend.create_pairings_pdf import create_pairings_pdf

FIDE_HANDBOOK_URL = "https://handbook.fide.com/chapter/C0403202602"


class TournamentGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"Schach im Schacht - Tournament Manager {__version__}")
        self.setGeometry(100, 100, 1000, 650)
        self.setMinimumSize(800, 550)
        
        self.tournament = None
        self.current_results = {}
        
        self.setup_ui()
        self.setup_menu()
        
        # Auto-save timer
        self.auto_save_timer = QTimer()
        self.auto_save_timer.timeout.connect(self.auto_save)
        self.auto_save_timer.setSingleShot(True)

        # Two levels up: this file moved into frontend/ in v1.2; the path
        # still resolves to the same figures/ directory as in v1.1.
        logo_path = os.path.join(os.path.dirname(__file__), "..", "..", "figures", "schachti-transparent_clipped.png")
        if os.path.exists(logo_path):
            self.setWindowIcon(QIcon(logo_path))
        
    def setup_ui(self):
        # Create central widget and main layout
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        
        # Create tab widget
        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)
        
        # Create tabs
        self.create_setup_tab()
        self.create_players_tab()
        self.create_round_tab()
        self.create_standings_tab()
        self.create_history_tab()
    
    def setup_menu(self):
        menubar = self.menuBar()
        file_menu = menubar.addMenu("&File")

        open_action = QAction("Open Tournament...", self)
        open_action.setShortcut(QKeySequence.Open)  # Ctrl+O
        open_action.triggered.connect(self.load_tournament)
        file_menu.addAction(open_action)

        save_action = QAction("Save Tournament", self)
        save_action.setShortcut(QKeySequence.Save)  # Ctrl+S / Cmd+S
        save_action.triggered.connect(self.save_tournament)
        file_menu.addAction(save_action)

        file_menu.addSeparator()

        pairings_action = QAction("Print Pairings (PDF)...", self)
        pairings_action.setShortcut(QKeySequence.Print)  # Ctrl+P
        pairings_action.triggered.connect(self.export_pairings_pdf)
        file_menu.addAction(pairings_action)

        report_action = QAction("Export Tournament Report (PDF)...", self)
        report_action.setShortcut(QKeySequence("Ctrl+E"))
        report_action.triggered.connect(self.export_pdf)
        file_menu.addAction(report_action)

        file_menu.addSeparator()

        exit_action = QAction("Exit", self)
        exit_action.setShortcut(QKeySequence.Quit)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        help_menu = menubar.addMenu("&Help")
        about_action = QAction("About", self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

    def show_about(self):
        """Version, pairing system and conformance notes."""
        QMessageBox.about(
            self,
            "About",
            f"<h3>Schach im Schacht - Tournament Manager {__version__}</h3>"
            "<p>Swiss-system pairings following the FIDE Dutch System "
            f"(<a href='{FIDE_HANDBOOK_URL}'>FIDE Handbook C.04.3</a>).</p>"
            "<p>Known deviations from the FIDE rules are documented in "
            "<i>docs/FIDE_DEVIATIONS.md</i>. If a round cannot be paired, "
            "the program stops and leaves the decision to the Chief Arbiter "
            "(Art. 1.9.3).</p>"
        )

    def create_setup_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        # Add stretch at top to center content vertically
        layout.addStretch()
        
        # Title
        title = QLabel("Tournament Setup")
        title_font = QFont("Arial", 16, QFont.Bold)
        title.setFont(title_font)
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)
        layout.addSpacing(30)
        
        # Create a centered container for the form
        form_container = QWidget()
        form_layout = QVBoxLayout(form_container)
        form_layout.setContentsMargins(0, 0, 0, 0)
        
        # Tournament name
        name_label = QLabel("Tournament Name:")
        form_layout.addWidget(name_label)
        self.name_entry = QLineEdit("Swiss Tournament")
        self.name_entry.setMinimumWidth(400)
        form_layout.addWidget(self.name_entry)
        form_layout.addSpacing(15)
        
        # Number of rounds
        rounds_label = QLabel("Number of Rounds:")
        form_layout.addWidget(rounds_label)
        self.rounds_entry = QLineEdit("7")
        self.rounds_entry.setMinimumWidth(400)
        form_layout.addWidget(self.rounds_entry)
        form_layout.addSpacing(25)
        
        # Create tournament button
        create_btn = QPushButton("Create Tournament")
        create_btn.clicked.connect(self.create_tournament)
        create_btn.setMinimumHeight(35)
        form_layout.addWidget(create_btn)
        form_layout.addSpacing(10)
        
        # Load tournament button
        load_btn = QPushButton("Load Tournament")
        load_btn.clicked.connect(self.load_tournament)
        load_btn.setMinimumHeight(35)
        form_layout.addWidget(load_btn)
        form_layout.addSpacing(15)
        
        # Status label
        self.setup_status = QLabel("")
        self.setup_status.setStyleSheet("color: green; font-size: 11pt;")
        self.setup_status.setAlignment(Qt.AlignCenter)
        self.setup_status.setWordWrap(True)
        form_layout.addWidget(self.setup_status)
        
        # Center the form horizontally
        h_layout = QHBoxLayout()
        h_layout.addStretch()
        h_layout.addWidget(form_container)
        h_layout.addStretch()
        
        layout.addLayout(h_layout)
        layout.addStretch()
        
        self.tabs.addTab(tab, "Setup")
        
    def create_players_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        # Title
        title = QLabel("Manage Players")
        title_font = QFont("Arial", 16, QFont.Bold)
        title.setFont(title_font)
        layout.addWidget(title)
        
        # Add player section
        add_group = QGroupBox("Add Player")
        add_layout = QHBoxLayout(add_group)
        
        add_layout.addWidget(QLabel("Name:"))
        self.player_name_entry = QLineEdit()
        self.player_name_entry.setMinimumWidth(150)
        self.player_name_entry.returnPressed.connect(self.add_player)
        add_layout.addWidget(self.player_name_entry)
        
        add_layout.addWidget(QLabel("Sex:"))
        self.player_sex_entry = QComboBox()
        self.player_sex_entry.addItems(list(ALLOWED_SEXES))
        self.player_sex_entry.setToolTip("M = male, W = female, D = diverse")
        add_layout.addWidget(self.player_sex_entry)
        
        add_layout.addWidget(QLabel("Rating:"))
        self.player_rating_entry = QLineEdit("1200")
        self.player_rating_entry.setMaximumWidth(80)
        self.player_rating_entry.returnPressed.connect(self.add_player)
        add_layout.addWidget(self.player_rating_entry)
        
        add_player_btn = QPushButton("Add Player")
        add_player_btn.clicked.connect(self.add_player)
        add_layout.addWidget(add_player_btn)
        
        layout.addWidget(add_group)
        
        # Players list
        list_group = QGroupBox("Players")
        list_layout = QVBoxLayout(list_group)
        
        self.players_table = QTableWidget()
        self.players_table.setColumnCount(4)
        self.players_table.setHorizontalHeaderLabels(["Name", "Sex", "Rating", "Status"])
        self.players_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.players_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.players_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.players_table.customContextMenuRequested.connect(self.show_players_context_menu)
        # Every edit goes straight to the tournament (no read-back later).
        self.players_table.itemChanged.connect(self.on_player_item_changed)

        list_layout.addWidget(self.players_table)
        
        # Status label
        self.players_status = QLabel("")
        self.players_status.setStyleSheet("color: blue;")
        list_layout.addWidget(self.players_status)
        
        layout.addWidget(list_group)
        
        self.tabs.addTab(tab, "Players")
        
    def create_round_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        # Title
        title = QLabel("Round Management")
        title_font = QFont("Arial", 16, QFont.Bold)
        title.setFont(title_font)
        layout.addWidget(title)
        
        # Round info
        self.round_info = QLabel("No tournament created")
        round_info_font = QFont("Arial", 12)
        self.round_info.setFont(round_info_font)
        layout.addWidget(self.round_info)
        
        # Start round button
        self.start_round_btn = QPushButton("Start Next Round")
        self.start_round_btn.clicked.connect(self.start_round)
        self.start_round_btn.setEnabled(False)

        self.print_pairings_btn = QPushButton("Print Pairings (PDF)")
        self.print_pairings_btn.clicked.connect(self.export_pairings_pdf)

        round_buttons = QHBoxLayout()
        round_buttons.addWidget(self.start_round_btn, 3)
        round_buttons.addWidget(self.print_pairings_btn, 1)
        layout.addLayout(round_buttons)
        
        # Results table
        results_group = QGroupBox("Enter Results")
        results_layout = QVBoxLayout(results_group)
        
        self.results_table = QTableWidget()
        self.results_table.setColumnCount(5)
        self.results_table.setHorizontalHeaderLabels(["White", "Score", "Result", "Score", "Black"])
        self.results_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.results_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.results_table.doubleClicked.connect(self.edit_result)
        results_layout.addWidget(self.results_table)
        
        layout.addWidget(results_group)
        
        # Submit results button
        self.submit_results_btn = QPushButton("Submit Round Results")
        self.submit_results_btn.clicked.connect(self.submit_results)
        self.submit_results_btn.setEnabled(False)
        layout.addWidget(self.submit_results_btn)
        
        self.tabs.addTab(tab, "Current Round")
    
    def create_history_tab(self):
        """New tab for viewing and editing previous rounds"""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        # Title
        title = QLabel("Round History & Editing")
        title_font = QFont("Arial", 16, QFont.Bold)
        title.setFont(title_font)
        layout.addWidget(title)
        
        # Round selector
        selector_layout = QHBoxLayout()
        selector_layout.addWidget(QLabel("Select Round:"))
        self.history_round_selector = QSpinBox()
        self.history_round_selector.setMinimum(1)
        self.history_round_selector.setValue(1)
        self.history_round_selector.valueChanged.connect(self.load_history_round)
        selector_layout.addWidget(self.history_round_selector)
        selector_layout.addStretch()
        layout.addLayout(selector_layout)
        
        # History table
        history_group = QGroupBox("Round Results")
        history_layout = QVBoxLayout(history_group)
        
        self.history_table = QTableWidget()
        self.history_table.setColumnCount(3)
        self.history_table.setHorizontalHeaderLabels(["White", "Black", "Result"])
        self.history_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.history_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.history_table.doubleClicked.connect(self.edit_history_result)
        history_layout.addWidget(self.history_table)
        
        layout.addWidget(history_group)
        
        # Info label
        info_label = QLabel("Double-click on a game to edit its result. "
                          "Editing results will recalculate all statistics correctly.")
        info_label.setWordWrap(True)
        info_label.setStyleSheet("color: #666; font-style: italic;")
        layout.addWidget(info_label)
        
        # Delete rounds section
        delete_group = QGroupBox("Delete Rounds")
        delete_layout = QVBoxLayout(delete_group)
        
        delete_info = QLabel("Delete all rounds from a certain round onwards. "
                            "This allows you to re-pair rounds after correcting results.")
        delete_info.setWordWrap(True)
        delete_layout.addWidget(delete_info)
        
        delete_controls = QHBoxLayout()
        delete_controls.addWidget(QLabel("Delete from round:"))
        self.delete_from_round = QSpinBox()
        self.delete_from_round.setMinimum(1)
        self.delete_from_round.setValue(1)
        delete_controls.addWidget(self.delete_from_round)
        delete_controls.addStretch()
        
        delete_btn = QPushButton("Delete Rounds")
        delete_btn.clicked.connect(self.delete_rounds)
        delete_btn.setStyleSheet("background-color: #d9534f; color: white;")
        delete_controls.addWidget(delete_btn)
        
        delete_layout.addLayout(delete_controls)
        layout.addWidget(delete_group)
        
        self.tabs.addTab(tab, "History Editing")
        
    def create_standings_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        # Title
        title = QLabel("Tournament Standings")
        title_font = QFont("Arial", 16, QFont.Bold)
        title.setFont(title_font)
        layout.addWidget(title)
        
        # Standings table
        self.standings_table = QTableWidget()
        self.standings_table.setColumnCount(7)
        self.standings_table.setHorizontalHeaderLabels(
            ["Rk", "Name", "Rating", "Points", "Buchholz", "Progressive", "Status"])
        self.standings_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.standings_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.standings_table.verticalHeader().setVisible(False)
        self.standings_table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.standings_table)
        
        # Export buttons
        button_layout = QHBoxLayout()
        
        export_pdf_btn = QPushButton("Export to PDF")
        export_pdf_btn.clicked.connect(self.export_pdf)
        button_layout.addWidget(export_pdf_btn)
        
        layout.addLayout(button_layout)
        
        self.tabs.addTab(tab, "Standings")
        
    def create_tournament(self):
        name = self.name_entry.text().strip()
        try:
            rounds = int(self.rounds_entry.text())
            if rounds <= 0:
                raise ValueError()
        except ValueError:
            QMessageBox.critical(self, "Error", "Please enter a valid number of rounds")
            return
        
        if not name:
            name = "Swiss Tournament"

        # The autosave file is named after the tournament: a new tournament
        # with an existing name would overwrite that tournament's file.
        existing = self._autosave_path(name)
        if existing.exists():
            reply = QMessageBox.question(
                self,
                "Tournament name already used",
                f"A saved tournament named '{name}' already exists:\n{existing}\n\n"
                "Creating a new tournament with this name will overwrite it "
                "when autosaving. Continue anyway?\n\n"
                "(Choose 'No' and pick another name, or open the existing "
                "tournament via File > Open.)",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                return
        
        self.tournament = SwissTournament(name, rounds, gui = self)
        self.setup_status.setText(f"Tournament '{name}' created with {rounds} rounds")
        self.update_round_info()
        self.update_history_controls()
        
        # Switch to players tab
        self.tabs.setCurrentIndex(1)
        self.player_name_entry.setFocus()
        
        # Auto-save
        self.schedule_auto_save()
        
    def add_player(self):
        if not self.tournament:
            QMessageBox.critical(self, "Error", "Create a tournament first")
            return
        
        name = self.player_name_entry.text().strip()
        if not name:
            QMessageBox.critical(self, "Error", "Please enter a player name")
            return
        
        sex = self.player_sex_entry.currentText()
        rating = self.player_rating_entry.text().strip()
        
        # Check if tournament has started and warn user
        if self.tournament.tournament_started:
            reply = QMessageBox.question(
                self, 
                "Late Entry",
                f"The tournament has already started (Round {self.tournament.current_round}/{self.tournament.total_rounds}).\n\n"
                f"'{name}' will be added with 0 points and will have missed {self.tournament.current_round} round(s).\n\n"
                "Do you want to continue?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            
            if reply == QMessageBox.No:
                return
        
        try:
            added = self.tournament.add_player(name, sex, rating, score=0.0)
        except ValueError as e:
            QMessageBox.warning(self, "Check player", str(e))
            return
        if not added:
            QMessageBox.warning(self, "Check player", f"A player named '{name}' already exists.")
            return
        if added:
            rating = self.tournament.players[name].rating
            self.player_name_entry.clear()
            self.player_sex_entry.setCurrentText("M")
            self.player_rating_entry.setText("1200")
            self.update_players_list()
            self.update_round_info()
            self.update_standings()
            
            if self.tournament.tournament_started:
                self.players_status.setText(
                    f"Added {name} as late entry (Rating: {rating}) (Sex: {sex})"
                )
                self.players_status.setStyleSheet("color: orange;")
            else:
                self.players_status.setText(f"Added {name} (Rating: {rating}) (Sex: {sex})")
                self.players_status.setStyleSheet("color: blue;")
            
            self.player_name_entry.setFocus()
            self.schedule_auto_save()
        else:
            QMessageBox.critical(self, "Error", f"Player '{name}' already exists")

    def show_players_context_menu(self, pos):
        item = self.players_table.itemAt(pos)
        if not item:
            return

        row = item.row()
        self.players_table.selectRow(row)

        player_name = self._player_name_at(row)

        menu = QMenu(self)

        if not self.tournament.tournament_started:
            remove_action = menu.addAction("Remove player")
            remove_action.triggered.connect(self.remove_player)
        else:
            if self.tournament.is_withdrawn(player_name):
                reinstate = menu.addAction("Reinstate player")
                reinstate.triggered.connect(self.reinstate_player)
            else:
                withdraw = menu.addAction("Withdraw player")
                withdraw.triggered.connect(self.withdraw_player)

        menu.exec(self.players_table.viewport().mapToGlobal(pos))
    
    def remove_player(self):
        if self.tournament and self.tournament.tournament_started:
            QMessageBox.warning(self, "Warning", 
                              "Cannot remove players after tournament has started.\n"
                              "Use 'Withdraw' to remove a player from future pairings.")
            return
        
        current_row = self.players_table.currentRow()
        if current_row < 0:
            QMessageBox.warning(self, "Warning", "Select a player to remove")
            return
        
        player_name = self._player_name_at(current_row)
        if self.tournament.remove_player(player_name):
            self.update_players_list()
            self.update_round_info()
            self.players_status.setText(f"Removed {player_name}")
            self.schedule_auto_save()
    
    def withdraw_player(self):
        """Withdraw a player from future pairings"""
        if not self.tournament or not self.tournament.tournament_started:
            QMessageBox.warning(self, "Warning", "Tournament must be started to withdraw players")
            return
        
        current_row = self.players_table.currentRow()
        if current_row < 0:
            QMessageBox.warning(self, "Warning", "Select a player to withdraw")
            return
        
        player_name = self._player_name_at(current_row)
        
        if self.tournament.is_withdrawn(player_name):
            QMessageBox.information(self, "Info", f"{player_name} is already withdrawn")
            return
        
        reply = QMessageBox.question(
            self,
            "Confirm Withdrawal",
            f"Withdraw {player_name} from the tournament?\n\n"
            "The player will:\n"
            "• Not be paired in future rounds\n"
            "• Remain in the tournament for Buchholz calculations\n"
            "• Keep their current score",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            if self.tournament.withdraw_player(player_name):
                self.update_players_list()
                self.update_standings()
                self.players_status.setText(f"{player_name} has been withdrawn")
                self.players_status.setStyleSheet("color: red;")
                self.schedule_auto_save()
    
    def reinstate_player(self):
        """Reinstate a withdrawn player"""
        if not self.tournament:
            return
        
        current_row = self.players_table.currentRow()
        if current_row < 0:
            QMessageBox.warning(self, "Warning", "Select a player to reinstate")
            return
        
        player_name = self._player_name_at(current_row)
        
        if not self.tournament.is_withdrawn(player_name):
            QMessageBox.information(self, "Info", f"{player_name} is not withdrawn")
            return
        
        if self.tournament.reinstate_player(player_name):
            self.update_players_list()
            self.update_standings()
            self.players_status.setText(f"{player_name} has been reinstated")
            self.players_status.setStyleSheet("color: green;")
            self.schedule_auto_save()
            
    def update_players_list(self):
        # Filling the table must not look like user edits.
        self.players_table.blockSignals(True)
        try:
            self._fill_players_table()
        finally:
            self.players_table.blockSignals(False)

    def _fill_players_table(self):
        self.players_table.setRowCount(0)
        
        if self.tournament:
            for player in self.tournament.players.values():
                row = self.players_table.rowCount()
                self.players_table.insertRow(row)
                
                # The name cell holds only the name (it is editable); the
                # status is shown as colour and tooltip instead.
                status = "Active"
                
                # Check if withdrawn
                if self.tournament.is_withdrawn(player.name):
                    status = "Withdrawn"
                # Check if late entry
                elif self.tournament.tournament_started and len(player.opponents) > 0:
                    early_byes = sum(1 for i, opp in enumerate(player.opponents) 
                                   if i < self.tournament.current_round and opp == 'bye')
                    if early_byes > 0 and player.score == 0:
                        status = "Late Entry"
                
                name_item = QTableWidgetItem(player.name)
                name_item.setData(Qt.UserRole, player.name)
                name_item.setToolTip(f"{status} - double-click to rename")
                if status == "Withdrawn":
                    name_item.setForeground(QColor(220, 53, 69))
                elif status == "Late Entry":
                    name_item.setForeground(QColor(230, 126, 34))
                sex_item = QTableWidgetItem(player.sex)
                sex_item.setToolTip("M = male, W = female, D = diverse")
                rating_item = QTableWidgetItem(str(player.rating))
                # Names and sex can always be corrected. Ratings are fixed
                # with the TPNs once round 1 is paired.
                if self.tournament.tournament_started:
                    rating_item.setFlags(rating_item.flags() & ~Qt.ItemIsEditable)
                self.players_table.setItem(row, 0, name_item)
                self.players_table.setItem(row, 1, sex_item)
                self.players_table.setItem(row, 2, rating_item)
                
                status_combo = QComboBox()
                status_combo.setStyleSheet(
                    """
                    QComboBox { padding: 2px; }
                    QComboBox:editable { background: white; }
                    """)
                status_combo.addItems(["Active", "Withdrawn"])

                is_withdrawn = self.tournament.is_withdrawn(player.name)
                status_combo.blockSignals(True)
                status_combo.setCurrentText("Withdrawn" if is_withdrawn else "Active")
                status_combo.blockSignals(False)

                status_combo.currentTextChanged.connect(
                    lambda text, row=row: self.on_status_changed(row, text)
                )

                self.players_table.setCellWidget(row, 3, status_combo)
            
            if self.tournament.tournament_started:
                self.players_status.setText(
                    "Tournament in progress - use 'Withdraw' to remove players from future pairings"
                )
                self.players_status.setStyleSheet("color: orange;")
            else:
                self.players_status.setText("")
                self.players_status.setStyleSheet("color: blue;")
    
    def on_status_changed(self, row, new_status):
        if not self.tournament:
            return

        player_name = self._player_name_at(row)
        if not player_name:
            return

        # Active selected
        if new_status == "Active":
            if self.tournament.is_withdrawn(player_name):
                self.players_table.selectRow(row)
                self.reinstate_player()
            return

        # Withdrawn selected
        if not self.tournament.tournament_started:
            # Before first round → remove
            self.players_table.selectRow(row)
            self.remove_player()
        else:
            # After start → withdraw
            self.players_table.selectRow(row)
            self.withdraw_player()
                
    def start_round(self):
        if not self.tournament:
            return
        
        active_players = [p for p in self.tournament.players.values() 
                         if not self.tournament.is_withdrawn(p.name)]
        
        if len(active_players) < 2:
            QMessageBox.critical(self, "Error", "Need at least 2 active players to start a round")
            return

        try:
            started = self.tournament.start_next_round()
        except ValueError as e:
            # Includes UnpairableRoundError: per FIDE C.04.3 Art. 1.9.3 an
            # unpairable round is the Chief Arbiter's decision. The round
            # was rolled back by start_next_round, so nothing changed.
            QMessageBox.critical(self, "Round cannot be paired", str(e))
            return

        if started:
            self.current_results.clear()
            self.update_round_info()
            self.update_results_table()
            self.update_history_controls()
            self.start_round_btn.setEnabled(False)
            self.submit_results_btn.setEnabled(True)
            
            # Switch to round tab
            self.tabs.setCurrentIndex(2)
        else:
            QMessageBox.information(self, "Info", "Tournament is complete!")
            
    def _player_name_at(self, row: int) -> str | None:
        """Return the tournament's name for a players-table row (None if empty)."""
        item = self.players_table.item(row, 0)
        if item is None:
            return None
        return item.data(Qt.UserRole)

    def on_player_item_changed(self, item: QTableWidgetItem) -> None:
        """Write an edited name/sex/rating cell to the tournament immediately.

        Invalid input is rejected with a warning and the cell is reset to the
        stored value. All views are refreshed afterwards (deferred, because
        the table can't be rebuilt from inside its own itemChanged signal).
        """
        if not self.tournament:
            return
        name = self._player_name_at(item.row())
        if name is None:
            return
        text = item.text().strip()
        try:
            if item.column() == 0:
                self.tournament.rename_player(name, text)
                message = f"Renamed {name} to {text}" if text != name else ""
            elif item.column() == 1:
                self.tournament.update_player(name, sex=text)
                message = f"{name}: sex set to {self.tournament.players[name].sex}"
            elif item.column() == 2:
                self.tournament.update_player(name, rating=text)
                message = f"{name}: rating set to {self.tournament.players[name].rating}"
            else:
                return
        except ValueError as e:
            QMessageBox.warning(self, "Check player", f"{name}: {e}")
            QTimer.singleShot(0, self.update_players_list)
            return
        QTimer.singleShot(0, self.refresh_after_player_edit)
        if message:
            self.players_status.setText(message)
        self.schedule_auto_save()

    def refresh_after_player_edit(self) -> None:
        """Redraw every view that shows player names or ratings."""
        self.update_players_list()
        self.update_standings()
        if self.tournament and self.tournament.rounds:
            self.update_results_table()
            self.update_history_controls()

    def export_pairings_pdf(self):
        """Save the current round's pairing list as a PDF (for the venue wall)."""
        if not self.tournament or not self.tournament.rounds:
            QMessageBox.warning(self, "No pairings", "No round has been paired yet.")
            return
        safe_name = "".join(c for c in self.tournament.name if c.isalnum() or c in (' ', '-', '_')).rstrip()
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Print Pairings",
            f"{safe_name}_round{len(self.tournament.rounds)}_pairings.pdf",
            "PDF files (*.pdf);;All files (*.*)"
        )
        if not filename:
            return
        try:
            create_pairings_pdf(self.tournament, filename)
        except Exception as e:
            QMessageBox.critical(self, "Export Error", f"Failed to create the pairing list:\n\n{e}")
            return
        QMessageBox.information(self, "Pairings saved", f"Pairing list saved to:\n{os.path.basename(filename)}")

    def update_round_info(self):
        if not self.tournament:
            self.round_info.setText("No tournament created")
            return
        
        active_players = len([p for p in self.tournament.players.values() 
                             if not self.tournament.is_withdrawn(p.name)])
        withdrawn_count = len(self.tournament.withdrawn_players)
        
        text = f"Tournament: {self.tournament.name} | "
        text += f"Round: {self.tournament.current_round}/{self.tournament.total_rounds} | "
        text += f"Active Players: {active_players}"
        if withdrawn_count > 0:
            text += f" | Withdrawn: {withdrawn_count}"
        
        self.round_info.setText(text)
        
        # Enable start round button if we can start a new round
        if (self.tournament.current_round < self.tournament.total_rounds and 
            active_players >= 2):
            self.start_round_btn.setEnabled(True)
            
    def update_results_table(self):
        self.results_table.setRowCount(0)
        
        if not self.tournament or not self.tournament.rounds:
            return
        
        current_round = self.tournament.rounds[-1]
        for i, game in enumerate(current_round):
            row = self.results_table.rowCount()
            self.results_table.insertRow(row)
            
            # Check if we have a result in current_results dict, otherwise check the game object
            if i in self.current_results:
                result_text = self.current_results[i]
            elif game.result:
                result_text = game.result
            else:
                result_text = "Not entered"
            
            # Check for bye
            white_name = game.white
            white_score = str(self.tournament.players[game.white].score)
            black_name = game.black
            black_score = str(self.tournament.players[game.black].score) if game.black != "BYE" else ""
            
            if game.black == "BYE":
                black_text = "** BYE **"
                result_text = "1-0 (bye)"
                # Highlight bye row
                white_player_item = QTableWidgetItem(white_name)
                white_score_item = QTableWidgetItem(white_score)
                black_player_item = QTableWidgetItem(black_name)
                black_score_item = QTableWidgetItem(black_score)
                result_item = QTableWidgetItem(result_text)
                
                # Set background color to light yellow for bye
                bye_color = QColor(255, 255, 200)
                white_player_item.setBackground(bye_color)
                white_score_item.setBackground(bye_color)
                black_player_item.setBackground(bye_color)
                black_score_item.setBackground(bye_color)
                result_item.setBackground(bye_color)

                self.results_table.setItem(row, 0, white_player_item)
                self.results_table.setItem(row, 1, white_score_item)
                self.results_table.setItem(row, 2, result_item)
                self.results_table.setItem(row, 3, black_score_item)
                self.results_table.setItem(row, 4, black_player_item)
            else:
                self.results_table.setItem(row, 0, QTableWidgetItem(white_name))
                self.results_table.setItem(row, 1, QTableWidgetItem(white_score))
                self.results_table.setItem(row, 2, QTableWidgetItem(result_text))
                self.results_table.setItem(row, 3, QTableWidgetItem(black_score))
                self.results_table.setItem(row, 4, QTableWidgetItem(black_name))
            
    def edit_result(self, index):
        row = index.row()
        if not self.tournament or not self.tournament.rounds:
            return
        
        current_round = self.tournament.rounds[-1]
        if row >= len(current_round):
            return
        
        game = current_round[row]
        
        # Don't allow editing bye games
        if game.black == "BYE":
            return
        
        result = self.show_result_dialog(game.white, game.black)
        if result:
            self.current_results[row] = result
            self.update_results_table()
    
    def update_history_controls(self):
        """Update the history tab controls"""
        if not self.tournament or len(self.tournament.rounds) == 0:
            self.history_round_selector.setMaximum(1)
            self.delete_from_round.setMaximum(1)
            return
        
        max_round = len(self.tournament.rounds)
        self.history_round_selector.setMaximum(max_round)
        self.delete_from_round.setMaximum(max_round)
        
        # Load the latest round
        if max_round > 0:
            self.history_round_selector.setValue(max_round)
            self.load_history_round(max_round)
    
    def load_history_round(self, round_num):
        """Load a specific round into the history table"""
        self.history_table.setRowCount(0)
        
        if not self.tournament or round_num < 1 or round_num > len(self.tournament.rounds):
            return
        
        round_games = self.tournament.rounds[round_num - 1]
        for i, game in enumerate(round_games):
            row = self.history_table.rowCount()
            self.history_table.insertRow(row)
            
            result_text = game.result if game.result else "Not entered"
            
            white_text = game.white
            black_text = game.black if game.black != "BYE" else "** BYE **"
            
            if game.black == "BYE":
                result_text = "1-0 (bye)"
                bye_color = QColor(255, 255, 200)
                
                white_item = QTableWidgetItem(white_text)
                black_item = QTableWidgetItem(black_text)
                result_item = QTableWidgetItem(result_text)
                
                white_item.setBackground(bye_color)
                black_item.setBackground(bye_color)
                result_item.setBackground(bye_color)
                
                self.history_table.setItem(row, 0, white_item)
                self.history_table.setItem(row, 1, black_item)
                self.history_table.setItem(row, 2, result_item)
            else:
                self.history_table.setItem(row, 0, QTableWidgetItem(white_text))
                self.history_table.setItem(row, 1, QTableWidgetItem(black_text))
                self.history_table.setItem(row, 2, QTableWidgetItem(result_text))
    
    def edit_history_result(self, index):
        """Edit a result from a previous round"""
        row = index.row()
        round_num = self.history_round_selector.value()
        
        if not self.tournament or round_num < 1 or round_num > len(self.tournament.rounds):
            return
        
        round_games = self.tournament.rounds[round_num - 1]
        if row >= len(round_games):
            return
        
        game = round_games[row]
        
        # Don't allow editing bye games
        if game.black == "BYE":
            return
        
        result = self.show_result_dialog(game.white, game.black, is_history=True)
        if result:
            # Edit the result
            self.tournament.edit_round_result(round_num, row, result)
            
            # Ask if user wants to re-pair following rounds
            if round_num < len(self.tournament.rounds):
                reply = QMessageBox.question(
                    self,
                    "Re-pair Following Rounds?",
                    f"You edited a result from Round {round_num}.\n\n"
                    f"Do you want to delete rounds {round_num + 1} onwards and re-pair them?\n\n"
                    "• Yes: Delete subsequent rounds (you can re-pair them with corrected standings)\n"
                    "• No: Keep existing pairings (only update statistics)",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No
                )
                
                if reply == QMessageBox.Yes:
                    self.tournament.delete_rounds_from(round_num + 1)
                    self.update_history_controls()
                    QMessageBox.information(
                        self,
                        "Rounds Deleted",
                        f"Rounds {round_num + 1} onwards have been deleted.\n"
                        "You can now pair the next round with corrected standings."
                    )
            
            # Reload the history view
            self.load_history_round(round_num)
            self.update_standings()
            self.update_round_info()
            self.schedule_auto_save()
            
            QMessageBox.information(self, "Success", 
                                  f"Result updated for Round {round_num}.\n"
                                  "All statistics have been recalculated.")
    
    def delete_rounds(self):
        """Delete rounds from a specific round onwards"""
        if not self.tournament or len(self.tournament.rounds) == 0:
            QMessageBox.warning(self, "Warning", "No rounds to delete")
            return
        
        from_round = self.delete_from_round.value()
        
        if from_round < 1 or from_round > len(self.tournament.rounds):
            QMessageBox.warning(self, "Warning", "Invalid round number")
            return
        
        reply = QMessageBox.question(
            self,
            "Confirm Deletion",
            f"Delete all rounds from Round {from_round} onwards?\n\n"
            f"This will delete {len(self.tournament.rounds) - from_round + 1} round(s).\n"
            "This action cannot be undone (unless you reload from a save).",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            if self.tournament.delete_rounds_from(from_round):
                self.update_history_controls()
                self.update_standings()
                self.update_round_info()
                self.schedule_auto_save()
                
                QMessageBox.information(
                    self,
                    "Rounds Deleted",
                    f"Rounds {from_round} onwards have been deleted.\n"
                    "All statistics have been recalculated."
                )
            else:
                QMessageBox.critical(self, "Error", "Failed to delete rounds")
            
    def show_result_dialog(self, white, black, is_history=False):
        dialog = QDialog(self)
        dialog.setWindowTitle("Edit Result" if is_history else "Enter Result")
        dialog.setModal(True)
        layout = QVBoxLayout(dialog)
        
        # Title
        title = QLabel(f"{white} vs {black}")
        title_font = QFont("Arial", 12, QFont.Bold)
        title.setFont(title_font)
        layout.addWidget(title)
        layout.addSpacing(20)
        
        # Radio buttons
        button_group = QButtonGroup(dialog)
        
        radio1 = QRadioButton(f"{white} wins (1-0)")
        radio1.setProperty("result", "1-0")
        button_group.addButton(radio1)
        layout.addWidget(radio1)
        
        radio2 = QRadioButton(f"{black} wins (0-1)")
        radio2.setProperty("result", "0-1")
        button_group.addButton(radio2)
        layout.addWidget(radio2)
        
        radio3 = QRadioButton("Draw (1/2-1/2)")
        radio3.setProperty("result", "1/2-1/2")
        button_group.addButton(radio3)
        layout.addWidget(radio3)
        
        layout.addSpacing(20)
        
        # OK button
        ok_btn = QPushButton("OK")
        ok_btn.clicked.connect(dialog.accept)
        layout.addWidget(ok_btn)
        
        result = None
        if dialog.exec():
            checked_button = button_group.checkedButton()
            if checked_button:
                result = checked_button.property("result")
        
        return result
        
    def submit_results(self):
        if not self.tournament or not self.tournament.rounds:
            return
            
        current_round = self.tournament.rounds[-1]
        
        # Check if all non-bye games have results
        games_needing_results = [i for i, game in enumerate(current_round) if game.black != "BYE"]
        
        if not all(i in self.current_results for i in games_needing_results):
            QMessageBox.warning(self, "Warning", "Please enter all results before submitting")
            return
        
        self.tournament.enter_results(self.current_results)
        self.tournament.update_player_stats()
        self.update_standings()
        self.submit_results_btn.setEnabled(False)
        self.start_round_btn.setEnabled(True)
        
        QMessageBox.information(self, "Success", f"Round {self.tournament.current_round} results submitted!")
        
        # Auto-save
        self.schedule_auto_save()
        
        # Switch to standings tab
        self.tabs.setCurrentIndex(3)
        
    def update_standings(self):
        self.standings_table.setRowCount(0)
        
        if not self.tournament:
            return
        
        standings = self.tournament.get_standings()
        
        default_sex = "M"
        best_non_default = None
        for player in standings:
            if player.sex != default_sex:
                best_non_default = player.name
                break
        
        for i, player in enumerate(standings, 1):
            row = self.standings_table.rowCount()
            self.standings_table.insertRow(row)
            
            status = "Active"
            if self.tournament.is_withdrawn(player.name):
                status = "Withdrawn"
            
            self.standings_table.setItem(row, 0, QTableWidgetItem(str(i)))
            self.standings_table.setItem(row, 1, QTableWidgetItem(str(player.name)))
            self.standings_table.setItem(row, 2, QTableWidgetItem(str(player.rating)))
            self.standings_table.setItem(row, 3, QTableWidgetItem(f"{player.score:g}"))
            self.standings_table.setItem(row, 4, QTableWidgetItem(f"{player.buchholz:g}"))
            self.standings_table.setItem(row, 5, QTableWidgetItem(f"{player.sum_points:g}"))
            
            status_item = QTableWidgetItem(status)
            if status == "Withdrawn":
                status_item.setForeground(QColor(220, 53, 69))
            else:
                status_item.setForeground(QColor(40, 167, 69))
            self.standings_table.setItem(row, 6, status_item)

            bg = QApplication.palette().base().color()
            if self.tournament.is_withdrawn(player.name):
                bg = QColor(245, 200, 200)  # soft red
            elif i == 1:
                bg = QColor(255, 230, 150)  # 1st place: soft yellow
            elif i == 2:
                bg = QColor(220, 245, 200)  # 2nd place: soft green
            elif i == 3:
                bg = QColor(200, 220, 255)  # 3rd place: soft blue
            elif player.name == best_non_default:
                bg = QColor(200, 200, 255)  # highlight for non-default sex

            for col in range(self.standings_table.columnCount()):
                item = self.standings_table.item(row, col)
                if item:
                    item.setBackground(bg)
            
    def schedule_auto_save(self):
        """Schedule an auto-save after 2 seconds of inactivity"""
        self.auto_save_timer.stop()
        self.auto_save_timer.start(2000)
        
    @staticmethod
    def _autosave_path(tournament_name: str):
        """Return the autosave file path for a tournament name."""
        safe_name = "".join(c for c in tournament_name if c.isalnum() or c in (' ', '-', '_')).rstrip()
        return autosave_directory() / f"{safe_name}_autosave.json"

    def auto_save(self):
        """Auto-save tournament data"""
        if self.tournament:
            try:
                filename = self._autosave_path(self.tournament.name)
                self.tournament.save_to_file(str(filename))
                self.statusBar().showMessage(f"Autosaved to {filename}", 5000)
            except Exception as e:
                # Don't interrupt the arbiter with a dialog, but never fail silently.
                self.statusBar().showMessage(f"AUTOSAVE FAILED: {e} - use File > Save", 0)
                
    def save_tournament(self):
        """Manually save tournament with file dialog"""
        if not self.tournament:
            QMessageBox.warning(self, "Warning", "No tournament to save")
            return
        
        safe_name = "".join(c for c in self.tournament.name if c.isalnum() or c in (' ', '-', '_')).rstrip()
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Save Tournament",
            f"{safe_name}.json",
            "JSON files (*.json);;All files (*.*)"
        )
        
        if filename:
            try:
                self.tournament.save_to_file(filename)
                display_name = os.path.basename(filename)
                QMessageBox.information(self, "Success", f"Tournament saved successfully!\n\nSaved to: {display_name}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to save tournament:\n\n{str(e)}")
                
    def load_tournament(self):
        """Load tournament from file dialog"""
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Load Tournament",
            str(autosave_directory()),
            "JSON files (*.json);;All files (*.*)"
        )
        
        if filename:
            try:
                self.tournament = SwissTournament.load_from_file(filename, gui= self)
                self.setup_status.setText(f"Loaded tournament: {self.tournament.name}")
                
                # Clear and reload current_results from the last round
                self.current_results.clear()
                if self.tournament.rounds:
                    current_round = self.tournament.rounds[-1]
                    for i, game in enumerate(current_round):
                        if game.result and game.black != "BYE":
                            self.current_results[i] = game.result
                
                # Update all views
                self.update_players_list()
                self.update_round_info()
                self.update_standings()
                self.update_results_table()
                self.update_history_controls()
                
                # Set button states based on whether current round has all results
                if self.tournament.rounds and self.tournament.current_round > 0:
                    current_round = self.tournament.rounds[-1]
                    games_needing_results = [i for i, game in enumerate(current_round) if game.black != "BYE"]
                    
                    # If all games have results, enable start next round
                    if all(game.result is not None for game in current_round if game.black != "BYE"):
                        self.submit_results_btn.setEnabled(False)
                        if self.tournament.current_round < self.tournament.total_rounds:
                            self.start_round_btn.setEnabled(True)
                    else:
                        # Some results missing, enable submit button
                        self.submit_results_btn.setEnabled(True)
                        self.start_round_btn.setEnabled(False)
                
                # If tournament has started, show current round or standings
                if self.tournament.tournament_started:
                    if self.tournament.current_round < self.tournament.total_rounds:
                        self.tabs.setCurrentIndex(2)  # Round tab
                    else:
                        self.tabs.setCurrentIndex(3)  # Standings tab
                else:
                    self.tabs.setCurrentIndex(1)  # Players tab
                    
                QMessageBox.information(self, "Success", f"Tournament '{self.tournament.name}' loaded successfully!")
                
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to load tournament: {str(e)}")
                
    def export_pdf(self):
        """Export tournament results to PDF"""
        if not self.tournament:
            QMessageBox.warning(self, "Warning", "No tournament to export")
            return
        
        safe_name = "".join(c for c in self.tournament.name if c.isalnum() or c in (' ', '-', '_')).rstrip()
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Export to PDF",
            f"{safe_name}_results.pdf",
            "PDF files (*.pdf);;All files (*.*)"
        )
        
        if filename:
            try:
                self.create_pdf_report(filename)
                display_name = os.path.basename(filename)
                QMessageBox.information(self, "PDF Export Successful", 
                                       f"Tournament report exported successfully!\n\nSaved to: {display_name}\n\nThe PDF contains:\n• Tournament information\n• Final standings\n• Round-by-round results")
            except Exception as e:
                QMessageBox.critical(self, "Export Error", f"Failed to export PDF:\n\n{str(e)}\n\nTip: Make sure the file isn't open in another program.")
                
    def create_pdf_report(self, filename):
        """Create a comprehensive PDF report of the tournament"""
        doc = SimpleDocTemplate(filename, pagesize=A4)
        styles = getSampleStyleSheet()
        story = []
        
        # Title
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=18,
            spaceAfter=30,
            alignment=1
        )
        story.append(Paragraph(f"<b>{self.tournament.name}</b>", title_style))
        
        # Tournament info
        info_data = [
            ["Tournament Name:", self.tournament.name],
            ["Date:", datetime.fromisoformat(self.tournament.created_date).strftime("%Y-%m-%d %H:%M")],
            ["Total Rounds:", str(self.tournament.total_rounds)],
            ["Completed Rounds:", str(self.tournament.current_round)],
            ["Total Players:", str(len(self.tournament.players))],
            ["Withdrawn Players:", str(len(self.tournament.withdrawn_players))]
        ]
        
        info_table = Table(info_data)
        info_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        
        story.append(info_table)
        story.append(Spacer(1, 20))
        
        # Final Standings
        story.append(Paragraph("<b>Final Standings</b>", styles['Heading2']))
        
        standings_data = [["Rank", "Player", "Sex", "Rating", "Score", "Buchholz", "Sum Pts", "Status"]]
        standings = self.tournament.get_standings()
        
        for i, player in enumerate(standings, 1):
            status = "Active"
            withdrawn_text = ""
            if self.tournament.is_withdrawn(player.name):
                status = "Withdrawn"
                withdrawn_text = " (W)"
            
            standings_data.append([
                str(i), 
                player.name + withdrawn_text,
                player.sex,
                str(player.rating),
                str(player.score), 
                f"{player.buchholz:.1f}",
                f"{player.sum_points:.1f}",
                status
            ])
        
        standings_table = Table(standings_data)
        standings_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('FONTSIZE', (0, 1), (-1, -1), 9),
        ]))
        
        story.append(standings_table)
        story.append(Spacer(1, 20))
        
        # Round by Round Results
        story.append(Paragraph("<b>Round-by-Round Results</b>", styles['Heading2']))
        
        for round_num, round_games in enumerate(self.tournament.rounds, 1):
            story.append(Paragraph(f"<b>Round {round_num}</b>", styles['Heading3']))
            
            round_data = [["#", "White", "Black", "Result"]]
            for i, game in enumerate(round_games, 1):
                result = game.result if game.result else "Not finished"
                
                if game.black == "BYE":
                    # Bye game
                    white_player = self.tournament.players.get(game.white)
                    round_data.append([
                        str(i), 
                        game.white,
                        "** BYE **",
                        result
                    ])
                else:
                    # Regular game
                    white_player = self.tournament.players.get(game.white)
                    black_player = self.tournament.players.get(game.black)
                    round_data.append([
                        str(i), 
                        game.white,
                        game.black,
                        result
                    ])
            
            round_table = Table(round_data)
            round_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 8),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('TOPPADDING', (0, 0), (-1, -1), 3),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
            ]))
            
            story.append(round_table)
            story.append(Spacer(1, 15))
        
        # Footer
        footer_text = f"Report generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        if os.path.exists('tournaments'):
            footer_text += " | Tournament data auto-saved"
        
        story.append(Spacer(1, 20))
        story.append(Paragraph(footer_text, styles['Normal']))
        
        # Build PDF
        doc.build(story)
        
    def closeEvent(self, event):
        """Handle window closing"""
        if self.tournament:
            self.auto_save()
        event.accept()
