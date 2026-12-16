# PyInstaller build spec: pyinstaller VirtualSteeringSystem.spec
# Run `python -c "from tracking.model import ensure_model; ensure_model()"` first
# so the MediaPipe model exists in models/ and gets bundled.
from PyInstaller.utils.hooks import collect_all

datas, binaries, hiddenimports = collect_all("mediapipe")
datas += [("models/hand_landmarker.task", "models")]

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
