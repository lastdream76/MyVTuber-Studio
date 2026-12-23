import math
import random
import time

import cv2
import numpy as np

_ALPHA = np.arange(256, dtype=np.float32)[:, None]
_CHANNEL = np.arange(256, dtype=np.float32)[None, :]
UNPREMULTIPLY = np.minimum(255, np.rint(_CHANNEL * 255 / np.maximum(_ALPHA, 1))).astype(np.uint8)
UNPREMULTIPLY[0] = 0


def load_png(path):
    try:
        data = np.fromfile(str(path), dtype=np.uint8)
        image = cv2.imdecode(data, cv2.IMREAD_UNCHANGED)
    except (OSError, ValueError, cv2.error) as exc:
        raise ValueError(f"Cannot read PNG: {path}") from exc
    if image is None or image.ndim != 3 or image.shape[2] not in (3, 4):
        raise ValueError(f"Expected RGB or RGBA PNG: {path}")
    if image.dtype != np.uint8:
        raise ValueError(f"Expected 8-bit PNG: {path}")
    rgba = cv2.cvtColor(image, cv2.COLOR_BGRA2RGBA if image.shape[2] == 4 else cv2.COLOR_BGR2RGBA)
    result = rgba.copy()
    result[:, :, :3] = ((rgba[:, :, :3].astype(np.uint16) *
                         rgba[:, :, 3:4].astype(np.uint16) + 127) // 255).astype(np.uint8)
    return result


def over(bottom, top):
    return top + bottom * (1.0 - top[:, :, 3:4])


class Animator:
    def __init__(self):
        self.last = time.monotonic()
        self.t = 0.0
        self.mouth = False
        self.last_voice = -100.0
        self.envelope = 0.0
        self.mode = None
        self.left = self.right = 0.0
        self.layers = {}
        self.paws = {}
        rng = random.Random(17)
        self.phase = [rng.uniform(0, math.tau) for _ in range(3)]

    def set_layers(self, layers):
        self.layers = layers
        self.paws = {}
        for key in ("left_paw", "right_paw"):
            image = layers[key]
            x, y, w, h = cv2.boundingRect((image[:, :, 3] > 0).astype(np.uint8))
            self.paws[key] = (x, y, image[y:y+h, x:x+w].copy())

    def draw_paw(self, base, key, shift):
        x, y, paw = self.paws[key]
        if not paw.size:
            return
        whole = int(math.floor(shift))
        fraction = shift - whole
        y += whole
        h, w = paw.shape[:2]
        height = min(h + 1, base.shape[0] - y)
        if height <= 0:
            return
        moved = cv2.warpAffine(paw, np.float32([[1, 0, 0], [0, 1, fraction]]),
                               (w, h + 1))[:height]
        area = base[y:y+height, x:x+w]
        # Both inputs have premultiplied alpha.
        blend = (area.astype(np.uint16) * (255 - moved[:, :, 3:4].astype(np.uint16)) + 127) // 255
        area[:] = np.minimum(255, moved.astype(np.uint16) + blend).astype(np.uint8)

    def render(self, s, level, left=False, right=False):
        now = time.monotonic()
        if self.mode != s["mode"]:
            self.mode = s["mode"]
            self.last_voice = -100.0
            self.envelope = 0.0
        dt = min(0.1, max(0.001, now - self.last))
        self.last = now
        self.t += dt * s["animation_speed"]
        release = max(0.025, s["mouth_speed"] * 0.5)
        self.envelope = max(level * s["gain"], self.envelope * math.exp(-dt / release))
        voice = self.envelope >= s["threshold"]
        use_mic = s["mic_enabled"] and (s["mode"] == "VTuber" or s["bongo_mic"])
        if voice and use_mic:
            self.last_voice = now
        self.mouth = use_mic and (voice or now - self.last_voice < s["mouth_speed"])
        a = 1 - math.exp(-s["paw_speed"] * dt)
        self.left += (float(left) - self.left) * a
        self.right += (float(right) - self.right) * a
        if not self.layers:
            return np.zeros((s["height"], s["width"], 4), dtype=np.uint8)
        if s["mode"] == "VTuber":
            base = self.layers["talking" if self.mouth else "idle"]
        else:
            base = self.layers["bongo_talking" if self.mouth else "bongo_base"].copy()
            for key, amount in (("left_paw", self.left), ("right_paw", self.right)):
                shift = amount * s["paw_strength"] * base.shape[0] * 0.045
                self.draw_paw(base, key, shift)
        t = self.t
        strength = s["sway"]
        angle = strength * (1.8 * math.sin(t * 1.35 + self.phase[0]) +
                            0.6 * math.sin(t * 2.1 + self.phase[1]))
        bob = strength * 0.012 * math.sin(t * 1.8 + self.phase[2])
        if self.mouth:
            bob -= min(level * s["gain"], 0.3) * 0.045 * abs(math.sin(t * 9))
        h, w = base.shape[:2]
        W, H = s["width"], s["height"]
        scale = min(W / w, H / h) * s["scale"]
        mat = cv2.getRotationMatrix2D((w / 2, h / 2), angle, scale)
        mat[0, 2] += s["x"] * W - w / 2
        mat[1, 2] += (s["y"] + bob) * H - h / 2
        frame = cv2.warpAffine(base, mat, (W, H), flags=cv2.INTER_LINEAR)
        frame[:, :, :3] = UNPREMULTIPLY[frame[:, :, 3:4], frame[:, :, :3]]
        return frame

