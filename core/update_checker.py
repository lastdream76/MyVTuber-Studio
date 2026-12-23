import json
import re
import threading
from queue import Empty, SimpleQueue
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from core.version import REPOSITORY, VERSION

LATEST_URL = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
RELEASES_URL = f"https://github.com/{REPOSITORY}/releases"


def parse_version(tag):
    match = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", tag.strip())
    if not match:
        raise ValueError("Expected a release tag like v1.2.3")
    return tuple(map(int, match.groups()))


def latest_release():
    request = Request(LATEST_URL, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": f"MyVTuber-Studio/{VERSION}",
    })
    try:
        with urlopen(request, timeout=8) as response:
            data = json.loads(response.read(262145))
    except HTTPError as exc:
        if exc.code == 404:
            return None
        raise ValueError(f"GitHub returned HTTP {exc.code}") from exc
    except URLError as exc:
        raise ValueError(f"Cannot reach GitHub: {exc.reason}") from exc
    tag = data.get("tag_name", "")
    if not isinstance(tag, str):
        raise ValueError("Invalid GitHub release tag")
    version = parse_version(tag)
    return tag, version


class UpdateChecker:
    def __init__(self):
        self.results = SimpleQueue()
        self.running = False

    def start(self):
        if self.running:
            return
        self.running = True
        threading.Thread(target=self._check, daemon=True).start()

    def _check(self):
        try:
            release = latest_release()
            if release is None:
                self.results.put(("empty", ""))
            elif release[1] > parse_version(VERSION):
                self.results.put(("available", release[0]))
            else:
                self.results.put(("current", release[0]))
        except Exception as exc:
            self.results.put(("error", str(exc)))

    def poll(self):
        try:
            result = self.results.get_nowait()
        except Empty:
            return None
        self.running = False
        return result
