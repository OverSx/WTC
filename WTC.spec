# Build a portable Windows folder: dist/WTC/WTC.exe and its _internal resources.
from pathlib import Path

root = Path(SPECPATH)
a = Analysis(
    [str(root / "main.py")],
    pathex=[str(root)],
    binaries=[],
    datas=[(str(root / "qml"), "qml"),
           (str(root / "assets"), "assets"),
           (str(root / "app" / "product_dictionary.json"), "app")],
    hiddenimports=["PySide6.QtSvg", "PySide6.QtWebEngineQuick"],
    hookspath=[], hooksconfig={}, runtime_hooks=[], excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True,
    name="WTC", debug=False, bootloader_ignore_signals=False,
    strip=False, upx=False, console=False,
    icon=str(root / "assets" / "branding" / "wtc.ico"),
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="WTC")
