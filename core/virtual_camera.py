import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

import cv2
import numpy as np
import pyvirtualcam


class FrameStore:
    def __init__(self):
        self.lock = threading.Lock()
        self.frame = None
        self.png = None
        self.version = 0
        self.png_version = -1

    def publish(self, frame):
        # Published arrays are immutable after this call.
        with self.lock:
            self.frame = frame
            self.version += 1

    def latest(self):
        with self.lock:
            return self.frame

    def encoded(self):
        with self.lock:
            if self.frame is None:
                return None
            if self.png_version == self.version:
                return self.png
            frame, version = self.frame, self.version
        bgra = cv2.cvtColor(frame, cv2.COLOR_RGBA2BGRA)
        ok, data = cv2.imencode(".png", bgra, [cv2.IMWRITE_PNG_COMPRESSION, 1])
        if not ok:
            return None
        png = data.tobytes()
        with self.lock:
            self.png, self.png_version = png, version
        return png


PAGE = b"""<!doctype html><html><head><meta charset="utf-8">
<style>html,body{margin:0;width:100%;height:100%;overflow:hidden;background:transparent}
img{width:100%;height:100%;object-fit:contain;display:block}</style></head>
<body><img id="frame" alt=""><script>
const image=document.getElementById('frame');
function next(){setTimeout(()=>{image.src='/frame.png?t='+Date.now()},33)}
image.onload=next;image.onerror=()=>setTimeout(next,500);next();
</script></body></html>"""


class TransparentOutput:
    def __init__(self, store):
        self.store = store
        self.server = None
        self.error = ""

    def start(self, port):
        store = self.store

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                path = urlsplit(self.path).path
                if path == "/":
                    body, content = PAGE, "text/html; charset=utf-8"
                elif path == "/frame.png":
                    body, content = store.encoded(), "image/png"
                    if body is None:
                        self.send_error(503)
                        return
                else:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", content)
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                try:
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def log_message(self, format, *args):
                pass

        try:
            self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            self.server.daemon_threads = True
            threading.Thread(target=self.server.serve_forever, daemon=True).start()
            self.error = ""
        except OSError as exc:
            self.error = str(exc)

    def stop(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None


class VirtualCamera:
    def __init__(self, store):
        self.store = store
        self.thread = None
        self.stop_event = threading.Event()
        self.error = ""
        self._state_lock = threading.Lock()
        self._state = "stopped"

    @property
    def state(self):
        with self._state_lock:
            return self._state

    def start(self, width, height, fps, alpha=False):
        with self._state_lock:
            if self.thread and self.thread.is_alive():
                return False
            self.stop_event = threading.Event()
            self.error = ""
            self._state = "starting"
            self.thread = threading.Thread(
                target=self._run, args=(width, height, fps, alpha), daemon=True)
            self.thread.start()
            return True

    def _run(self, width, height, fps, alpha=False):
        try:
            fmt = pyvirtualcam.PixelFormat.RGBA if alpha else pyvirtualcam.PixelFormat.RGB
            with pyvirtualcam.Camera(width=width, height=height, fps=fps, backend="unitycapture",
                                     device="MyVTuber Camera", fmt=fmt) as cam:
                with self._state_lock:
                    self._state = "stopping" if self.stop_event.is_set() else "running"
                black = np.zeros((height, width, 4 if alpha else 3), dtype=np.uint8)
                previous, rgb = None, black
                while not self.stop_event.is_set():
                    frame = self.store.latest()
                    if frame is None or frame.shape[:2] != (height, width):
                        cam.send(black)
                    else:
                        if frame is not previous:
                            rgb = frame if alpha else (frame[:, :, :3].astype(np.uint16) *
                                   frame[:, :, 3:4].astype(np.uint16) // 255).astype(np.uint8)
                            previous = frame
                        cam.send(np.ascontiguousarray(rgb))
                    cam.sleep_until_next_frame()
                cam.send(black)
        except Exception as exc:
            message = str(exc)
            if "registered" in message.lower() or "no camera" in message.lower():
                self.error = (
                    "MyVTuber Camera is not registered. Run MyVTuber_Setup.exe and "
                    "install the virtual camera component. Details: " + message)
            else:
                self.error = "Could not connect to MyVTuber Camera: " + message
        finally:
            with self._state_lock:
                self._state = "stopped"

    def stop(self):
        with self._state_lock:
            self.stop_event.set()
            if self.thread and self.thread.is_alive():
                if self._state != "stopped":
                    self._state = "stopping"

