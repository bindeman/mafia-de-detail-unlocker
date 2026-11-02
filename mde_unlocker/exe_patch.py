"""Byte patches for mafiadefinitiveedition.exe.

Every patch site lists the exact original bytes. A patched exe is always rebuilt
from the original bytes, so applying is idempotent and any site can be set back to
vanilla. Supported build is identified by SHA-256; nothing is written to an exe that
does not match a known build (directly, or after un-patching our own sites).
"""
from __future__ import annotations

import hashlib
import os
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .settings import ExeSettings

EXE_NAME = "mafiadefinitiveedition.exe"
BACKUP_SUFFIX = ".mdeu-original"
LEGACY_BACKUP_SUFFIXES = (".original",)

# sha256 -> description of supported original executables
SUPPORTED_BUILDS: Dict[str, str] = {
    "34b06c6c11326e51001ef2fd82933c7f200acad27edbfcc0c159a7051978675e":
        "Steam, build 16502642 (exe linked 2021-05-05)",
}


def f32(x: float) -> bytes:
    return struct.pack("<f", float(x))


def unf32(b: bytes) -> float:
    return struct.unpack("<f", b)[0]


@dataclass(frozen=True)
class FloatDefault:
    """`mov dword ptr [rsi+disp32], imm32` writing a float default; imm32 at +6."""

    key: str
    offset: int          # file offset of the instruction
    original: bytes      # 10 original instruction bytes

    @property
    def prefix(self) -> bytes:
        return self.original[:6]


# Defaults written by the render-settings constructor (VA 0x1439457xx-0x143945axx).
FLOAT_DEFAULTS: Tuple[FloatDefault, ...] = (
    FloatDefault("lod_scale", 0x3944E53, bytes.fromhex("c7865c6a04000000803f")),             # +0x46a5c
    FloatDefault("sun_shadow_distance_scale", 0x3944E49, bytes.fromhex("c786586a04000000803f")),  # +0x46a58
    FloatDefault("light_range_scale", 0x394500C, bytes.fromhex("c786286b04000000803f")),     # +0x46b28
    FloatDefault("light_shadow_range_scale", 0x3945016, bytes.fromhex("c7862c6b04000000803f")),  # +0x46b2c
)

# Streaming-quality setter (VA 0x14221a7c9): `mov ecx,edx; call qualityMul; movss xmm3,[1.0]`
# replaced by `mov eax,imm32; movd xmm0,eax; movaps xmm3,xmm0; nop3` (15 bytes).
STREAM_SETTER_OFFSET = 0x2219DC9
STREAM_SETTER_ORIGINAL = bytes.fromhex("8bcae800a56d01f30f101daca19002")


def stream_setter_patch(mult: float) -> bytes:
    return b"\xb8" + f32(mult) + bytes.fromhex("660f6ec0") + bytes.fromhex("0f28d8") + bytes.fromhex("0f1f00")


# Four streaming distance multiplier globals in .data (VA 0x145b015d0..dc), initial 1.0.
STREAM_GLOBALS_OFFSET = 0x5B001D0
STREAM_GLOBALS_ORIGINAL = f32(1.0) * 4

# Half-resolution reflections flag (+0x46a48) is always 1 in retail. Readers patched so
# the flag reads as off: two `cmp byte [reg+0x46a48],0` -> `,1`, and the buffer-size
# read `movzx eax,byte [rsi+0x46a48]` -> `xor eax,eax; nop5`.
REFLECTION_SITES: Tuple[Tuple[int, bytes, bytes], ...] = (
    (0x39F3AA9, bytes.fromhex("80b9486a040000"), bytes.fromhex("80b9486a040001")),
    (0x39F6A7D, bytes.fromhex("80be486a040000"), bytes.fromhex("80be486a040001")),
    (0x3A148C8, bytes.fromhex("0fb686486a0400"), bytes.fromhex("31c00f1f440000")),
)


class PatchError(Exception):
    pass


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sites_layout_ok(data: bytes) -> List[str]:
    """Check the non-variable bytes of every site. Returns a list of problems."""
    problems = []
    for fd in FLOAT_DEFAULTS:
        if data[fd.offset:fd.offset + 6] != fd.prefix:
            problems.append(f"{fd.key}: unexpected instruction at {fd.offset:#x}")
    s = data[STREAM_SETTER_OFFSET:STREAM_SETTER_OFFSET + 15]
    if s != STREAM_SETTER_ORIGINAL and not (s[:1] == b"\xb8" and s[5:] == stream_setter_patch(1.0)[5:]):
        problems.append(f"streaming setter: unexpected bytes at {STREAM_SETTER_OFFSET:#x}")
    for off, orig, patched in REFLECTION_SITES:
        if data[off:off + len(orig)] not in (orig, patched):
            problems.append(f"reflections: unexpected bytes at {off:#x}")
    return problems


def unpatch(data: bytes) -> bytes:
    """Return data with every known site set back to its original bytes."""
    out = bytearray(data)
    for fd in FLOAT_DEFAULTS:
        out[fd.offset:fd.offset + 10] = fd.original
    out[STREAM_SETTER_OFFSET:STREAM_SETTER_OFFSET + 15] = STREAM_SETTER_ORIGINAL
    out[STREAM_GLOBALS_OFFSET:STREAM_GLOBALS_OFFSET + 16] = STREAM_GLOBALS_ORIGINAL
    for off, orig, _ in REFLECTION_SITES:
        out[off:off + len(orig)] = orig
    return bytes(out)


def build(original: bytes, s: ExeSettings) -> bytes:
    """Apply settings to pristine original bytes."""
    problems = _sites_layout_ok(original)
    if problems:
        raise PatchError("; ".join(problems))
    out = bytearray(unpatch(original))
    for fd in FLOAT_DEFAULTS:
        out[fd.offset + 6:fd.offset + 10] = f32(getattr(s, fd.key))
    if s.streaming_multiplier > 0:
        out[STREAM_SETTER_OFFSET:STREAM_SETTER_OFFSET + 15] = stream_setter_patch(s.streaming_multiplier)
        out[STREAM_GLOBALS_OFFSET:STREAM_GLOBALS_OFFSET + 16] = f32(s.streaming_multiplier) * 4
    if s.full_res_reflections:
        for off, _, patched in REFLECTION_SITES:
            out[off:off + len(patched)] = patched
    return bytes(out)


def read(data: bytes) -> ExeSettings:
    """Read the currently patched values from an exe image."""
    problems = _sites_layout_ok(data)
    if problems:
        raise PatchError("; ".join(problems))
    s = ExeSettings()
    for fd in FLOAT_DEFAULTS:
        setattr(s, fd.key, round(unf32(data[fd.offset + 6:fd.offset + 10]), 4))
    setter = data[STREAM_SETTER_OFFSET:STREAM_SETTER_OFFSET + 15]
    if setter != STREAM_SETTER_ORIGINAL:
        s.streaming_multiplier = round(unf32(setter[1:5]), 4)
    s.full_res_reflections = all(data[o:o + len(p)] == p for o, _, p in REFLECTION_SITES)
    return s


@dataclass
class ExeInfo:
    path: Path
    state: str                 # "original" | "patched" | "unsupported"
    build: Optional[str]
    original: Optional[bytes]  # pristine bytes when recoverable
    current: Optional[ExeSettings]


def inspect(game_dir: Path) -> ExeInfo:
    exe = Path(game_dir) / EXE_NAME
    if not exe.is_file():
        raise PatchError(f"{EXE_NAME} not found in {game_dir}")
    data = exe.read_bytes()
    digest = sha256(data)
    if digest in SUPPORTED_BUILDS:
        return ExeInfo(exe, "original", SUPPORTED_BUILDS[digest], data, ExeSettings())
    if not _sites_layout_ok(data):
        restored = unpatch(data)
        rdigest = sha256(restored)
        if rdigest in SUPPORTED_BUILDS:
            return ExeInfo(exe, "patched", SUPPORTED_BUILDS[rdigest], restored, read(data))
    for suffix in (BACKUP_SUFFIX,) + LEGACY_BACKUP_SUFFIXES:
        bak = exe.with_name(exe.name + suffix)
        if bak.is_file():
            bdata = bak.read_bytes()
            if sha256(bdata) in SUPPORTED_BUILDS:
                return ExeInfo(exe, "patched", SUPPORTED_BUILDS[sha256(bdata)], bdata, None)
    return ExeInfo(exe, "unsupported", None, None, None)


def _atomic_write(path: Path, data: bytes) -> None:
    tmp = path.with_name(path.name + ".mdeu-tmp")
    with open(tmp, "wb") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    try:
        os.replace(tmp, path)
    except PermissionError:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise PatchError(f"could not write {path.name} - close the game and try again") from None


def apply(game_dir: Path, s: ExeSettings, dry_run: bool = False) -> str:
    info = inspect(game_dir)
    if info.state == "unsupported" or info.original is None:
        raise PatchError(
            "this mafiadefinitiveedition.exe is not a supported build. Use Steam's "
            "'Verify integrity of game files' to restore it, then try again. Supported: "
            + ", ".join(SUPPORTED_BUILDS.values()))
    new = build(info.original, s)
    if dry_run:
        return f"[dry run] would write {info.path.name} ({info.build})"
    backup = info.path.with_name(info.path.name + BACKUP_SUFFIX)
    if not backup.exists():
        _atomic_write(backup, info.original)
    if sha256(new) == sha256(info.path.read_bytes()):
        return f"{info.path.name} already up to date"
    _atomic_write(info.path, new)
    return f"patched {info.path.name} ({info.build})"


def restore(game_dir: Path) -> str:
    info = inspect(game_dir)
    if info.state == "original":
        return f"{info.path.name} is already original"
    if info.original is None:
        raise PatchError("no original copy available - use Steam's 'Verify integrity of game files'")
    _atomic_write(info.path, info.original)
    return f"restored original {info.path.name}"
