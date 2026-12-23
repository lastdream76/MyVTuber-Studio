import tempfile
import unittest
from pathlib import Path

import numpy as np

from core.animation import Animator, load_png, over
from core.input_state import parse_keys
from core.settings import DEFAULTS, load_settings, save_settings

ROOT = Path(__file__).resolve().parents[1]


class CoreTests(unittest.TestCase):
    def test_settings_roundtrip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            s = load_settings(path)
            s["gain"] = 2.0
            save_settings(path, s)
            self.assertEqual(load_settings(path)["gain"], 2.0)

    def test_keys(self):
        self.assertEqual(parse_keys("A SPACE F1"), (65, 32, 112))
        with self.assertRaises(ValueError):
            parse_keys("NOT_A_KEY")

    def test_alpha_composite(self):
        bottom = np.array([[[0, 0, 1, 1]]], dtype=np.float32)
        top = np.array([[[0.5, 0, 0, 0.5]]], dtype=np.float32)
        np.testing.assert_allclose(over(bottom, top), [[[0.5, 0, 0.5, 1]]])

    def test_assets_and_modes(self):
        keys = ("idle", "talking", "bongo_base", "bongo_talking", "left_paw", "right_paw")
        layers = {k: load_png(ROOT / DEFAULTS[k]) for k in keys}
        self.assertEqual(layers["idle"].shape, layers["talking"].shape)
        for key in keys[3:]:
            self.assertEqual(layers[key].shape, layers["bongo_base"].shape)
        anim = Animator()
        anim.set_layers(layers)
        s = dict(DEFAULTS, width=320, height=240)
        frame = anim.render(s, 0.2)
        self.assertTrue(anim.mouth)
        self.assertEqual(frame.shape, (240, 320, 4))
        self.assertEqual(frame.dtype, np.uint8)
        s.update(mode="Bongo Cat", bongo_mic=False)
        anim.render(s, 0, True, False)
        self.assertGreater(anim.left, 0)
        self.assertFalse(anim.mouth)

    def test_missing_image(self):
        with self.assertRaises(ValueError):
            load_png(ROOT / "assets" / "missing.png")


if __name__ == "__main__":
    unittest.main()

