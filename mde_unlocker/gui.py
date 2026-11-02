"""Quick settings panel (tkinter, no extra dependencies)."""
from __future__ import annotations

from dataclasses import fields
from pathlib import Path
from typing import Dict, Tuple

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import __version__, core, exe_patch, gamedir, xml_edits
from .settings import DESCRIPTIONS, PRESETS, SECTIONS, Settings, load_ini, preset, set_value, to_ini

TAB_TITLES = {"exe": "Engine (exe)", "memory": "Memory budgets (MB)", "traffic": "Traffic", "lighting": "Lighting"}


def _label(key: str) -> str:
    if key.endswith("_mb"):
        key = key[:-3]
    elif key.endswith("_m"):
        key = key[:-2] + " (m)"
    return key.replace("_", " ").capitalize()


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title(f"Mafia: Definitive Edition - Detail Unlocker {__version__}")
        root.minsize(760, 560)
        self.vars: Dict[Tuple[str, str], tk.Variable] = {}

        top = ttk.Frame(root, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text="Game folder:").grid(row=0, column=0, sticky="w")
        self.game_dir = tk.StringVar()
        ttk.Entry(top, textvariable=self.game_dir, width=70).grid(row=0, column=1, sticky="we", padx=4)
        ttk.Button(top, text="Browse...", command=self.browse).grid(row=0, column=2)
        ttk.Button(top, text="Detect", command=self.detect).grid(row=0, column=3, padx=(4, 0))
        top.columnconfigure(1, weight=1)

        pr = ttk.Frame(root, padding=(8, 0))
        pr.pack(fill="x")
        ttk.Label(pr, text="Preset:").pack(side="left")
        self.preset = tk.StringVar(value="ultra")
        cb = ttk.Combobox(pr, textvariable=self.preset, values=list(PRESETS), state="readonly", width=10)
        cb.pack(side="left", padx=4)
        cb.bind("<<ComboboxSelected>>", lambda e: self.load_preset())
        self.preset_desc = ttk.Label(pr, text="", foreground="gray30")
        self.preset_desc.pack(side="left", padx=6)

        nb = ttk.Notebook(root)
        nb.pack(fill="both", expand=True, padx=8, pady=6)
        blank = Settings()
        for section in SECTIONS:
            frame = ttk.Frame(nb, padding=8)
            nb.add(frame, text=TAB_TITLES[section])
            for r, f in enumerate(fields(getattr(blank, section))):
                ttk.Label(frame, text=_label(f.name)).grid(row=r, column=0, sticky="w", pady=2)
                if "bool" in str(f.type):
                    var: tk.Variable = tk.BooleanVar()
                    ttk.Checkbutton(frame, variable=var).grid(row=r, column=1, sticky="w")
                else:
                    var = tk.StringVar()
                    ttk.Entry(frame, textvariable=var, width=12).grid(row=r, column=1, sticky="w", padx=6)
                self.vars[(section, f.name)] = var
                ttk.Label(frame, text=DESCRIPTIONS.get(f.name, ""), foreground="gray30",
                          wraplength=470).grid(row=r, column=2, sticky="w")

        btns = ttk.Frame(root, padding=(8, 0))
        btns.pack(fill="x")
        ttk.Button(btns, text="Load settings file...", command=self.load_file).pack(side="left")
        ttk.Button(btns, text="Save settings file...", command=self.save_file).pack(side="left", padx=4)
        ttk.Button(btns, text="Restore original", command=self.restore).pack(side="right")
        ttk.Button(btns, text="Status", command=self.show_status).pack(side="right", padx=4)
        ttk.Button(btns, text="Apply", command=self.apply).pack(side="right")

        self.log = tk.Text(root, height=8, wrap="word")
        self.log.pack(fill="both", padx=8, pady=8)

        self.load_preset()
        self.detect(quiet=True)

    # ------------------------------------------------------------ helpers
    def write(self, msg: str) -> None:
        self.log.insert("end", msg.rstrip() + "\n")
        self.log.see("end")

    def fill(self, s: Settings) -> None:
        for (section, key), var in self.vars.items():
            v = getattr(getattr(s, section), key)
            if isinstance(var, tk.BooleanVar):
                var.set(bool(v))
            else:
                var.set("" if v is None else (f"{v:g}" if isinstance(v, float) else str(v)))

    def collect(self) -> Settings:
        s = Settings()
        for (section, key), var in self.vars.items():
            raw = ("true" if var.get() else "false") if isinstance(var, tk.BooleanVar) else str(var.get())
            set_value(s, section, key, raw)
        return s

    def folder(self) -> Path:
        p = Path(self.game_dir.get().strip()).expanduser()
        if not gamedir.is_game_dir(p):
            raise ValueError(f"{gamedir.EXE_NAME} not found in the selected folder")
        return p

    # ------------------------------------------------------------ actions
    def load_preset(self) -> None:
        name = self.preset.get()
        self.preset_desc.config(text=PRESETS[name][0])
        self.fill(preset(name))

    def browse(self) -> None:
        d = filedialog.askdirectory(title="Select the 'Mafia Definitive Edition' folder")
        if d:
            self.game_dir.set(d)

    def detect(self, quiet: bool = False) -> None:
        found = gamedir.find_installs()
        if found:
            self.game_dir.set(str(found[0]))
            self.write("found: " + "\n       ".join(map(str, found)))
            info = None
            try:
                info = exe_patch.inspect(found[0])
            except exe_patch.PatchError:
                pass
            if info is not None and info.state == "patched" and info.current is not None:
                current = Settings(exe=info.current)
                vals = xml_edits.read_values(found[0])
                for k, v in vals.items():
                    sec, key = k.split(".", 1)
                    try:
                        set_value(current, sec, key, v)
                    except ValueError:
                        pass
                self.fill(current)
                self.write("loaded the values currently applied to this install")
        elif not quiet:
            self.write("no install found - use Browse... to pick the game folder")

    def load_file(self) -> None:
        path = filedialog.askopenfilename(filetypes=[("Settings", "*.ini"), ("All files", "*")])
        if path:
            try:
                self.fill(load_ini(path))
                self.write(f"loaded {path}")
            except Exception as e:  # noqa: BLE001 - show any parse error to the user
                messagebox.showerror("Could not load settings", str(e))

    def save_file(self) -> None:
        path = filedialog.asksaveasfilename(defaultextension=".ini", initialfile="mde_unlocker.ini",
                                            filetypes=[("Settings", "*.ini")])
        if path:
            try:
                Path(path).write_text(to_ini(self.collect()), encoding="utf-8")
                self.write(f"saved {path}")
            except Exception as e:  # noqa: BLE001
                messagebox.showerror("Could not save settings", str(e))

    def apply(self) -> None:
        try:
            gd, s = self.folder(), self.collect()
            if not messagebox.askokcancel("Apply", "Close the game first.\n\nPatch the game with these settings?\n"
                                          "(An original copy is kept; use 'Restore original' to undo.)"):
                return
            self.root.config(cursor="watch")
            self.root.update()
            for line in core.apply_all(gd, s):
                self.write(line)
            self.write("done - start the game")
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Apply failed", str(e))
        finally:
            self.root.config(cursor="")

    def restore(self) -> None:
        try:
            gd = self.folder()
            if messagebox.askokcancel("Restore", "Restore the original executable and config files?"):
                for line in core.restore_all(gd):
                    self.write(line)
                self.fill(Settings())
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Restore failed", str(e))

    def show_status(self) -> None:
        try:
            for line in core.status(self.folder()):
                self.write(line)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Status failed", str(e))


def run() -> int:
    root = tk.Tk()
    App(root)
    root.mainloop()
    return 0
