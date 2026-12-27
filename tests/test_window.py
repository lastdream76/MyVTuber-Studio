import os
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication
from core.settings import DEFAULTS
from ui.main_window import MainWindow

ROOT = Path(__file__).resolve().parents[1]


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_window_and_settings(self):
        settings = dict(DEFAULTS, mic_enabled=False, check_updates=False, port=0, width=640, height=480)
        with patch("core.audio_detector.AudioDetector.devices", return_value=[(3, "Test mic")]), \
             patch.object(MainWindow, "persist"):
            window = MainWindow(ROOT, settings)
            try:
                window.show()
                self.app.processEvents()
                window.timer.stop()
                window.tick()
                deadline = time.monotonic() + 5
                while window.store.latest() is None and time.monotonic() < deadline:
                    time.sleep(0.01)
                window.tick()
                self.app.processEvents()
                self.assertFalse(window.view.image.isNull())
                self.assertFalse(window.view.grab().isNull())
                self.assertEqual(window.model.currentText(), "Chibi")
                self.assertEqual(settings["idle"], "assets/models/model3/idle.png")
                self.assertEqual(settings["talking"], "assets/models/model3/talking.png")
                self.assertTrue(window.add_model_pair(
                    "First custom", "assets/models/model2/idle.png",
                    "assets/models/model3/talking.png"))
                self.assertTrue(window.add_model_pair(
                    "Second custom", "assets/models/model3/idle.png",
                    "assets/models/model2/talking.png"))
                self.assertEqual(window.model.count(), 5)
                self.assertEqual(window.model.currentText(), "Second custom")
                window.model.setCurrentText("First custom")
                self.assertEqual(settings["idle"], "assets/models/model2/idle.png")
                self.assertEqual(settings["talking"], "assets/models/model3/talking.png")
                self.assertEqual([m["name"] for m in settings["custom_models"]],
                                 ["First custom", "Second custom"])
                self.assertEqual(DEFAULTS["custom_models"], [])
                window.model.setCurrentText("Drawn")
                self.assertEqual(settings["idle"], "assets/models/model2/idle.png")
                window.model.setCurrentText("Chibi")
                self.assertEqual(settings["idle"], "assets/models/model3/idle.png")
                settings["mic_enabled"] = False
                window.tick()
                self.assertTrue(window.model.isEnabled())
                window.move_character(0.1, -0.1)
                self.assertAlmostEqual(settings["x"], 0.6)
                window.mic_combo.setCurrentIndex(1)
                self.assertEqual(settings["microphone"], "Test mic")
                window.resolution.setCurrentIndex(2)
                self.assertEqual((settings["width"], settings["height"]), (1920, 1080))
            finally:
                window.close()


if __name__ == "__main__":
    unittest.main()

