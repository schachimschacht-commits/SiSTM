import sys
from PySide6.QtWidgets import QApplication
from frontend.TournamentGUI import TournamentGUI


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Schach im Schacht - Tournament Manager")
    
    window = TournamentGUI()
    window.show()
    
    sys.exit(app.exec())

if __name__ == "__main__":
    main()