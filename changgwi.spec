# PyInstaller spec: builds dist/Changgwi.exe, a single file that runs on a
# Windows PC with nothing installed (Python, SDL2 and the assets are inside).
# Build with:  build_exe.bat   (or: pyinstaller changgwi.spec)
from pathlib import Path

import sdl2dll

ROOT = Path(SPECPATH)
SDL_DLL_DIR = Path(sdl2dll.get_dllpath())

# Game assets, without the raw boss sprite sheets (only the build tool uses
# those).
datas = []
for path in (ROOT / "assets").rglob("*"):
    if path.is_file() and "skull_source" not in path.parts:
        target = path.parent.relative_to(ROOT).as_posix()
        datas.append((str(path), target))

# SDL2 and its image/font/mixer libraries, where pysdl2-dll looks for them.
binaries = [
    (str(dll), "sdl2dll/dll") for dll in SDL_DLL_DIR.glob("*.dll")
]

a = Analysis(
    ["main.py"],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=["sdl2dll"],
    excludes=["tkinter", "unittest", "PIL", "numpy"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    name="Changgwi",
    console=False,
    upx=False,
)
