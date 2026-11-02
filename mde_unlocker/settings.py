"""User-facing settings, presets, and INI (text file) load/save."""
from __future__ import annotations

import configparser
from dataclasses import dataclass, field, fields, replace
from typing import Dict, List, Optional, Tuple


@dataclass
class ExeSettings:
    """Values patched into mafiadefinitiveedition.exe. 1.0 / 0 / False = vanilla."""

    lod_scale: float = 1.0
    streaming_multiplier: float = 0.0  # 0 = vanilla (game picks 1.0-1.2 by quality)
    sun_shadow_distance_scale: float = 1.0
    light_range_scale: float = 1.0
    light_shadow_range_scale: float = 1.0
    full_res_reflections: bool = False

    def is_vanilla(self) -> bool:
        return self == ExeSettings()


@dataclass
class MemorySettings:
    """Streaming memory budgets in memory_map.xml, in MB. None = leave unchanged."""

    available_memory_mb: Optional[int] = None
    city_geometry_mb: Optional[int] = None
    city_textures_mb: Optional[int] = None
    pedestrian_models_mb: Optional[int] = None
    vehicle_models_mb: Optional[int] = None
    traffic_demand_mb: Optional[int] = None

    def is_vanilla(self) -> bool:
        return self == MemorySettings()


@dataclass
class TrafficSettings:
    """Traffic constants in edit/config/game_constants.xml. None = leave unchanged."""

    max_cars: Optional[int] = None
    max_parked_cars: Optional[int] = None
    max_pedestrians: Optional[int] = None
    max_cars_low: Optional[int] = None
    max_parked_cars_low: Optional[int] = None
    max_pedestrians_low: Optional[int] = None
    car_spawn_range_m: Optional[float] = None
    car_spawn_create_m: Optional[float] = None
    car_spawn_remove_m: Optional[float] = None
    ped_spawn_range_m: Optional[float] = None
    ped_spawn_create_m: Optional[float] = None
    ped_spawn_remove_m: Optional[float] = None

    def is_vanilla(self) -> bool:
        return self == TrafficSettings()


@dataclass
class LightingSettings:
    """Render-mode constants in edit/config/game_constants.xml."""

    full_quality_lighting_while_driving: bool = False

    def is_vanilla(self) -> bool:
        return self == LightingSettings()


@dataclass
class Settings:
    exe: ExeSettings = field(default_factory=ExeSettings)
    memory: MemorySettings = field(default_factory=MemorySettings)
    traffic: TrafficSettings = field(default_factory=TrafficSettings)
    lighting: LightingSettings = field(default_factory=LightingSettings)


SECTIONS = ("exe", "memory", "traffic", "lighting")

# Allowed ranges for validation: (min, max)
LIMITS: Dict[str, Tuple[float, float]] = {
    "lod_scale": (0.1, 32.0),
    "streaming_multiplier": (0.0, 32.0),
    "sun_shadow_distance_scale": (0.1, 32.0),
    "light_range_scale": (0.1, 32.0),
    "light_shadow_range_scale": (0.1, 32.0),
}
MEMORY_MAX_MB = 1_048_576  # 1 TB; values are parsed as 64-bit by the game
TRAFFIC_COUNT_MAX = 5000
TRAFFIC_DISTANCE_MAX = 5000.0

DESCRIPTIONS: Dict[str, str] = {
    "lod_scale": "Distance multiplier for switching objects to lower-detail models. Vanilla 1.0.",
    "streaming_multiplier": "Multiplies how far full/medium-detail city blocks and textures are streamed in. "
    "0 = vanilla (1.0-1.2 depending on quality setting). Values above 8 have been seen to stop "
    "traffic cars from spawning.",
    "sun_shadow_distance_scale": "Sun shadow distance multiplier. Higher reaches farther but softens near shadows. Vanilla 1.0.",
    "light_range_scale": "How far away lights (street lamps, windows) stay on. Vanilla 1.0.",
    "light_shadow_range_scale": "How far away lights still cast shadows. Expensive. Vanilla 1.0.",
    "full_res_reflections": "Render screen-space reflections at full instead of half resolution.",
    "available_memory_mb": "Total streaming memory the game assumes it has (vanilla ~2845).",
    "city_geometry_mb": "City geometry streaming budget (vanilla 1000). Whole city at all detail levels is ~6500.",
    "city_textures_mb": "City texture streaming budget (vanilla 514).",
    "pedestrian_models_mb": "Pedestrian model budget (vanilla 400).",
    "vehicle_models_mb": "Traffic vehicle model budget (vanilla 160).",
    "traffic_demand_mb": "Traffic demand budget (vanilla 50).",
    "max_cars": "Max moving traffic cars (vanilla 40). Also sets relocated-car limit.",
    "max_parked_cars": "Max parked cars (vanilla 50).",
    "max_pedestrians": "Max pedestrians (vanilla 150).",
    "max_cars_low": "Max moving cars in the game's 'low' traffic mode (vanilla 20).",
    "max_parked_cars_low": "Max parked cars in 'low' mode (vanilla 20).",
    "max_pedestrians_low": "Max pedestrians in 'low' mode (vanilla 20).",
    "car_spawn_range_m": "Radius kept populated with cars (vanilla 110).",
    "car_spawn_create_m": "Distance at which new cars are created (vanilla 80).",
    "car_spawn_remove_m": "Distance at which cars are removed (vanilla 110).",
    "ped_spawn_range_m": "Radius kept populated with pedestrians (vanilla 70).",
    "ped_spawn_create_m": "Distance at which new pedestrians are created (vanilla 50).",
    "ped_spawn_remove_m": "Distance at which pedestrians are removed (vanilla 60).",
    "full_quality_lighting_while_driving": "Keep full global illumination and wet-surface quality while "
    "driving and in heavy mission sections (vanilla drops to a faster mode).",
}


def _known_working_traffic() -> TrafficSettings:
    """Traffic values confirmed to spawn cars normally with streaming <= 8."""
    return TrafficSettings(
        max_cars=80, max_parked_cars=80, max_pedestrians=300,
        max_cars_low=40, max_parked_cars_low=40, max_pedestrians_low=40,
        car_spawn_range_m=220, car_spawn_create_m=160, car_spawn_remove_m=220,
        ped_spawn_range_m=140, ped_spawn_create_m=100, ped_spawn_remove_m=110,
    )


PRESETS: Dict[str, Tuple[str, Settings]] = {
    "vanilla": ("Original game behaviour (restores everything).", Settings()),
    "enhanced": (
        "Noticeably farther detail with a modest performance cost.",
        Settings(
            exe=ExeSettings(lod_scale=2.0, streaming_multiplier=2.0, sun_shadow_distance_scale=1.5,
                            light_range_scale=2.0, light_shadow_range_scale=2.0, full_res_reflections=True),
            memory=MemorySettings(available_memory_mb=8000, city_geometry_mb=2000, city_textures_mb=2000,
                                  pedestrian_models_mb=800, vehicle_models_mb=400, traffic_demand_mb=100),
            traffic=_known_working_traffic(),
            lighting=LightingSettings(full_quality_lighting_while_driving=True),
        ),
    ),
    "ultra": (
        "Tested on an M5 Ultra (CrossOver): full detail to ~600 m. Needs ~16+ GB RAM/VRAM headroom.",
        Settings(
            exe=ExeSettings(lod_scale=5.0, streaming_multiplier=8.0, sun_shadow_distance_scale=3.0,
                            light_range_scale=4.0, light_shadow_range_scale=4.0, full_res_reflections=True),
            memory=MemorySettings(available_memory_mb=64000, city_geometry_mb=8000, city_textures_mb=20000,
                                  pedestrian_models_mb=2000, vehicle_models_mb=1000, traffic_demand_mb=500),
            traffic=_known_working_traffic(),
            lighting=LightingSettings(full_quality_lighting_while_driving=True),
        ),
    ),
    "extreme": (
        "Experimental. Very high-end machines only. Streaming kept at 8 because higher values stop traffic.",
        Settings(
            exe=ExeSettings(lod_scale=16.0, streaming_multiplier=8.0, sun_shadow_distance_scale=4.0,
                            light_range_scale=8.0, light_shadow_range_scale=8.0, full_res_reflections=True),
            memory=MemorySettings(available_memory_mb=64000, city_geometry_mb=8000, city_textures_mb=20000,
                                  pedestrian_models_mb=2000, vehicle_models_mb=1000, traffic_demand_mb=500),
            traffic=_known_working_traffic(),
            lighting=LightingSettings(full_quality_lighting_while_driving=True),
        ),
    ),
}


def preset(name: str) -> Settings:
    try:
        _, s = PRESETS[name]
    except KeyError:
        raise ValueError(f"unknown preset {name!r}; choose from {', '.join(PRESETS)}") from None
    return Settings(exe=replace(s.exe), memory=replace(s.memory),
                    traffic=replace(s.traffic), lighting=replace(s.lighting))


# ---------------------------------------------------------------- parsing

def _field_type(obj, name: str):
    for f in fields(obj):
        if f.name == name:
            return f.type
    return None


def _parse_value(raw: str, ftype: str, key: str):
    raw = raw.strip()
    optional = "Optional" in ftype
    if raw == "":
        if optional:
            return None
        raise ValueError(f"{key}: a value is required")
    if "bool" in ftype:
        low = raw.lower()
        if low in ("1", "true", "yes", "on"):
            return True
        if low in ("0", "false", "no", "off"):
            return False
        raise ValueError(f"{key}: expected true/false, got {raw!r}")
    try:
        if "int" in ftype:
            return int(float(raw))
        return float(raw)
    except ValueError:
        raise ValueError(f"{key}: expected a number, got {raw!r}") from None


def set_value(settings: Settings, section: str, key: str, raw: str) -> None:
    if section not in SECTIONS:
        raise ValueError(f"unknown section [{section}]")
    obj = getattr(settings, section)
    ftype = _field_type(obj, key)
    if ftype is None:
        raise ValueError(f"unknown setting {section}.{key}")
    setattr(obj, key, _parse_value(raw, str(ftype), f"{section}.{key}"))


def validate(settings: Settings) -> List[str]:
    errors = []
    for key, (lo, hi) in LIMITS.items():
        v = getattr(settings.exe, key)
        if key == "streaming_multiplier" and v == 0:
            continue
        if not (lo <= v <= hi):
            errors.append(f"exe.{key} = {v} is outside {lo}..{hi}")
    if 0 < settings.exe.streaming_multiplier < 1:
        errors.append("exe.streaming_multiplier must be 0 (vanilla) or at least 1")
    for f in fields(settings.memory):
        v = getattr(settings.memory, f.name)
        if v is not None and not (1 <= v <= MEMORY_MAX_MB):
            errors.append(f"memory.{f.name} = {v} is outside 1..{MEMORY_MAX_MB}")
    for f in fields(settings.traffic):
        v = getattr(settings.traffic, f.name)
        if v is None:
            continue
        hi = TRAFFIC_DISTANCE_MAX if f.name.endswith("_m") else TRAFFIC_COUNT_MAX
        if not (0 < v <= hi):
            errors.append(f"traffic.{f.name} = {v} is outside 1..{hi:g}")
    return errors


def load_ini(path: str, base: Optional[Settings] = None) -> Settings:
    """Load an INI file on top of `base` (or of `[general] preset = ...` if the file sets one)."""
    cp = configparser.ConfigParser(interpolation=None, inline_comment_prefixes=(";", "#"))
    with open(path, encoding="utf-8") as fh:
        cp.read_file(fh)
    if cp.has_option("general", "preset"):
        base = preset(cp.get("general", "preset").strip())
    elif base is None:
        base = Settings()
    for section in cp.sections():
        if section == "general":
            continue
        for key, raw in cp.items(section):
            set_value(base, section, key, raw)
    return base


def _fmt(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)


def to_ini(settings: Settings, header: str = "") -> str:
    lines = [
        "; Mafia: Definitive Edition - Detail Unlocker settings",
        "; Edit values, save, then run:  mde-unlocker apply --config <this file>",
        "; Leave a value blank to keep the game's current value (memory/traffic only).",
    ]
    if header:
        lines.append(f"; {header}")
    lines.append("")
    for section in SECTIONS:
        lines.append(f"[{section}]")
        obj = getattr(settings, section)
        for f in fields(obj):
            desc = DESCRIPTIONS.get(f.name)
            if desc:
                lines.append(f"; {desc}")
            lines.append(f"{f.name} = {_fmt(getattr(obj, f.name))}")
        lines.append("")
    return "\n".join(lines)
