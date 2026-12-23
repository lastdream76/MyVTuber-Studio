# Build with: python -m PyInstaller --clean --noconfirm MyVTuber.spec
from pathlib import Path
from PyInstaller.utils.hooks import collect_all

root = Path(SPECPATH)
cam_data, cam_bins, cam_hidden = collect_all("pyvirtualcam")
audio_data, audio_bins, audio_hidden = collect_all("_sounddevice_data")

a = Analysis(
    [str(root / "main.py")],
    pathex=[str(root)],
    binaries=cam_bins + audio_bins,
    datas=[(str(root / "assets"), "assets")] + cam_data + audio_data,
    hiddenimports=cam_hidden + audio_hidden + ["_sounddevice", "_cffi_backend"],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name="MyVTuber",
    console=False,
    debug=False,
    strip=False,
    upx=False,
    icon=str(root / "assets" / "app.ico"),
)

