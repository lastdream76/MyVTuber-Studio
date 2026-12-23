import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from core.update_checker import UpdateChecker, latest_release, parse_version


class UpdateTests(unittest.TestCase):
    def test_version_tags(self):
        self.assertEqual(parse_version("v1.10.2"), (1, 10, 2))
        self.assertGreater(parse_version("v1.10.0"), parse_version("v1.9.9"))
        with self.assertRaises(ValueError):
            parse_version("v2.0.0-beta")

    @patch("core.update_checker.urlopen")
    def test_latest_release(self, open_url):
        open_url.return_value = io.BytesIO(json.dumps({"tag_name": "v1.2.0"}).encode())
        self.assertEqual(latest_release(), ("v1.2.0", (1, 2, 0)))
        open_url.side_effect = HTTPError("https://api.github.com", 404, "Not found", {}, None)
        self.assertIsNone(latest_release())

    @patch("core.update_checker.latest_release", return_value=("v999.0.0", (999, 0, 0)))
    def test_available(self, _latest):
        checker = UpdateChecker()
        checker._check()
        self.assertEqual(checker.poll(), ("available", "v999.0.0"))

    @patch("core.update_checker.latest_release", side_effect=ValueError("offline"))
    def test_error(self, _latest):
        checker = UpdateChecker()
        checker._check()
        self.assertEqual(checker.poll(), ("error", "offline"))


if __name__ == "__main__":
    unittest.main()
