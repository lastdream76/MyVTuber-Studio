import unittest
from unittest.mock import patch
from urllib.request import urlopen

import cv2
import numpy as np
import pyvirtualcam

from core.virtual_camera import FrameStore, TransparentOutput, VirtualCamera


class OutputTests(unittest.TestCase):
    def test_transparent_source(self):
        store = FrameStore()
        frame = np.zeros((4, 6, 4), dtype=np.uint8)
        frame[1, 2] = (255, 0, 0, 128)
        store.publish(frame)
        output = TransparentOutput(store)
        output.start(0)
        self.assertIsNotNone(output.server, output.error)
        try:
            port = output.server.server_address[1]
            with urlopen(f"http://127.0.0.1:{port}/frame.png", timeout=5) as response:
                data = np.frombuffer(response.read(), dtype=np.uint8)
            decoded = cv2.imdecode(data, cv2.IMREAD_UNCHANGED)
            self.assertEqual(tuple(decoded[1, 2]), (0, 0, 255, 128))
        finally:
            output.stop()

    def test_camera_black_composite(self):
        store = FrameStore()
        frame = np.zeros((2, 2, 4), dtype=np.uint8)
        frame[0, 0] = (200, 100, 50, 128)
        store.publish(frame)
        camera = VirtualCamera(store)
        sent = []

        class FakeCamera:
            def __init__(self, **kwargs):
                self.options = kwargs
                self_test.assertEqual(kwargs["backend"], "unitycapture")
                self_test.assertEqual(kwargs["device"], "MyVTuber Camera")

            def __enter__(self):
                return self

            def __exit__(self, *args):
                pass

            def send(self, rgb):
                sent.append(rgb.copy())

            def sleep_until_next_frame(self):
                camera.stop()

        self_test = self
        with patch("core.virtual_camera.pyvirtualcam.Camera", FakeCamera):
            camera._run(2, 2, 30)
        self.assertFalse(camera.error)
        self.assertEqual(tuple(sent[0][0, 0]), (100, 50, 25))
        self.assertFalse(sent[-1].any())

    def test_camera_alpha_and_missing_driver(self):
        store = FrameStore()
        frame = np.zeros((2, 2, 4), dtype=np.uint8)
        frame[0, 0] = (200, 100, 50, 128)
        store.publish(frame)
        camera = VirtualCamera(store)
        with patch("core.virtual_camera.pyvirtualcam.Camera") as factory:
            sink = factory.return_value.__enter__.return_value
            sink.sleep_until_next_frame.side_effect = camera.stop
            camera._run(2, 2, 30, True)
            self.assertEqual(factory.call_args.kwargs["fmt"], pyvirtualcam.PixelFormat.RGBA)
            np.testing.assert_array_equal(sink.send.call_args_list[0].args[0], frame)
        with patch("core.virtual_camera.pyvirtualcam.Camera",
                   side_effect=RuntimeError("No camera registered with this name.")):
            camera._run(2, 2, 30)
        self.assertIn("Install MyVTuber Camera", camera.error)


if __name__ == "__main__":
    unittest.main()

