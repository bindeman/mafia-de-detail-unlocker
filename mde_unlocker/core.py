"""High-level operations shared by the CLI and the GUI."""
from __future__ import annotations

from dataclasses import fields
from pathlib import Path
from typing import List

from . import exe_patch, xml_edits
from .settings import Settings, validate


def apply_all(game_dir: Path, settings: Settings, dry_run: bool = False) -> List[str]:
    errors = validate(settings)
    if errors:
        raise ValueError("invalid settings:\n  " + "\n  ".join(errors))
    log = [exe_patch.apply(game_dir, settings.exe, dry_run=dry_run)]
    log += xml_edits.apply(game_dir, settings.memory, settings.traffic, settings.lighting, dry_run=dry_run)
    return log


def restore_all(game_dir: Path) -> List[str]:
    return [exe_patch.restore(game_dir)] + xml_edits.restore(game_dir)


def status(game_dir: Path) -> List[str]:
    info = exe_patch.inspect(game_dir)
    lines = [f"game folder: {game_dir}", f"executable:  {info.state}" + (f" ({info.build})" if info.build else "")]
    if info.current is not None:
        for f in fields(info.current):
            lines.append(f"  exe.{f.name} = {getattr(info.current, f.name)}")
    elif info.state == "unsupported":
        lines.append("  (unsupported build - Steam 'Verify integrity of game files' restores the original)")
    for k, v in xml_edits.read_values(game_dir).items():
        lines.append(f"  {k} = {v}")
    return lines
