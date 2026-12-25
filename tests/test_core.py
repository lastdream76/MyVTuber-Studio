import tempfile
import unittest
from pathlib import Path

import numpy as np

from core.animation import Animator, load_png, over
from core.settings import DEFAULTS, load_settings, save_settings

ROOT = Path(__file__).resolve().parents[1]


class CoreTests(unittest.TestCase):
    def test_settings_roundtrip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            s = load_settings(path)
            self.assertTrue(s["camera_alpha"])
            s["gain"] = 2.0
            save_settings(path, s)
            self.assertEqual(load_settings(path)["gain"], 2.0)

    def test_old_settings_enable_argb_once_but_keep_later_user_choice(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            path.write_text('{"camera_alpha": false}', encoding="utf-8")
            migrated = load_settings(path)
            self.assertTrue(migrated["camera_alpha"])
            self.assertTrue(migrated["camera_alpha_migrated"])
            save_settings(path, migrated)
            migrated["camera_alpha"] = False
            save_settings(path, migrated)
            self.assertFalse(load_settings(path)["camera_alpha"])

    def test_alpha_composite(self):
        bottom = np.array([[[0, 0, 1, 1]]], dtype=np.float32)
        top = np.array([[[0.5, 0, 0, 0.5]]], dtype=np.float32)
        np.testing.assert_allclose(over(bottom, top), [[[0.5, 0, 0.5, 1]]])

    def test_assets_and_animation(self):
        keys = ("idle", "talking")
        layers = {k: load_png(ROOT / DEFAULTS[k]) for k in keys}
        self.assertEqual(layers["idle"].shape, layers["talking"].shape)
        anim = Animator()
        anim.set_layers(layers)
        s = dict(DEFAULTS, width=320, height=240)
        frame = anim.render(s, 0.2)
        self.assertTrue(anim.mouth)
        self.assertEqual(frame.shape, (240, 320, 4))
        self.assertEqual(frame.dtype, np.uint8)
        self.assertTrue(np.any(frame[:, :, 3] == 0))
        self.assertTrue(np.any(frame[:, :, 3] == 255))
        s.update(mic_enabled=False)
        anim.render(s, 0)
        self.assertFalse(anim.mouth)

    def test_missing_image(self):
        with self.assertRaises(ValueError):
            load_png(ROOT / "assets" / "missing.png")


if __name__ == "__main__":
    unittest.main()

