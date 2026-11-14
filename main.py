from pathlib import Path
from budget_planner.ui.terminal_app import TerminalApp

DATA_DIR = Path(__file__).parent / "data"
CSV_PATH = DATA_DIR / "expenses.csv"
CARDS_PATH = DATA_DIR / "cards.csv"
PAYCHECKS_PATH = DATA_DIR / "paychecks.csv"

if __name__ == "__main__":
    app = TerminalApp(CSV_PATH, CARDS_PATH, PAYCHECKS_PATH)
    app.run()
