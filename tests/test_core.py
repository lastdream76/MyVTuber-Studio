import tempfile
import unittest
from pathlib import Path

import numpy as np

from core.animation import Animator, load_png, over
from core.settings import DEFAULTS, MODELS, load_settings, save_settings

ROOT = Path(__file__).resolve().parents[1]


class CoreTests(unittest.TestCase):
    def test_settings_roundtrip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            s = load_settings(path)
            self.assertTrue(s["camera_alpha"])
            s["custom_models"] = [
                {"name": "Desk model", "idle": "idle.png", "talking": "talking.png"},
                {"name": "Second model", "idle": "idle2.png", "talking": "talking2.png"},
            ]
            s["gain"] = 2.0
            save_settings(path, s)
            loaded = load_settings(path)
            self.assertEqual(loaded["gain"], 2.0)
            self.assertEqual(loaded["custom_models"], s["custom_models"])

    def test_custom_model_settings_reject_invalid_and_duplicate_names(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            path.write_text(
                '{"custom_models":['
                '{"name":"Chibi","idle":"a.png","talking":"b.png"},'
                '{"name":"Desk","idle":"a.png","talking":"b.png"},'
                '{"name":" desk ","idle":"c.png","talking":"d.png"},'
                '{"name":"Broken","idle":"a.png"}]}',
                encoding="utf-8")
            self.assertEqual(load_settings(path)["custom_models"], [
                {"name": "Desk", "idle": "a.png", "talking": "b.png"}])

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
        for idle, talking in [*MODELS.values(), *[
                (model["idle"], model["talking"]) for model in DEFAULTS["custom_models"]]]:
            layers = {"idle": load_png(ROOT / idle), "talking": load_png(ROOT / talking)}
            self.assertEqual(layers["idle"].shape, layers["talking"].shape)
            self.assertTrue(np.any(layers["idle"][:, :, 3] == 0), idle)
            self.assertTrue(np.any(layers["talking"][:, :, 3] == 0), talking)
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

