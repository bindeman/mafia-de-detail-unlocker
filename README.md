# Mafia: Definitive Edition – Detail Unlocker

An **unofficial**, open-source tool that removes the 2020-console-era limits on draw distance and
detail in *Mafia: Definitive Edition* on PC. You pick values in a small settings panel or a plain
text file, and the tool patches your own copy of the game.

- Full-detail buildings far beyond the vanilla ~75 m
- Farther LOD switching, light ranges, and light/sun shadow distances
- Full-resolution reflections (vanilla renders them at half resolution)
- Bigger streaming memory budgets and adjustable traffic and pedestrian density
- One click (or one command) restores the original game

> Not affiliated with or endorsed by 2K, Hangar 13, or Take-Two Interactive. *Mafia* is a trademark
> of Take-Two Interactive. This repository contains **no game files or game code**. It only edits
> the copy you already own, after verifying that it's a supported build.

## Supported version

| Store | Build | `mafiadefinitiveedition.exe` SHA-256 |
|---|---|---|
| Steam | 16502642 (exe linked 2021-05-05) | `34b06c6c11326e51001ef2fd82933c7f200acad27edbfcc0c159a7051978675e` |

GOG, Epic, and Microsoft Store builds use different executables and are **not** supported yet. If your
exe doesn't match, the tool refuses to touch it. Run Steam's *Verify integrity of game files* first.

It works the same on Windows, on Linux (Proton), and on macOS (CrossOver). Only file paths differ.

## Usage

**Close the game first.**

### Windows: settings panel
1. Download the latest `mafia-de-detail-unlocker-…-windows.zip` from **Releases** and unzip it anywhere.
2. Run `MDE-Detail-Unlocker.exe`. It finds the game through your Steam libraries, or use **Browse…**
   to pick the `Mafia Definitive Edition` folder.
3. Choose a preset or edit any value, then click **Apply**. Click **Restore original** to undo everything.

The executables aren't code-signed, so Windows SmartScreen may warn about them. PyInstaller builds
also occasionally trigger antivirus false positives. If you prefer, run from source (below).

### Text file
Edit `mde_unlocker.ini` (included in the release zip, or create one with
`mde-unlocker write-config mde_unlocker.ini --preset ultra`), then run:

```
mde-unlocker apply --config mde_unlocker.ini
```

Other commands:

```
mde-unlocker status                       # what's currently applied
mde-unlocker apply --preset enhanced      # apply a preset
mde-unlocker apply --preset ultra --set exe.lod_scale=8 --set traffic.max_cars=120
mde-unlocker apply --config my.ini --dry-run
mde-unlocker restore                      # put everything back
mde-unlocker detect                       # list installs found
```

Add `--game-dir "<…>/steamapps/common/Mafia Definitive Edition"` if auto-detection fails.

### From source (any OS)
Requires Python 3.9+ and no other dependencies.

```
git clone <this repo> && cd mafia-de-detail-unlocker
python -m mde_unlocker            # opens the settings panel
python -m mde_unlocker status     # or use any CLI command
```

On macOS, Apple's `/usr/bin/python3` ships an old Tk that hangs. For the panel, use a python.org,
Homebrew (`brew install python-tk`), or `uv` Python, or just use the CLI.

## Settings

| Setting | Vanilla | What it does |
|---|---|---|
| `exe.lod_scale` | 1.0 | Distance multiplier for switching objects to simpler models. Developers' debug range was 0.1–2.0. |
| `exe.streaming_multiplier` | 0 (= 1.0–1.2 by quality) | How far full-detail and medium-detail city blocks and high-res textures are streamed. **8 ≈ full detail to ~600 m.** |
| `exe.sun_shadow_distance_scale` | 1.0 | Sun shadow distance. Higher reaches farther but softens nearby shadows. |
| `exe.light_range_scale` | 1.0 | How far away street lamps and lit windows stay on. |
| `exe.light_shadow_range_scale` | 1.0 | How far away lights cast shadows. Expensive. |
| `exe.full_res_reflections` | false | Screen-space reflections at full resolution. |
| `memory.*_mb` | ~2845 total | Streaming memory budgets (`memory_map.xml`). Raise them along with the streaming multiplier. |
| `traffic.*` | see INI | Car and pedestrian counts and spawn distances (`game_constants.xml`). |
| `lighting.full_quality_lighting_while_driving` | false | Keep full GI and wet-surface quality while driving. |

Every key is documented inside the generated INI file. Blank memory and traffic values are left as
they are.

## Presets

| Preset | Summary |
|---|---|
| `vanilla` | Original game. Restores everything. |
| `enhanced` | ~2× distances. Modest cost. |
| `ultra` | LOD 5, streaming 8×, shadows 3×, lights 4×. Tested on an Apple M5 Ultra (CrossOver) at 60 fps. Needs plenty of RAM and VRAM headroom (the game grew from ~11 GB to ~18 GB). |
| `extreme` | LOD 16, streaming 8×, shadows 4×, lights 8×. Experimental. |

## Known issues

- **Streaming multiplier above 8 stops traffic cars from spawning.** Pedestrians are unaffected.
  The streamer appears to spend its budget on city blocks before car models. This is under investigation.
- **Car spawn distances much larger than ~220 m** make traffic sparse or empty. The game only creates
  cars at the "create" distance, and they have to drive in toward you.
- Higher `sun_shadow_distance_scale` spreads the same shadow resolution over more area, so nearby shadows get softer.
- A Steam update or *Verify integrity* replaces the executable. Re-apply afterwards. A game update will
  need a new version of this tool.
- These are single-player engine settings with no anti-cheat involved. Use at your own risk anyway.

## Safety and undo

- The exe is only written after its SHA-256 matches a known build, or after un-patching this tool's
  own sites reproduces that hash. A copy is kept as `mafiadefinitiveedition.exe.mdeu-original`.
- Patches are always rebuilt from the original bytes, so applying repeatedly is safe and setting a
  value back to vanilla really restores those bytes.
- XML files are edited in place, with every untouched byte and line ending preserved. The pre-tool
  version is kept as `<file>.mdeu-original`.
- **Restore original** (or `mde-unlocker restore`, or Steam's *Verify integrity*) undoes everything.

## How it works

See [docs/TECHNICAL.md](docs/TECHNICAL.md) for every patch site, the original bytes, and how each
one was found, which helps when porting to a new game build.

## Credits

- Instanity's *Increased Peds and Traffic Amount and LOD* mod (Nexus Mods #206) first showed that
  `game_constants.xml` traffic and render-mode values can be overridden. This tool edits those values
  in place instead of shipping a copy of the file.

## License

[MIT](LICENSE)
