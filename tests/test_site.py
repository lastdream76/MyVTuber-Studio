import unittest
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.parse import urlparse


SITE = Path(__file__).resolve().parents[1] / "site"
DOWNLOAD = "https://github.com/lastdream76/MyVTuber-Studio/releases/latest/download/MyVTuber_Setup.exe"


class PageLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.references = []
        self.ids = set()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        self.tags.append((tag, attributes))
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

    def test_bug_report_links_are_available_on_both_pages(self):
        discord = "https://discord.gg/qS9nBYCm4w"
        issues = "https://github.com/lastdream76/MyVTuber-Studio/issues/new?template=bug_report.md"
        for page_name in ("index.html", "models.html"):
            content = (SITE / page_name).read_text(encoding="utf-8")
            self.assertIn(discord, content)
            self.assertIn(issues, content)
            self.assertIn('data-i18n="footer.support"', content)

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
            self.assertEqual(content.count('class="brand-avatar"'), 2)
            self.assertNotIn("brand-mark", content)

    def test_custom_model_tutorial_matches_app_requirements(self):
        content = (SITE / "models.html").read_text(encoding="utf-8")
        script = (SITE / "language.js").read_text(encoding="utf-8")
        for requirement in (
            "Make your own", "Prepare two images", "Line up both canvases",
            "Add your model", "Set up your voice and camera", "800 × 800",
            "8-bit", "Add as many models as you like", "Voice threshold",
        ):
            self.assertIn(requirement, content)
        for requirement in ("select your mic and adjust", "выбери микрофон и настрой"):
            self.assertIn(requirement, script)
        for requirement in (
            "Подготовь два изображения", "Совмести холсты", "800 × 800",
            "8-бит", "одинаковые", "Добавь свою модель",
            "Настрой голос и камеру", "Video Format to ARGB",
        ):
            self.assertIn(requirement, script)
        self.assertIn("Video Format to ARGB", content)
        self.assertIn("Форматы Any и RGB24", script)
        for requirement in ("Make your own", "Prepare two images", "Add your model"):
            self.assertIn(requirement, content)

    def test_bilingual_pages_have_complete_translations_and_toggle(self):
        script = (SITE / "language.js").read_text(encoding="utf-8")
        english, russian = script.split("  ru: {", 1)
        key_pattern = re.compile(r'^\s*"([^"]+)":', re.MULTILINE)
        english_keys = set(key_pattern.findall(english))
        russian_keys = set(key_pattern.findall(russian))
        self.assertEqual(english_keys, russian_keys)

        for page_name in ("index.html", "models.html"):
            content = (SITE / page_name).read_text(encoding="utf-8")
            parser = PageLinks()
            parser.feed(content)
            attributes = [dict(attrs) for _, attrs in parser.tags]
            page_keys = {
                value
                for attrs in attributes
                for name, value in attrs.items()
                if name in (
                    "data-i18n", "data-i18n-alt", "data-i18n-aria-label",
                    "data-i18n-content")
            }
            self.assertTrue(page_keys <= english_keys, page_keys - english_keys)
            self.assertIn('<html lang="en">', content)
            self.assertIn('id="language-toggle"', content)
            self.assertIn("language.js", content)

    def test_homepage_uses_plain_description_in_both_languages(self):
        home = (SITE / "index.html").read_text(encoding="utf-8")
        script = (SITE / "language.js").read_text(encoding="utf-8")
        self.assertIn("PNG characters", script)
        self.assertIn("PNG-персонажи", script)
        for old_phrase in (
            "Your character.", "Your stream.", "One canvas. Two expressions.",
            "Your story.", "See you on stream?", "Твой персонаж.", "Твой эфир.",
            "Увидимся в эфире?",
            "Один холст. Два состояния.", "Твоя история.",
        ):
            self.assertNotIn(old_phrase, home)
            self.assertNotIn(old_phrase, script)
        self.assertIn("Install MyVTuber Studio", home)
        self.assertIn("PNG character", script)
        self.assertIn("Установи MyVTuber Studio", script)
        self.assertIn("PNG-персонажа", script)
        self.assertNotIn("models.caption", home)


if __name__ == "__main__":
    unittest.main()
