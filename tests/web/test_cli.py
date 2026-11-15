import contextlib
import io
import unittest
from pathlib import Path
from unittest import mock

from budget_planner.cli import main, parse_args
from budget_planner.web import server
from budget_planner.web.server import DEFAULT_PORT

PATHS = (Path("e.csv"), Path("c.csv"), Path("p.csv"))


class TestParseArgs(unittest.TestCase):
    def test_the_defaults_start_the_web_app_and_open_the_browser(self):
        args = parse_args([])

        self.assertFalse(args.no_browser)
        self.assertEqual(args.port, DEFAULT_PORT)

    def test_the_old_terminal_flag_is_gone(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            parse_args(["--terminal"])

    def test_port_flag(self):
        self.assertEqual(parse_args(["--port", "9100"]).port, 9100)

    def test_no_browser_flag(self):
        self.assertTrue(parse_args(["--no-browser"]).no_browser)

    def test_a_port_that_is_not_a_number_is_refused(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            parse_args(["--port", "abc"])


class TestMain(unittest.TestCase):
    def test_by_default_the_web_app_is_started_with_the_data_paths(self):
        web = mock.Mock()

        main(*PATHS, argv=[], run_web=web)

        web.assert_called_once_with(*PATHS, port=DEFAULT_PORT, open_browser=True)

    def test_the_port_and_no_browser_flags_are_passed_on(self):
        web = mock.Mock()

        main(*PATHS, argv=["--port", "9100", "--no-browser"], run_web=web)

        web.assert_called_once_with(*PATHS, port=9100, open_browser=False)


class TestRun(unittest.TestCase):
    def run_server(self, **kwargs):
        app = mock.Mock()
        with mock.patch.object(server, "create_app", return_value=app) as create, \
                mock.patch.object(server.threading, "Timer") as timer, \
                mock.patch("builtins.print"):
            server.run(*PATHS, **kwargs)
        return app, create, timer

    def test_it_listens_on_this_computer_only(self):
        app, _, _ = self.run_server(port=9100)

        app.run.assert_called_once_with(host="127.0.0.1", port=9100, debug=False)

    def test_debug_mode_is_never_on(self):
        app, _, _ = self.run_server()

        self.assertFalse(app.run.call_args.kwargs["debug"])

    def test_the_app_is_built_from_the_three_data_files(self):
        _, create, _ = self.run_server()

        create.assert_called_once_with(*PATHS)

    def test_the_browser_is_opened_at_the_local_address(self):
        _, _, timer = self.run_server(port=9100)

        self.assertEqual(timer.call_args.kwargs["args"], ("http://127.0.0.1:9100/",))
        timer.return_value.start.assert_called_once()

    def test_no_browser_means_nothing_is_opened(self):
        _, _, timer = self.run_server(open_browser=False)

        timer.assert_not_called()


if __name__ == "__main__":
    unittest.main()
