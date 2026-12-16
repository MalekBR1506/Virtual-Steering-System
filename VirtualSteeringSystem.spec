# PyInstaller build spec: pyinstaller VirtualSteeringSystem.spec
# Run `python -c "from tracking.model import ensure_model; ensure_model()"` first
# so the MediaPipe model exists in models/ and gets bundled.
from PyInstaller.utils.hooks import collect_all

datas, binaries, hiddenimports = collect_all("mediapipe")
datas += [("models/hand_landmarker.task", "models"), ("assets", "assets")]

# Gamepad mode (Windows only): the virtual controller library and its DLL.
try:
    gp_datas, gp_binaries, gp_hidden = collect_all("vgamepad")
    datas += gp_datas
    binaries += gp_binaries
    hiddenimports += gp_hidden
except Exception:
    pass

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "pytest", "flake8"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="VirtualSteeringSystem",
    console=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="VirtualSteeringSystem")
