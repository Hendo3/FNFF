import sys
from pathlib import Path
from PyQt6.QtWidgets import QApplication
from fnff.ui.main_window import CyberpunkCombatGUI



if __name__ == "__main__":
    app = QApplication(sys.argv)
    theme_path = Path(__file__).resolve().parent / "fnff" / "styles" / "theme.qss"
    if theme_path.exists():
        app.setStyleSheet(theme_path.read_text(encoding="utf-8"))
    
    window = CyberpunkCombatGUI()
    window.show()
    sys.exit(app.exec())


