# PyInstaller build spec: pip install -e . pyinstaller && pyinstaller VirtualSteeringSystem.spec
from PyInstaller.utils.hooks import collect_all

from virtual_steering.tracking.model import ensure_model

datas, binaries, hiddenimports = collect_all("mediapipe")
# The hand landmarker model is downloaded on first use; the build bundles it.
datas += [(str(ensure_model()), "virtual_steering/models"),
          ("src/virtual_steering/assets", "virtual_steering/assets")]

# Optional Windows-only libraries: the virtual controller (gamepad mode) and the DirectShow
# device names (camera settings). The game still works without them.
for package in ("vgamepad", "pygrabber", "comtypes"):
    try:
        pkg_datas, pkg_binaries, pkg_hidden = collect_all(package)
        datas += pkg_datas
        binaries += pkg_binaries
        hiddenimports += pkg_hidden
    except Exception:
        pass

a = Analysis(
    ["src/virtual_steering/__main__.py"],
    pathex=["src"],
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
