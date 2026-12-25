import re
import tempfile
import unittest
from pathlib import Path
import re
from unittest.mock import patch

from main import settings_path_for


class MainPathTests(unittest.TestCase):
    def test_source_settings_stay_in_project_root(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertEqual(settings_path_for(root, False), root / "settings.json")

    def test_bundled_settings_use_local_app_data(self):
        with tempfile.TemporaryDirectory() as folder:
            expected = Path(folder) / "MyVTuber" / "settings.json"
            self.assertEqual(
                settings_path_for(Path(folder) / "bundle", True, {"LOCALAPPDATA": folder}),
                expected)

    def test_bundled_settings_fall_back_to_home_without_local_app_data(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch("pathlib.Path.home", return_value=Path(folder)):
                self.assertEqual(
                    settings_path_for(Path(folder) / "bundle", True, {}),
                    Path(folder) / "MyVTuber" / "settings.json")

    def test_installer_license_matches_project_license(self):
        root = Path(__file__).resolve().parents[1]
        license_text = (root / "LICENSE").read_text(encoding="utf-8")
        page = (root / "launcher" / "license.html").read_text(encoding="utf-8")
        match = re.search(r"<pre>(.*?)</pre>", page, re.DOTALL)
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), license_text)


if __name__ == "__main__":
    unittest.main()
