import math
import threading
import time

import numpy as np
import sounddevice as sd


class AudioDetector:
    """PortAudio runs the callback on its own thread. Device startup is off the UI thread."""

    def __init__(self):
        self.level = 0.0
        self.error = ""
        self._stop = threading.Event()
        self._thread = None
        self._lock = threading.Lock()

    @staticmethod
    def devices():
        return [(i, d["name"]) for i, d in enumerate(sd.query_devices())
                if d["max_input_channels"] > 0]

    def start(self, device=None):
        self.stop()
        self._stop = threading.Event()
        self.error = ""
        self._thread = threading.Thread(target=self._run, args=(device, self._stop), daemon=True)
        self._thread.start()

    def _run(self, device, stop):
        def callback(indata, frames, timing, status):
            if stop.is_set():
                return
            rms = float(np.sqrt(np.mean(np.square(indata[:, 0], dtype=np.float32))))
            with self._lock:
                if not stop.is_set():
                    self.level = rms if math.isfinite(rms) else 0.0
        try:
            info = sd.query_devices(device, "input")
            with sd.InputStream(device=device, channels=1, samplerate=info["default_samplerate"],
                                dtype="float32", callback=callback):
                stop.wait()
        except Exception as exc:
            if not stop.is_set():
                self.error = str(exc)
        finally:
            with self._lock:
                if not stop.is_set():
                    self.level = 0.0

    def read(self):
        with self._lock:
            return self.level

    def stop(self):
        self._stop.set()
        with self._lock:
            self.level = 0.0
        # PortAudio may still be opening a device. Never wait on the GUI thread.

