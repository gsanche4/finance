import threading
import webbrowser

from budget_planner.web.app import create_app

DEFAULT_PORT = 8765


def run(
    csv_path,
    cards_path,
    paychecks_path,
    port: int = DEFAULT_PORT,
    open_browser: bool = True,
) -> None:
    """Start the app on this computer only and open it in the browser."""
    app = create_app(csv_path, cards_path, paychecks_path)
    url = f"http://127.0.0.1:{port}/"
    if open_browser:
        threading.Timer(1.0, webbrowser.open, args=(url,)).start()
    print(f"Budget is running at {url}   (press Ctrl+C to stop)")
    app.run(host="127.0.0.1", port=port, debug=False)
