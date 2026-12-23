from pathlib import Path

import numpy as np
from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QDoubleSpinBox,
    QFileDialog, QFormLayout, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMainWindow,
    QMessageBox, QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

from core.animation import Animator, load_png
from core.audio_detector import AudioDetector
from core.input_state import InputState, parse_keys
from core.render_worker import RenderWorker
from core.settings import MODELS, asset_path, save_settings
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
        self.settings_path = settings_path or root / "settings.json"
        self.setWindowTitle("MyVTuber Studio")
        self.resize(1150, 760)
        self.setMinimumSize(850, 590)
        self.setStyleSheet(STYLE)
        self.anim = Animator()
        self.audio = AudioDetector()
        self.inputs = InputState()
        self.store = FrameStore()
        self.renderer = RenderWorker(self.anim, self.store)
        self.last_frame = None
        self.camera = VirtualCamera(self.store)
        self.output = TransparentOutput(self.store)
        self.output.start(self.s["port"])
        self.audio_active = False
        self.audio_error_seen = ""
        self.camera_error_seen = ""
        self.keys = ((), ())
        self.file_buttons = {}
        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.timeout.connect(self.persist)
        self.build_ui()
        self.load_layers()
        self.update_keys()
        self.update_audio()
        self.renderer.start()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(round(1000 / self.s["fps"]))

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
        header.addWidget(QLabel("Character mode"))
        self.mode = QComboBox()
        self.mode.addItems(["VTuber", "Bongo Cat"])
        self.mode.setCurrentText(self.s["mode"])
        header.addWidget(self.mode)
        header.addWidget(QLabel("VTuber model"))
        self.model = QComboBox()
        self.model.addItems([*MODELS, "Custom"])
        self.model.model().item(len(MODELS)).setEnabled(False)
        self.sync_model()
        self.model.setEnabled(self.s["mode"] == "VTuber")
        self.model.setToolTip("Choose a VTuber PNG pair. Bongo Cat uses its own layers.")
        self.model.currentTextChanged.connect(self.change_model)
        header.addWidget(self.model)
        layout.addLayout(header)
        self.mode.currentTextChanged.connect(self.change_mode)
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
        self.page("Character")
        pair = QPushButton("Load VTuber pair…")
        pair.clicked.connect(lambda: self.choose_set(("idle", "talking")))
        self.form.addRow(pair)
        group = QPushButton("Load Bongo set…")
        group.clicked.connect(lambda: self.choose_set(("bongo_base", "bongo_talking", "left_paw", "right_paw")))
        self.form.addRow(group)
        for label, key in [("Idle PNG", "idle"), ("Talking PNG", "talking"),
                           ("Bongo base", "bongo_base"), ("Bongo talking", "bongo_talking"),
                           ("Left paw", "left_paw"), ("Right paw", "right_paw")]:
            self.file_row(label, key)
        self.note("Keep images in each mode the same canvas size. Paw PNGs should be transparent.")
        self.page("Microphone")
        self.mic_combo = QComboBox()
        self.form.addRow("Input device", self.mic_combo)
        refresh = QPushButton("Refresh devices")
        refresh.clicked.connect(self.retry_devices)
        self.form.addRow(refresh)
        self.refresh_devices()
        self.mic_combo.currentIndexChanged.connect(self.device_changed)
        self.check("Enable microphone", "mic_enabled", self.update_audio)
        self.check("Also use mic in Bongo mode", "bongo_mic", self.update_audio)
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
        self.number("Paw speed", "paw_speed", 2, 30, 1)
        self.number("Paw movement", "paw_strength", 0, 2, 0.1)
        self.check("React to mouse clicks", "mouse_enabled")
        for label, key in [("Left paw keys", "left_keys"), ("Right paw keys", "right_keys")]:
            edit = QLineEdit(self.s[key])
            self.form.addRow(label, edit)
            edit.editingFinished.connect(lambda e=edit, k=key: self.commit_keys(k, e))
        self.note("Use space-separated A–Z, 0–9, F1–F12, SPACE, ENTER, SHIFT, CTRL, arrows or ; , . /.")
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
        self.alpha_box = self.check("Transparent output (ARGB)", "camera_alpha")
        self.note("Install MyVTuber Camera once using the separate camera setup package. Transparent output requires a compatible receiver.")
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

    def sync_model(self):
        pair = (self.s["idle"], self.s["talking"])
        name = next((name for name, paths in MODELS.items() if paths == pair), "Custom")
        self.model.blockSignals(True)
        self.model.setCurrentText(name)
        self.model.blockSignals(False)

    def change_model(self, name):
        if name not in MODELS:
            return
        old = (self.s["idle"], self.s["talking"])
        self.s["idle"], self.s["talking"] = MODELS[name]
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
            keys = ("idle", "talking", "bongo_base", "bongo_talking", "left_paw", "right_paw")
            layers = {k: load_png(asset_path(self.root, self.s[k])) for k in keys}
            if layers["idle"].shape != layers["talking"].shape:
                raise ValueError("Idle and talking PNGs must have the same dimensions.")
            if any(layers[k].shape != layers["bongo_base"].shape
                   for k in ("bongo_talking", "left_paw", "right_paw")):
                raise ValueError("All Bongo PNGs must have the same dimensions.")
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
        wanted = self.s["mic_enabled"] and (self.s["mode"] == "VTuber" or self.s["bongo_mic"])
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

    def change_mode(self, mode):
        self.set_value("mode", mode)
        self.model.setEnabled(mode == "VTuber")
        self.update_audio()

    def update_keys(self):
        try:
            self.keys = (parse_keys(self.s["left_keys"]), parse_keys(self.s["right_keys"]))
        except ValueError as exc:
            self.status.setText(str(exc))
            self.keys = ((), ())

    def commit_keys(self, key, edit):
        try:
            parse_keys(edit.text())
        except ValueError as exc:
            QMessageBox.warning(self, "Key selection", str(exc))
            edit.setText(self.s[key])
            return
        self.set_value(key, edit.text())
        self.update_keys()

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
        if self.camera.thread and self.camera.thread.is_alive():
            self.camera.stop()
            self.status.setText("Stopping virtual camera")
        else:
            self.camera_error_seen = ""
            self.camera.start(self.s["width"], self.s["height"], self.s["fps"], self.s["camera_alpha"])

    def tick(self):
        level = self.audio.read() if self.audio_active else 0.0
        self.meter.setText(f"Level  {level:.3f}    × {self.s['gain']:.1f}")
        self.mic_status.setText(("Microphone: " + self.audio.error) if self.audio.error
                                else ("Input active" if self.audio_active else "Input disabled"))
        if self.audio.error and self.audio.error != self.audio_error_seen:
            self.audio_error_seen = self.audio.error
            self.status.setText("Microphone: " + self.audio.error)
        bongo = self.s["mode"] == "Bongo Cat"
        ml, mr = self.inputs.mouse() if bongo and self.s["mouse_enabled"] else (False, False)
        left = bongo and (self.inputs.down(self.keys[0]) or ml)
        right = bongo and (self.inputs.down(self.keys[1]) or mr)
        self.renderer.submit(self.s, level, left, right)
        frame = self.store.latest()
        if frame is not None and frame is not self.last_frame:
            self.view.set_frame(frame)
            self.last_frame = frame
        if self.renderer.error:
            self.status.setText("Rendering: " + self.renderer.error)
        alive = bool(self.camera.thread and self.camera.thread.is_alive())
        self.cam_button.setText("Stop virtual camera" if alive else "Start virtual camera")
        self.resolution.setEnabled(not alive)
        self.fps.setEnabled(not alive)
        self.alpha_box.setEnabled(not alive)
        if self.camera.error and self.camera.error != self.camera_error_seen:
            self.camera_error_seen = self.camera.error
            self.status.setText("Virtual camera: " + self.camera.error)
        elif self.camera.running:
            self.status.setText("MyVTuber Camera active")
        elif not alive and self.status.text() in ("MyVTuber Camera active", "Stopping virtual camera"):
            self.status.setText("Camera stopped")

    def closeEvent(self, event):
        self.timer.stop()
        self.audio.stop()
        self.renderer.stop()
        self.camera.stop()
        if self.camera.thread:
            self.camera.thread.join(timeout=1)
        self.output.stop()
        self.persist()
        event.accept()

