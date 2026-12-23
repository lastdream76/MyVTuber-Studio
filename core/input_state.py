import ctypes
import sys

# Poll only configured keys. No hooks, event recording or input modification.
KEYS = {chr(n): n for n in range(65, 91)}
KEYS.update({str(n): 48 + n for n in range(10)})
KEYS.update({f"F{n}": 0x70 + n - 1 for n in range(1, 13)})
KEYS.update({";": 0xBA, ",": 0xBC, ".": 0xBE, "/": 0xBF,
             "SPACE": 0x20, "ENTER": 0x0D, "SHIFT": 0x10, "CTRL": 0x11,
             "LEFT": 0x25, "UP": 0x26, "RIGHT": 0x27, "DOWN": 0x28})


def parse_keys(text):
    tokens = text.upper().split()
    invalid = [key for key in tokens if key not in KEYS]
    if invalid:
        raise ValueError("Unknown keys: " + ", ".join(invalid))
    return tuple(KEYS[key] for key in tokens)


class InputState:
    def __init__(self):
        self._get = None
        if sys.platform == "win32":
            self._get = ctypes.windll.user32.GetAsyncKeyState
            self._get.argtypes = [ctypes.c_int]
            self._get.restype = ctypes.c_short

    def down(self, codes):
        return bool(self._get and any(self._get(code) & 0x8000 for code in codes))

    def mouse(self):
        return self.down((0x01,)), self.down((0x02,))

