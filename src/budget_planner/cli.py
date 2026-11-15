import argparse

from budget_planner.web.server import DEFAULT_PORT


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="budget", description="Your budget, in the browser."
    )
    parser.add_argument(
        "--port", type=int, default=DEFAULT_PORT,
        help=f"port for the web app (default {DEFAULT_PORT})",
    )
    parser.add_argument(
        "--no-browser", action="store_true",
        help="do not open the browser automatically",
    )
    return parser.parse_args(argv)


def main(
    csv_path, cards_path, paychecks_path, argv=None,
    run_web=None,
) -> None:
    """Start the web app."""
    args = parse_args(argv)
    if run_web is None:
        from budget_planner.web.server import run as run_web
    run_web(
        csv_path, cards_path, paychecks_path,
        port=args.port, open_browser=not args.no_browser,
    )
