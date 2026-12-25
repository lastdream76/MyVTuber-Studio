import json
from pathlib import Path

MODELS = {
    "Chibi": ("assets/models/model3/idle.png", "assets/models/model3/talking.png"),
    "Drawn": ("assets/models/model2/idle.png", "assets/models/model2/talking.png"),
}

DEFAULTS = {
    "idle": "assets/models/model3/idle.png", "talking": "assets/models/model3/talking.png",
    "microphone": "", "mic_enabled": True,
    "gain": 1.0, "threshold": 0.035, "mouth_speed": 0.12,
    "sway": 0.45, "animation_speed": 1.0, "width": 1280, "height": 720,
    "fps": 30, "x": 0.5, "y": 0.52, "scale": 0.88, "port": 8765,
    "camera_alpha": True, "camera_alpha_migrated": True, "check_updates": True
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
        if loaded.get("camera_alpha_migrated") is not True:
            data["camera_alpha"] = True
            data["camera_alpha_migrated"] = True
        if (data["idle"], data["talking"]) == ("assets/idle.png", "assets/talking.png"):
            data["idle"], data["talking"] = MODELS["Chibi"]
    return data


def save_settings(path: Path, data):
    temp = path.with_suffix(".json.tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


def asset_path(root: Path, value: str):
    path = Path(value)
    return path if path.is_absolute() else root / path

