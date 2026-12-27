from pathlib import Path

import numpy as np
from PySide6.QtCore import QTimer, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QDoubleSpinBox,
    QFileDialog, QFormLayout, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QMainWindow,
    QMessageBox, QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

from core.animation import Animator, load_png
from core.audio_detector import AudioDetector
from core.render_worker import RenderWorker
from core.settings import MODELS, asset_path, normalize_custom_models, save_settings
from core.update_checker import UpdateChecker
from core.version import REPOSITORY, VERSION
from core.virtual_camera import FrameStore, TransparentOutput, VirtualCamera
from ui.character_view import CharacterView


STYLE = """
QWidget { background:#191b26; color:#e5e7f2; font-family:'Segoe UI'; font-size:10pt; }
QMainWindow { background:#141620; }
QLabel#title { font-size:23pt; font-weight:700; color:#f4efff; }
QLabel#muted { color:#a4a8bd; }
QPushButton, QComboBox, QLineEdit, QDoubleSpinBox {
 background:#292c3b; border:1px solid #404457; border-radius:7px; padding:7px; }
QPushButton:hover { background:#383d51; }
QPushButton#primary { background:#7157cf; color:white; border:0; font-weight:600; }
QPushButton#primary:hover { background:#8269df; }
QPushButton:checked { background:#413663; border:1px solid #7964be; color:white; }
QTabWidget::pane { border:1px solid #36394a; border-radius:8px; }
QTabBar::tab { padding:9px 7px; background:#222533; color:#b9bed1; }
QTabBar::tab:selected { background:#413663; color:white; }
QCheckBox { spacing:8px; }
"""


class MainWindow(QMainWindow):
    def __init__(self, root: Path, settings, settings_path=None):
        super().__init__()
        self.root, self.s = root, settings
        self.s["custom_models"] = normalize_custom_models(self.s.get("custom_models", []))
        self.settings_path = settings_path or root / "settings.json"
        self.setWindowTitle("MyVTuber Studio")
        self.resize(1150, 760)
        self.setMinimumSize(850, 590)
        self.setStyleSheet(STYLE)
        self.anim = Animator()
        self.audio = AudioDetector()
        self.update_checker = UpdateChecker()
        self.manual_update_check = False
        self.store = FrameStore()
        self.renderer = RenderWorker(self.anim, self.store)
        self.last_frame = None
        self.camera = VirtualCamera(self.store)
        self.output = TransparentOutput(self.store)
        self.output.start(self.s["port"])
        self.audio_active = False
        self.audio_error_seen = ""
        self.camera_error_seen = ""
        self.file_buttons = {}
        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.timeout.connect(self.persist)
        self.build_ui()
        self.load_layers()
        self.update_audio()
        self.renderer.start()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(round(1000 / self.s["fps"]))
        if self.s["check_updates"]:
            QTimer.singleShot(0, self.start_update_check)

    def build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(20, 16, 20, 16)
        header = QHBoxLayout()
        title = QLabel("MyVTuber Studio")
        title.setObjectName("title")
        header.addWidget(title)
        header.addStretch()
        header.addWidget(QLabel("VTuber model"))
        self.model = QComboBox()
        self.refresh_model_choices()
        self.sync_model()
        self.model.setToolTip("Choose the built-in character or load your own PNG pair.")
        self.model.currentTextChanged.connect(self.change_model)
        header.addWidget(self.model)
        add_model = QPushButton("Add model…")
        add_model.clicked.connect(self.add_model_dialog)
        header.addWidget(add_model)
        layout.addLayout(header)
        body = QHBoxLayout()
        self.view = CharacterView()
        self.view.moved.connect(self.move_character)
        self.view.scaled.connect(self.scale_character)
        body.addWidget(self.view, 3)
        panel = QWidget()
        panel.setMinimumWidth(355)
        panel.setMaximumWidth(440)
        panel_layout = QVBoxLayout(panel)
        self.nav = QGridLayout()
        self.nav_group = QButtonGroup(self)
        self.stack = QStackedWidget()
        panel_layout.addLayout(self.nav)
        panel_layout.addWidget(self.stack, 1)
        body.addWidget(panel, 2)
        layout.addLayout(body, 1)
        self.page("General")
        self.note("Drag the character in the preview. Use the mouse wheel to resize it.")
        reset = QPushButton("Reset position and size")
        reset.clicked.connect(self.reset_position)
        self.form.addRow(reset)
        self.form.addRow("Version", QLabel(VERSION))
        self.check("Check for updates at startup", "check_updates")
        update = QPushButton("Check GitHub for updates")
        update.clicked.connect(lambda: self.start_update_check(manual=True))
        self.form.addRow(update)
        self.update_status = QLabel("Update check pending")
        self.update_status.setWordWrap(True)
        self.update_status.setObjectName("muted")
        self.form.addRow(self.update_status)
        self.page("Character")
        pair = QPushButton("Load VTuber pair…")
        pair.clicked.connect(lambda: self.choose_set(("idle", "talking")))
        self.form.addRow(pair)
        for label, key in [("Idle PNG", "idle"), ("Talking PNG", "talking")]:
            self.file_row(label, key)
        self.note("Keep both PNGs on the same canvas size.")
        self.page("Microphone")
        self.mic_combo = QComboBox()
        self.form.addRow("Input device", self.mic_combo)
        refresh = QPushButton("Refresh devices")
        refresh.clicked.connect(self.retry_devices)
        self.form.addRow(refresh)
        self.refresh_devices()
        self.mic_combo.currentIndexChanged.connect(self.device_changed)
        self.check("Enable microphone", "mic_enabled", self.update_audio)
        self.number("Sensitivity ×", "gain", 0.1, 10, 0.1)
        self.number("Voice threshold", "threshold", 0.001, 1, 0.005, 3)
        self.number("Mouth hold (s)", "mouth_speed", 0, 1, 0.02)
        self.meter = QLabel("Level  0.000")
        self.form.addRow(self.meter)
        self.mic_status = QLabel()
        self.mic_status.setWordWrap(True)
        self.mic_status.setObjectName("muted")
        self.form.addRow(self.mic_status)
        self.page("Animation")
        self.number("Sway strength", "sway", 0, 2, 0.05)
        self.number("Animation speed", "animation_speed", 0.1, 3, 0.1)
        self.page("Camera")
        self.resolution = QComboBox()
        for w, h in [(640, 480), (1280, 720), (1920, 1080)]:
            self.resolution.addItem(f"{w} × {h}", (w, h))
        idx = self.resolution.findData((self.s["width"], self.s["height"]))
        self.resolution.setCurrentIndex(max(0, idx))
        self.form.addRow("Resolution", self.resolution)
        self.fps = QComboBox()
        for fps in (15, 24, 30, 60):
            self.fps.addItem(str(fps), fps)
        self.fps.setCurrentIndex(max(0, self.fps.findData(self.s["fps"])))
        self.form.addRow("FPS", self.fps)
        self.resolution.currentIndexChanged.connect(self.camera_format)
        self.fps.currentIndexChanged.connect(self.camera_format)
        self.alpha_box = self.check("Transparent OBS output (ARGB)", "camera_alpha")
        self.note(
            "The camera now offers ARGB first so OBS can keep transparency automatically. "
            "If the background is still opaque, set Video Format to ARGB; RGB24 drops alpha.")
        url = f"http://127.0.0.1:{self.s['port']}/"
        self.form.addRow(QLabel(url))
        copy = QPushButton("Copy transparent OBS URL")
        copy.clicked.connect(lambda: QApplication.clipboard().setText(url))
        self.form.addRow(copy)
        footer = QHBoxLayout()
        self.cam_button = QPushButton("Start virtual camera")
        self.cam_button.setObjectName("primary")
        self.cam_button.clicked.connect(self.toggle_camera)
        footer.addWidget(self.cam_button)
        self.status = QLabel("Camera stopped")
        self.status.setObjectName("muted")
        self.status.setWordWrap(True)
        footer.addWidget(self.status, 1)
        layout.addLayout(footer)
        if self.output.error:
            self.status.setText("Transparent output: " + self.output.error)

    def page(self, name):
        page = QWidget()
        outer = QVBoxLayout(page)
        self.form = QFormLayout()
        self.form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        outer.addLayout(self.form)
        outer.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(page)
        index = self.stack.addWidget(scroll)
        button = QPushButton(name)
        button.setCheckable(True)
        self.nav_group.addButton(button, index)
        self.nav.addWidget(button, index // 3, index % 3)
        button.clicked.connect(lambda checked=False, i=index: self.stack.setCurrentIndex(i))
        if index == 0:
            button.setChecked(True)

    def note(self, text):
        label = QLabel(text)
        label.setWordWrap(True)
        label.setObjectName("muted")
        self.form.addRow(label)

    def changed(self):
        self.save_timer.start(350)

    def start_update_check(self, manual=False):
        self.manual_update_check = self.manual_update_check or manual
        self.update_status.setText("Checking GitHub releases…")
        self.update_checker.start()

    def poll_updates(self):
        result = self.update_checker.poll()
        if result is None:
            return
        state, detail = result
        manual, self.manual_update_check = self.manual_update_check, False
        if state == "available":
            self.update_status.setText(f"New release available: {detail}")
            answer = QMessageBox.question(
                self, "MyVTuber update", f"Release {detail} is available. Open its GitHub page?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
            if answer == QMessageBox.Yes:
                QDesktopServices.openUrl(QUrl(f"https://github.com/{REPOSITORY}/releases/tag/{detail}"))
        elif state == "current":
            self.update_status.setText("You are up to date.")
        elif state == "empty":
            self.update_status.setText("No published releases found.")
        else:
            self.update_status.setText("Update check failed: " + detail)
        if manual and state != "available":
            QMessageBox.information(self, "Update check", self.update_status.text())

    def persist(self):
        try:
            save_settings(self.settings_path, self.s)
        except OSError as exc:
            self.status.setText("Settings: " + str(exc))

    def number(self, label, key, low, high, step, decimals=2):
        box = QDoubleSpinBox()
        box.setDecimals(decimals)
        box.setRange(low, high)
        box.setSingleStep(step)
        box.setValue(self.s[key])
        self.form.addRow(label, box)
        box.valueChanged.connect(lambda v: self.set_value(key, v))

    def set_value(self, key, value):
        self.s[key] = value
        self.changed()

    def check(self, label, key, callback=None):
        box = QCheckBox(label)
        box.setChecked(self.s[key])
        self.form.addRow(box)
        def change(value):
            self.set_value(key, value)
            if callback:
                callback()
        box.toggled.connect(change)
        return box

    def file_row(self, label, key):
        button = QPushButton(Path(self.s[key]).name)
        self.file_buttons[button] = key
        button.setToolTip(self.s[key])
        self.form.addRow(label, button)
        def choose():
            filename, _ = QFileDialog.getOpenFileName(self, "Choose PNG", str(self.root), "PNG images (*.png)")
            if not filename:
                return
            old = self.s[key]
            self.s[key] = filename
            if not self.load_layers():
                self.s[key] = old
                return
            button.setText(Path(filename).name)
            button.setToolTip(filename)
            self.sync_model()
            self.changed()
        button.clicked.connect(choose)

    def choose_set(self, keys):
        selected = {}
        for key in keys:
            filename, _ = QFileDialog.getOpenFileName(self, "Choose " + key + " PNG",
                                                      str(self.root), "PNG images (*.png)")
            if not filename:
                return
            selected[key] = filename
        old = self.s.copy()
        self.s.update(selected)
        if self.load_layers():
            self.changed()
            # Rebuild file labels on the next launch; update the visible buttons now.
            for button, key in self.file_buttons.items():
                button.setText(Path(self.s[key]).name)
                button.setToolTip(self.s[key])
            self.sync_model()
        else:
            self.s.update(old)

    def model_pairs(self):
        pairs = dict(MODELS)
        for model in self.s.get("custom_models", []):
            if isinstance(model, dict) and all(
                    isinstance(model.get(key), str) for key in ("name", "idle", "talking")):
                pairs[model["name"]] = (model["idle"], model["talking"])
        return pairs

    def refresh_model_choices(self):
        self.model.blockSignals(True)
        self.model.clear()
        self.model.addItems([*self.model_pairs(), "Custom"])
        self.model.model().item(self.model.count() - 1).setEnabled(False)
        self.model.blockSignals(False)

    def add_model_dialog(self):
        name, accepted = QInputDialog.getText(
            self, "Add VTuber model", "Model name:")
        if not accepted:
            return
        selected = {}
        for key in ("idle", "talking"):
            filename, _ = QFileDialog.getOpenFileName(
                self, "Choose " + key + " PNG", str(self.root), "PNG images (*.png)")
            if not filename:
                return
            selected[key] = filename
        self.add_model_pair(name, selected["idle"], selected["talking"])

    def add_model_pair(self, name, idle, talking):
        name = name.strip()
        if not name or name.casefold() in {key.casefold() for key in self.model_pairs()} | {"custom"}:
            QMessageBox.warning(
                self, "Add VTuber model", "Enter a unique name for this model.")
            return False
        try:
            layers = {
                "idle": load_png(asset_path(self.root, idle)),
                "talking": load_png(asset_path(self.root, talking)),
            }
            if layers["idle"].shape != layers["talking"].shape:
                raise ValueError("Idle and talking PNGs must have the same dimensions.")
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Character images", str(exc))
            return False
        models = self.s.setdefault("custom_models", [])
        models.append({"name": name, "idle": idle, "talking": talking})
        self.s["idle"], self.s["talking"] = idle, talking
        self.renderer.set_layers(layers)
        self.refresh_model_choices()
        self.sync_model()
        for button, key in self.file_buttons.items():
            if key in ("idle", "talking"):
                button.setText(Path(self.s[key]).name)
                button.setToolTip(self.s[key])
        self.changed()
        return True

    def sync_model(self):
        pair = (self.s["idle"], self.s["talking"])
        name = next((name for name, paths in self.model_pairs().items() if paths == pair), "Custom")
        self.model.blockSignals(True)
        self.model.setCurrentText(name)
        self.model.blockSignals(False)

    def change_model(self, name):
        pairs = self.model_pairs()
        if name not in pairs:
            return
        old = (self.s["idle"], self.s["talking"])
        self.s["idle"], self.s["talking"] = pairs[name]
        if not self.load_layers():
            self.s["idle"], self.s["talking"] = old
            self.sync_model()
            return
        for button, key in self.file_buttons.items():
            if key in ("idle", "talking"):
                button.setText(Path(self.s[key]).name)
                button.setToolTip(self.s[key])
        self.changed()

    def load_layers(self):
        try:
            keys = ("idle", "talking")
            layers = {k: load_png(asset_path(self.root, self.s[k])) for k in keys}
            if layers["idle"].shape != layers["talking"].shape:
                raise ValueError("Idle and talking PNGs must have the same dimensions.")
            self.renderer.set_layers(layers)
            return True
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Character images", str(exc))
            return False

    def refresh_devices(self):
        previous = self.s["microphone"]
        self.mic_combo.blockSignals(True)
        self.mic_combo.clear()
        self.mic_combo.addItem("System default", None)
        try:
            for index, name in AudioDetector.devices():
                self.mic_combo.addItem(name, (index, name))
        except Exception as exc:
            if hasattr(self, "status"):
                self.status.setText("Microphone devices: " + str(exc))
        selected = 0
        for i in range(1, self.mic_combo.count()):
            if self.mic_combo.itemData(i)[1] == previous:
                selected = i
                break
        self.mic_combo.setCurrentIndex(selected)
        self.mic_combo.blockSignals(False)

    def device_changed(self):
        data = self.mic_combo.currentData()
        self.s["microphone"] = data[1] if data else ""
        self.changed()
        self.audio.stop()
        self.audio_active = False
        self.update_audio()

    def retry_devices(self):
        self.audio.stop()
        self.audio_active = False
        self.refresh_devices()
        self.update_audio()

    def update_audio(self):
        wanted = self.s["mic_enabled"]
        if wanted and not self.audio_active:
            data = self.mic_combo.currentData()
            if self.s["microphone"] and not data:
                self.status.setText("Saved microphone unavailable. Select another input device.")
                return
            self.audio.start(data[0] if data else None)
            self.audio_active = True
            self.audio_error_seen = ""
        elif not wanted and self.audio_active:
            self.audio.stop()
            self.audio_active = False

    def move_character(self, dx, dy):
        self.s["x"] = min(1, max(0, self.s["x"] + dx))
        self.s["y"] = min(1, max(0, self.s["y"] + dy))
        self.changed()

    def scale_character(self, factor):
        self.s["scale"] = min(2, max(0.1, self.s["scale"] * factor))
        self.changed()

    def reset_position(self):
        self.s.update(x=0.5, y=0.52, scale=0.88)
        self.changed()

    def camera_format(self):
        size = self.resolution.currentData()
        if not size:
            return
        self.s["width"], self.s["height"] = size
        self.s["fps"] = self.fps.currentData()
        self.timer.setInterval(round(1000 / self.s["fps"]))
        self.changed()

    def toggle_camera(self):
        if self.camera.state in ("starting", "running"):
            self.camera.stop()
            self.status.setText("Stopping virtual camera")
        elif self.camera.state == "stopping":
            return
        else:
            self.camera_error_seen = ""
            if self.camera.start(
                    self.s["width"], self.s["height"], self.s["fps"], self.s["camera_alpha"]):
                self.status.setText("Connecting to MyVTuber Camera…")
            else:
                self.status.setText("The previous camera session is still closing.")

    def tick(self):
        self.poll_updates()
        level = self.audio.read() if self.audio_active else 0.0
        self.meter.setText(f"Level  {level:.3f}    × {self.s['gain']:.1f}")
        self.mic_status.setText(("Microphone: " + self.audio.error) if self.audio.error
                                else ("Input active" if self.audio_active else "Input disabled"))
        if self.audio.error and self.audio.error != self.audio_error_seen:
            self.audio_error_seen = self.audio.error
            self.status.setText("Microphone: " + self.audio.error)
        self.renderer.submit(self.s, level)
        frame = self.store.latest()
        if frame is not None and frame is not self.last_frame:
            self.view.set_frame(frame)
            self.last_frame = frame
        if self.renderer.error:
            self.status.setText("Rendering: " + self.renderer.error)
        camera_state = self.camera.state
        self.cam_button.setText(
            "Cancel camera start" if camera_state == "starting"
            else "Stop virtual camera" if camera_state == "running"
            else "Stopping…" if camera_state == "stopping" else "Start virtual camera")
        self.cam_button.setEnabled(camera_state != "stopping")
        self.resolution.setEnabled(camera_state == "stopped")
        self.fps.setEnabled(camera_state == "stopped")
        self.alpha_box.setEnabled(camera_state == "stopped")
        if self.camera.error and self.camera.error != self.camera_error_seen:
            self.camera_error_seen = self.camera.error
            self.status.setText("Virtual camera: " + self.camera.error)
        elif camera_state == "starting":
            self.status.setText("Connecting to MyVTuber Camera…")
        elif camera_state == "running":
            self.status.setText("MyVTuber Camera active")
        elif camera_state == "stopping":
            self.status.setText("Stopping virtual camera")
        elif not self.camera.error and self.status.text() in (
                "MyVTuber Camera active", "Stopping virtual camera", "Connecting to MyVTuber Camera…"):
            self.status.setText("Camera stopped")

    def closeEvent(self, event):
        self.camera.stop()
        if self.camera.thread:
            self.camera.thread.join(timeout=5)
            if self.camera.thread.is_alive():
                QMessageBox.warning(
                    self, "MyVTuber Studio",
                    "The virtual camera is still shutting down. Wait a moment and close the app again.")
                event.ignore()
                return
        self.timer.stop()
        self.audio.stop()
        self.renderer.stop()
        self.output.stop()
        self.persist()
        event.accept()

