import json
from datetime import date
from pathlib import Path
import tempfile
import unittest

from gamelist import add_game


class AddGameTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.catalog_path = Path(self.temporary_directory.name) / "games.json"
        self.catalog_path.write_text(
            json.dumps([{"title": "Existing Game", "platform": "PC"}]),
            encoding="utf-8",
        )

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_adds_title_and_current_play_year_without_changing_existing_entries(self):
        add_game("  New Game  ", self.catalog_path)

        games = json.loads(self.catalog_path.read_text(encoding="utf-8"))
        self.assertEqual(games[0], {"title": "Existing Game", "platform": "PC"})
        self.assertEqual(
            games[1],
            {"title": "New Game", "play_year": date.today().year},
        )

    def test_rejects_case_insensitive_duplicate_without_changing_catalogue(self):
        original = self.catalog_path.read_bytes()

        with self.assertRaisesRegex(ValueError, "already in the catalogue"):
            add_game(" existing game ", self.catalog_path)

        self.assertEqual(self.catalog_path.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
