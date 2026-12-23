import json
from pathlib import Path

MODELS = {
    "Chibi": ("assets/models/model3/idle.png", "assets/models/model3/talking.png"),
}

DEFAULTS = {
    "mode": "VTuber", "idle": "assets/models/model3/idle.png", "talking": "assets/models/model3/talking.png",
    "bongo_base": "assets/bongo_base.png", "left_paw": "assets/left_paw.png",
    "right_paw": "assets/right_paw.png", "bongo_talking": "assets/bongo_talking.png",
    "microphone": "", "mic_enabled": True,
    "gain": 1.0, "threshold": 0.035, "mouth_speed": 0.12,
    "sway": 0.45, "animation_speed": 1.0, "paw_speed": 12.0, "paw_strength": 0.8,
    "left_keys": "A S D F Q W E R", "right_keys": "J K L ; U I O P",
    "mouse_enabled": True, "bongo_mic": False, "width": 1280, "height": 720,
    "fps": 30, "x": 0.5, "y": 0.52, "scale": 0.88, "port": 8765,
    "camera_alpha": False
}


def load_settings(path: Path):
    data = DEFAULTS.copy()
    if path.exists():
        loaded = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            raise ValueError("settings.json must contain a JSON object")
        for key, default in DEFAULTS.items():
            value = loaded.get(key, default)
            if type(value) is type(default) or (type(default) is float and type(value) is int):
                data[key] = value
        if (data["idle"], data["talking"]) in (
            ("assets/idle.png", "assets/talking.png"),
            ("assets/models/model2/idle.png", "assets/models/model2/talking.png"),
        ):
            data["idle"], data["talking"] = MODELS["Chibi"]
    return data


def save_settings(path: Path, data):
    temp = path.with_suffix(".json.tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


def asset_path(root: Path, value: str):
    path = Path(value)
    return path if path.is_absolute() else root / path

