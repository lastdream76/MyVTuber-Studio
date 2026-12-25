import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse


SITE = Path(__file__).resolve().parents[1] / "site"
DOWNLOAD = "https://github.com/lastdream76/MyVTuber-Studio/releases/latest/download/MyVTuber_Setup.exe"


class PageLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.references = []
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if "id" in attributes:
            self.ids.add(attributes["id"])
        for key in ("href", "src"):
            if key in attributes:
                self.references.append((tag, key, attributes[key]))


class SiteTests(unittest.TestCase):
    def test_pages_are_validly_linked_and_assets_exist(self):
        pages = ("index.html", "models.html")
        available = set(pages)
        for page_name in pages:
            page = SITE / page_name
            self.assertTrue(page.is_file(), page_name)
            parser = PageLinks()
            parser.feed(page.read_text(encoding="utf-8"))
            parser.close()
            for tag, attribute, value in parser.references:
                if not value or value.startswith(("#", "https://", "mailto:")):
                    continue
                target = value.split("#", 1)[0]
                if not target:
                    continue
                relative = urlparse(target).path
                resolved = (SITE / page_name).parent / relative
                if resolved.is_dir():
                    resolved = resolved / "index.html"
                self.assertTrue(resolved.is_file(), f"{page_name}: missing {attribute} {value}")
                if relative.endswith(".html"):
                    self.assertIn(relative, available)

    def test_download_buttons_link_to_latest_setup(self):
        for page_name in ("index.html", "models.html"):
            content = (SITE / page_name).read_text(encoding="utf-8")
            self.assertIn(DOWNLOAD, content)
        self.assertNotIn("MyVTuber.exe", (SITE / "index.html").read_text(encoding="utf-8"))

    def test_site_and_application_use_the_same_chibi_icon(self):
        root = SITE.parent
        app_icon = root / "assets" / "app.ico"
        site_ico = SITE / "assets" / "favicon.ico"
        site_png = SITE / "assets" / "favicon.png"
        self.assertEqual(app_icon.read_bytes(), site_ico.read_bytes())
        self.assertEqual(site_ico.read_bytes()[:4], b"\x00\x00\x01\x00")
        self.assertGreaterEqual(int.from_bytes(site_ico.read_bytes()[4:6], "little"), 6)
        self.assertEqual(site_png.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
        for page_name in ("index.html", "models.html"):
            content = (SITE / page_name).read_text(encoding="utf-8")
            self.assertIn("assets/favicon.ico", content)
            self.assertIn("assets/favicon.png", content)

    def test_custom_model_tutorial_matches_app_requirements(self):
        content = (SITE / "models.html").read_text(encoding="utf-8")
        for requirement in ("800 × 800", "8-бит", "одинаковые", "Load VTuber pair", "Voice threshold"):
            self.assertIn(requirement, content)


if __name__ == "__main__":
    unittest.main()
