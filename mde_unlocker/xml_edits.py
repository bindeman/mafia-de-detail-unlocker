"""Targeted value edits in the game's own XML config files.

Edits are always applied to the file as it was before this tool first touched it
(kept as `<file>.mdeu-original`), so re-applying is idempotent and restore is exact.
Line endings and every untouched byte are preserved.
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .settings import LightingSettings, MemorySettings, TrafficSettings

GAME_CONSTANTS = Path("edit") / "config" / "game_constants.xml"
MEMORY_MAP = Path("sds_retail") / "memory_map.xml"
BACKUP_SUFFIX = ".mdeu-original"
MIB = 1024 * 1024

MEMORY_QUOTAS: Dict[str, str] = {
    "city_geometry_mb": "CityStreaming",
    "city_textures_mb": "CityStreaming-Textures",
    "pedestrian_models_mb": "TrafficHuman",
    "vehicle_models_mb": "TrafficVehicle",
    "traffic_demand_mb": "TrafficDemand",
}

TRAFFIC_CONSTANTS: Dict[str, Tuple[str, ...]] = {
    "max_cars": ("MaxCarElements", "MaxTranslocatedCarElements"),
    "max_parked_cars": ("MaxParkedCarElements",),
    "max_pedestrians": ("MaxHumanElements",),
    "max_cars_low": ("MaxCarElementsLow", "MaxTranslocatedCarElementsLow"),
    "max_parked_cars_low": ("MaxParkedCarElementsLow",),
    "max_pedestrians_low": ("MaxHumanElementsLow",),
    "car_spawn_range_m": ("VehicleSpawnRange",),
    "car_spawn_create_m": ("VehicleSpawnCreateOffset",),
    "car_spawn_remove_m": ("VehicleSpawnRemoveOffset",),
    "ped_spawn_range_m": ("HumanSpawnRange",),
    "ped_spawn_create_m": ("HumanSpawnCreateOffset",),
    "ped_spawn_remove_m": ("HumanSpawnRemoveOffset",),
}

# Render modes the game drops to while driving / in heavy sections. Full-quality values
# are those of the "RenderFull" group: GIMode 2 (full GI), WetSurfaces 0 (default).
FAST_RENDER_GROUPS = ("RenderFast", "RenderFastInCar")


class XmlEditError(Exception):
    pass


def _constant_re(name: str) -> "re.Pattern[str]":
    return re.compile(r'(<constant\s+name="%s"(?:\s+type="[^"]*")?\s*>)([^<]*)(</constant>)' % re.escape(name))


def _set_constant(text: str, name: str, value: str, scope: Optional[Tuple[int, int]] = None) -> str:
    start, end = scope if scope else (0, len(text))
    region = text[start:end]
    new_region, n = _constant_re(name).subn(lambda m: m.group(1) + value + m.group(3), region)
    if n != 1:
        raise XmlEditError(f"expected exactly one <constant name=\"{name}\">, found {n}")
    return text[:start] + new_region + text[end:]


def _group_span(text: str, group: str) -> Tuple[int, int]:
    m = re.search(r'<group\s+name="%s"\s*>(.*?)</group>' % re.escape(group), text, re.S)
    if not m:
        raise XmlEditError(f'group "{group}" not found')
    return m.start(1), m.end(1)


def _num(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else f"{v:g}"


def edit_constants(text: str, traffic: TrafficSettings, lighting: LightingSettings) -> str:
    for key, names in TRAFFIC_CONSTANTS.items():
        v = getattr(traffic, key)
        if v is None:
            continue
        for name in names:
            text = _set_constant(text, name, _num(v))
    if lighting.full_quality_lighting_while_driving:
        for group in FAST_RENDER_GROUPS:
            text = _set_constant(text, "GIMode", "2", _group_span(text, group))
            text = _set_constant(text, "WetSurfaces", "0", _group_span(text, group))
    return text


def edit_memory_map(text: str, memory: MemorySettings) -> str:
    if memory.available_memory_mb is not None:
        text, n = re.subn(r'(<AvailableMemory\s+Value=")(\d+)(")',
                          lambda m: m.group(1) + str(memory.available_memory_mb * MIB) + m.group(3), text)
        if n != 1:
            raise XmlEditError("AvailableMemory not found")

    def scenario(m: "re.Match[str]") -> str:
        body = m.group(2)
        for key, quota in MEMORY_QUOTAS.items():
            v = getattr(memory, key)
            if v is None:
                continue
            want = v * MIB
            body = re.sub(r'(<Quota\s+Id="%s"\s+Value=")(\d+)(")' % re.escape(quota),
                          lambda q: q.group(1) + str(max(int(q.group(2)), want)) + q.group(3), body)
        return m.group(1) + body + m.group(3)

    text, n = re.subn(r'(<Scenario\s+Id="[^"]+"\s*>)(.*?)(</Scenario>)', scenario, text, flags=re.S)
    if n == 0 and not memory.is_vanilla():
        raise XmlEditError("no <Scenario> blocks found")
    return text


def _read(path: Path) -> str:
    return path.read_bytes().decode("utf-8")


def _write(path: Path, text: str) -> None:
    path.write_bytes(text.encode("utf-8"))


def _apply_file(game_dir: Path, rel: Path, editor, untouched: bool, dry_run: bool) -> str:
    path = Path(game_dir) / rel
    backup = path.with_name(path.name + BACKUP_SUFFIX)
    if not path.is_file():
        raise XmlEditError(f"{rel} not found")
    if untouched:
        if backup.is_file():
            if not dry_run:
                shutil.copy2(backup, path)
            return f"restored {rel}"
        return f"{rel}: no changes"
    base = _read(backup) if backup.is_file() else _read(path)
    new = editor(base)
    if dry_run:
        return f"[dry run] would update {rel}"
    if not backup.is_file():
        shutil.copy2(path, backup)
    _write(path, new)
    return f"updated {rel}"


def apply(game_dir: Path, memory: MemorySettings, traffic: TrafficSettings,
          lighting: LightingSettings, dry_run: bool = False) -> List[str]:
    return [
        _apply_file(game_dir, MEMORY_MAP, lambda t: edit_memory_map(t, memory), memory.is_vanilla(), dry_run),
        _apply_file(game_dir, GAME_CONSTANTS, lambda t: edit_constants(t, traffic, lighting),
                    traffic.is_vanilla() and lighting.is_vanilla(), dry_run),
    ]


def restore(game_dir: Path) -> List[str]:
    out = []
    for rel in (MEMORY_MAP, GAME_CONSTANTS):
        path = Path(game_dir) / rel
        backup = path.with_name(path.name + BACKUP_SUFFIX)
        if backup.is_file():
            shutil.copy2(backup, path)
            out.append(f"restored {rel}")
        else:
            out.append(f"{rel}: nothing to restore")
    return out


def read_values(game_dir: Path) -> Dict[str, str]:
    """Current values of everything this tool can change in the XML files."""
    vals: Dict[str, str] = {}
    mm = Path(game_dir) / MEMORY_MAP
    if mm.is_file():
        t = _read(mm)
        m = re.search(r'<AvailableMemory\s+Value="(\d+)"', t)
        if m:
            vals["memory.available_memory_mb"] = str(int(m.group(1)) // MIB)
        cr = re.search(r'<Scenario\s+Id="CITY_ROAMING"\s*>(.*?)</Scenario>', t, re.S)
        if cr:
            for key, quota in MEMORY_QUOTAS.items():
                q = re.search(r'<Quota\s+Id="%s"\s+Value="(\d+)"' % re.escape(quota), cr.group(1))
                if q:
                    vals[f"memory.{key}"] = str(int(q.group(1)) // MIB)
    gc = Path(game_dir) / GAME_CONSTANTS
    if gc.is_file():
        t = _read(gc)
        for key, names in TRAFFIC_CONSTANTS.items():
            m = _constant_re(names[0]).search(t)
            if m:
                vals[f"traffic.{key}"] = m.group(2).strip()
        try:
            s, e = _group_span(t, "RenderFastInCar")
            m = _constant_re("GIMode").search(t[s:e])
            vals["lighting.full_quality_lighting_while_driving"] = str(bool(m and m.group(2).strip() == "2")).lower()
        except XmlEditError:
            pass
    return vals
