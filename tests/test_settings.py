import tempfile
import unittest
from pathlib import Path

from mde_unlocker.settings import PRESETS, Settings, load_ini, preset, set_value, to_ini, validate


class SettingsTests(unittest.TestCase):
    def test_presets_are_valid(self):
        for name in PRESETS:
            self.assertEqual(validate(preset(name)), [], name)

    def test_ini_roundtrip(self):
        s = preset("ultra")
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "s.ini"
            p.write_text(to_ini(s), encoding="utf-8")
            self.assertEqual(load_ini(str(p)), s)

    def test_ini_preset_plus_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "s.ini"
            p.write_text("[general]\npreset = enhanced\n[exe]\nlod_scale = 3 ; comment\n", encoding="utf-8")
            s = load_ini(str(p))
            self.assertEqual(s.exe.lod_scale, 3.0)
            self.assertEqual(s.exe.streaming_multiplier, preset("enhanced").exe.streaming_multiplier)

    def test_blank_means_unchanged(self):
        s = Settings()
        set_value(s, "traffic", "max_cars", "")
        self.assertIsNone(s.traffic.max_cars)

    def test_validation(self):
        s = Settings()
        s.exe.lod_scale = 100
        s.exe.streaming_multiplier = 0.5
        self.assertEqual(len(validate(s)), 2)

    def test_unknown_key(self):
        with self.assertRaises(ValueError):
            set_value(Settings(), "exe", "lod_scael", "2")
        with self.assertRaises(ValueError):
            set_value(Settings(), "exe", "full_res_reflections", "maybe")


if __name__ == "__main__":
    unittest.main()
