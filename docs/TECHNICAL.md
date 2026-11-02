# Technical notes

All addresses are for the supported Steam build: `mafiadefinitiveedition.exe`, SHA-256
`34b06c6c…675e`, x64 PE, ImageBase `0x140000000`. Its `.text` section maps VA `0x140001000` to file
offset `0x600`, so **file offset = VA − 0x140000A00** for code. Its `.data` section maps VA
`0x145A92000` to file offset `0x5A90C00`.

The engine (Hangar 13's in-house engine, the Mafia III lineage) keeps a large render-settings object
whose constructor writes every default as `mov dword ptr [rsi+disp32], imm32`. The developers' debug
menu (`C_Renderer2::C_DebugSwitch*`, four-letter codes) registers pointers to the same fields, and
that is how each field was identified.

## Executable patch sites

| Setting | Field | Instruction VA | File offset | Original bytes | Patch |
|---|---|---|---|---|---|
| LOD distance scale | `+0x46a5c` | `0x143945853` | `0x3944E53` | `c7865c6a0400 0000803f` (1.0) | imm32 → value |
| Sun shadow distance scale | `+0x46a58` | `0x143945849` | `0x3944E49` | `c786586a0400 0000803f` | imm32 → value |
| Light off-range scale | `+0x46b28` | `0x143945A0C` | `0x394500C` | `c786286b0400 0000803f` | imm32 → value |
| Light shadow off-range scale | `+0x46b2c` | `0x143945A16` | `0x3945016` | `c7862c6b0400 0000803f` | imm32 → value |

Debug labels for finding these in another build: `"LOD distance scale (0.1 - 2.0) += 0.1"` (key
`LSCP`), `"Inc sun shadow distance scale"`, `"Inc light off-range scale"` (`LDUP`), and
`"Inc light shadow off-range scale"` (`LSUP`). Each registration does `lea r8, [rbx+field]` next to
the label `lea`.

The LOD scale is read at `0x143a13ca7` (`movss xmm6, [rsi+0x46a5c]`) and multiplied by a quality
factor at `+0x4b3c0`. The renderer doesn't clamp it. The 0.1–2.0 range exists only in the debug menu.

### Streaming distance multiplier

City blocks exist as `_lod0/_lod1/_lod2` SDS files. The streaming priority method (vtable slot 4 of
the priority-contributor class, `0x14370e8b0`) reads each block's own distances at `[block+0x104]` and
`[block+0x108]`. Only when those are negative does it fall back to the contributor defaults
(75 / 400 / 750 m, set at `0x143710620`, which is why patching those defaults has no visible effect).
Both values are then multiplied by the global at VA `0x145b015d4`.

Four globals (`0x145b015d0/d4/d8/dc`) are written by a setter at `0x14221a7c0` from
`qualityMul()` (`0x1438f4cd0`, which returns 1.0 / 1.1 / 1.2 for quality 0 / 1 / 2). `d8 × 25.0` is
compared with what looks like player speed (full detail is skipped above about 90 km/h).

Patch (15 bytes at VA `0x14221a7c9`, file `0x2219DC9`):

```
original  8b ca              mov ecx, edx
          e8 00 a5 6d 01     call qualityMul
          f3 0f 10 1d ...    movss xmm3, [1.0f]
patched   b8 <f32>           mov eax, value
          66 0f 6e c0        movd xmm0, eax
          0f 28 d8           movaps xmm3, xmm0
          0f 1f 00           nop
```

The four `.data` globals (file `0x5B001D0`, 16 bytes, original `1.0f × 4`) are also set to the value,
in case the setter isn't called.

### Full-resolution reflections

The flag `+0x46a48` ("Half-res reflections (with upscale)") is set to 1 by the constructor and never
changed outside the debug menu. Its readers are patched so it reads as off:

| VA | File offset | Original | Patched |
|---|---|---|---|
| `0x1439f44a9` | `0x39F3AA9` | `80 b9 48 6a 04 00 00` (`cmp byte [rcx+0x46a48],0`) | last byte `01` |
| `0x1439f747d` | `0x39F6A7D` | `80 be 48 6a 04 00 00` | last byte `01` |
| `0x143a152c8` | `0x3A148C8` | `0f b6 86 48 6a 04 00` (`movzx eax, flag`, halves buffer size) | `31 c0 0f 1f 44 00 00` (`xor eax,eax; nop5`) |

## Config files

- `sds_retail/memory_map.xml` is read at startup (`/sds/memory_map.xml`). `AvailableMemory` and
  `Quota` values are parsed with `istream >> unsigned __int64` (loader around `0x143cc5700`), so
  multi-GB values are fine. The whole city at all three detail levels is about 6.3 GB of geometry and
  about 18 GB of other (mostly texture) data.
- `edit/config/game_constants.xml` is loaded from the loose `/edit` overlay. The `Traffic` group holds
  counts and spawn ranges. `RenderFast` and `RenderFastInCar` hold the reduced GI and wet-surface
  modes used while driving.

## Not done yet / ideas

- Shadow-map resolution: atlas tiers are built at `0x1439ac420` from a base size
  (`0x143bccdf0(0x100)`) times 1/2/4/8/16. Sun cascade resolution hasn't been located.
- The traffic starvation at streaming > 8×: one option is raising the priority of car-model SDS lines.
