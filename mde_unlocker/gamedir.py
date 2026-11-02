"""Find Mafia: Definitive Edition installs in Steam libraries (Windows, Linux, macOS/CrossOver)."""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import Iterable, List

GAME_FOLDER = "Mafia Definitive Edition"
EXE_NAME = "mafiadefinitiveedition.exe"


def _steam_roots() -> Iterable[Path]:
    home = Path.home()
    if sys.platform == "win32":
        try:
            import winreg  # type: ignore

            for hive, key in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
                              (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam")):
                try:
                    with winreg.OpenKey(hive, key) as k:
                        for name in ("SteamPath", "InstallPath"):
                            try:
                                yield Path(winreg.QueryValueEx(k, name)[0])
                            except OSError:
                                pass
                except OSError:
                    pass
        except ImportError:
            pass
        for env in ("ProgramFiles(x86)", "ProgramFiles"):
            if os.environ.get(env):
                yield Path(os.environ[env]) / "Steam"
    elif sys.platform == "darwin":
        bottles = home / "Library" / "Application Support" / "CrossOver" / "Bottles"
        if bottles.is_dir():
            for b in sorted(bottles.iterdir()):
                yield b / "drive_c" / "Program Files (x86)" / "Steam"
                yield b / "drive_c" / "Program Files" / "Steam"
    else:
        yield home / ".steam" / "steam"
        yield home / ".local" / "share" / "Steam"
        yield home / ".var" / "app" / "com.valvesoftware.Steam" / ".local" / "share" / "Steam"


def _library_paths(steam_root: Path) -> Iterable[Path]:
    yield steam_root
    vdf = steam_root / "steamapps" / "libraryfolders.vdf"
    if not vdf.is_file():
        return
    try:
        text = vdf.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    for raw in re.findall(r'"path"\s+"([^"]+)"', text):
        p = raw.replace("\\\\", "\\")
        # Windows-style paths inside a CrossOver bottle map onto drive_c
        m = re.match(r"^([A-Za-z]):\\(.*)$", p)
        if m and sys.platform != "win32":
            drive_c = steam_root
            while drive_c.name != "drive_c" and drive_c != drive_c.parent:
                drive_c = drive_c.parent
            if drive_c.name == "drive_c" and m.group(1).lower() == "c":
                yield drive_c.joinpath(*m.group(2).split("\\"))
            continue
        yield Path(p)


def find_installs() -> List[Path]:
    found: List[Path] = []
    for root in _steam_roots():
        if not root.is_dir():
            continue
        for lib in _library_paths(root):
            cand = lib / "steamapps" / "common" / GAME_FOLDER
            if (cand / EXE_NAME).is_file():
                resolved = cand.resolve()
                if resolved not in [f.resolve() for f in found]:
                    found.append(cand)
    return found


def is_game_dir(path: Path) -> bool:
    return (Path(path) / EXE_NAME).is_file()
