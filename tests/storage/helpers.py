import tempfile
import unittest
from pathlib import Path


class CsvTestCase(unittest.TestCase):
    """A test with a throwaway directory and a CSV path inside it."""

    file_name = "expenses.csv"

    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.directory = Path(temp_dir.name)
        self.path = self.directory / self.file_name

    def write(self, text: str, encoding: str = "utf-8"):
        self.path.write_text(text, encoding=encoding)

    def read(self) -> str:
        return self.path.read_text(encoding="utf-8")
