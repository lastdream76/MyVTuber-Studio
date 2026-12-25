import sys
import os
import json
from pathlib import Path

from PySide6.QtWidgets import QApplication, QMessageBox
from core.settings import DEFAULTS, MODELS, load_settings
from ui.main_window import MainWindow


def settings_path_for(root, bundled, environ=None):
    if not bundled:
        return Path(root) / "settings.json"
    environment = os.environ if environ is None else environ
    base = environment.get("LOCALAPPDATA") or str(Path.home())
    return Path(base) / "MyVTuber" / "settings.json"


def self_test(root, report):
    from core.animation import Animator, load_png
    result = {"ok": False}
    try:
        app = QApplication([])
        animator = Animator()
        for name, (idle, talking) in MODELS.items():
            settings = dict(DEFAULTS, idle=idle, talking=talking, width=320, height=240)
            keys = ("idle", "talking")
            animator.set_layers({key: load_png(root / settings[key]) for key in keys})
            frame = animator.render(settings, 0.1)
            if frame.shape != (240, 320, 4):
                raise ValueError("Invalid frame")
        result["ok"] = True
    except Exception as exc:
        result["error"] = str(exc)
    Path(report).write_text(json.dumps(result), encoding="utf-8")
    return 0 if result["ok"] else 1


def main():
    bundled = getattr(sys, "frozen", False)
    root = Path(sys._MEIPASS) if bundled else Path(__file__).resolve().parent
    if len(sys.argv) == 3 and sys.argv[1] == "--self-test":
        return self_test(root, sys.argv[2])
    app = QApplication(sys.argv)
    app.setApplicationName("MyVTuber")
    settings_path = None
    try:
        settings_path = settings_path_for(root, bundled)
        if bundled:
            settings_path.parent.mkdir(parents=True, exist_ok=True)
        settings = load_settings(settings_path)
        window = MainWindow(root, settings, settings_path)
    except Exception as exc:
        location = f"\nSettings file: {settings_path}" if settings_path else ""
        QMessageBox.critical(
            None, "MyVTuber Studio",
            f"Could not initialize MyVTuber Studio.{location}\n\n{exc}")
        return 1
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

