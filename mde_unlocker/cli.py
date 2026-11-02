"""Command-line interface: mde-unlocker {detect,status,apply,restore,write-config,gui}."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional

from . import __version__, core, gamedir
from .exe_patch import PatchError
from .settings import PRESETS, Settings, load_ini, preset, set_value, to_ini
from .xml_edits import XmlEditError


def _resolve_game_dir(arg: Optional[str]) -> Path:
    if arg:
        p = Path(arg).expanduser()
        if not gamedir.is_game_dir(p):
            raise SystemExit(f"error: {gamedir.EXE_NAME} not found in {p}")
        return p
    found = gamedir.find_installs()
    if not found:
        raise SystemExit("error: could not find the game; pass --game-dir \"<...>/steamapps/common/Mafia Definitive Edition\"")
    if len(found) > 1:
        raise SystemExit("error: several installs found, pick one with --game-dir:\n  " + "\n  ".join(map(str, found)))
    return found[0]


def _build_settings(args) -> Settings:
    s: Settings = preset(args.preset) if args.preset else Settings()
    if args.config:
        s = load_ini(args.config, base=s)
    for item in args.set or []:
        if "=" not in item or "." not in item.split("=", 1)[0]:
            raise SystemExit(f"error: --set expects section.key=value, got {item!r}")
        lhs, value = item.split("=", 1)
        section, key = lhs.strip().split(".", 1)
        set_value(s, section, key, value)
    return s


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="mde-unlocker",
                                 description="Draw distance / detail unlocker for Mafia: Definitive Edition")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = ap.add_subparsers(dest="cmd")

    sub.add_parser("detect", help="list detected game installs")
    for name in ("status", "restore"):
        p = sub.add_parser(name, help=f"{name} the game folder")
        p.add_argument("--game-dir")

    p = sub.add_parser("apply", help="apply a preset and/or settings file")
    p.add_argument("--game-dir")
    p.add_argument("--preset", choices=list(PRESETS))
    p.add_argument("--config", help="INI settings file (overrides --preset unless it sets its own)")
    p.add_argument("--set", action="append", metavar="SECTION.KEY=VALUE", help="override one value; repeatable")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("write-config", help="write an editable settings file")
    p.add_argument("path")
    p.add_argument("--preset", choices=list(PRESETS), default="ultra")

    sub.add_parser("presets", help="describe the built-in presets")
    sub.add_parser("gui", help="open the settings panel")

    args = ap.parse_args(argv)
    try:
        if args.cmd in (None, "gui"):
            from .gui import run
            return run()
        if args.cmd == "detect":
            found = gamedir.find_installs()
            print("\n".join(map(str, found)) if found else "no installs found")
        elif args.cmd == "presets":
            for name, (desc, _) in PRESETS.items():
                print(f"{name:9s} {desc}")
        elif args.cmd == "status":
            print("\n".join(core.status(_resolve_game_dir(args.game_dir))))
        elif args.cmd == "restore":
            print("\n".join(core.restore_all(_resolve_game_dir(args.game_dir))))
        elif args.cmd == "write-config":
            Path(args.path).write_text(to_ini(preset(args.preset), header=f"based on preset '{args.preset}'"),
                                       encoding="utf-8")
            print(f"wrote {args.path}")
        elif args.cmd == "apply":
            if not (args.preset or args.config or args.set):
                raise SystemExit("error: give --preset, --config and/or --set")
            gd = _resolve_game_dir(args.game_dir)
            print("\n".join(core.apply_all(gd, _build_settings(args), dry_run=args.dry_run)))
    except (PatchError, XmlEditError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0
