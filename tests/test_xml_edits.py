import tempfile
import unittest
from pathlib import Path

from mde_unlocker import xml_edits as xe
from mde_unlocker.settings import LightingSettings, MemorySettings, TrafficSettings

# Small hand-written samples that mirror the structure of the game's files.
CONSTANTS = (
    "<constants>\r\n"
    '  <group name="RenderFull">\r\n'
    '    <constant name="GIMode" type="int" >2</constant>\r\n'
    '    <constant name="WetSurfaces" type="int" >0</constant>\r\n'
    "  </group>\r\n"
    '  <group name="RenderFast">\r\n'
    '    <constant name="GIMode" type="int" >1</constant>\r\n'
    '    <constant name="WetSurfaces" type="int" >1</constant>\r\n'
    "  </group>\r\n"
    '  <group name="RenderFastInCar">\r\n'
    '    <constant name="GIMode" type="int" >3</constant>\r\n'
    '    <constant name="WetSurfaces" type="int" >1</constant>\r\n'
    "  </group>\r\n"
    '  <group name="Traffic">\r\n'
    + "".join(
        f'    <constant name="{n}">{v}</constant>\r\n'
        for n, v in [("MaxHumanElementsLow", 20), ("MaxCarElementsLow", 20), ("MaxParkedCarElementsLow", 20),
                     ("MaxTranslocatedCarElementsLow", 20), ("MaxHumanElements", 150), ("MaxCarElements", 40),
                     ("MaxParkedCarElements", 50), ("MaxTranslocatedCarElements", 50)])
    + "".join(
        f'    <constant name="{n}" type="float">{v}</constant>\r\n'
        for n, v in [("HumanSpawnRange", 70), ("HumanSpawnCreateOffset", 50), ("HumanSpawnRemoveOffset", 60),
                     ("VehicleSpawnRange", 110), ("VehicleSpawnCreateOffset", 80), ("VehicleSpawnRemoveOffset", 110)])
    + "  </group>\r\n</constants>\r\n"
)

MEMORY = (
    '<StreamMap>\r\n  <AvailableMemory Value="2983198720" />\r\n  <Scenarios Default="CITY_ROAMING">\r\n'
    '    <Scenario Id="CITY_ROAMING">\r\n'
    '      <Quota Id="CityStreaming" Value="1048576000" />\r\n'
    '      <Quota Id="CityStreaming-Textures" Value="538968064" />\r\n'
    '      <Quota Id="TrafficVehicle" Value="167772160" />\r\n'
    "    </Scenario>\r\n"
    '    <Scenario Id="FARM">\r\n'
    '      <Quota Id="CityStreaming" Value="2097152000" />\r\n'
    "    </Scenario>\r\n  </Scenarios>\r\n</StreamMap>\r\n"
)


class EditTests(unittest.TestCase):
    def test_traffic_and_lighting(self):
        out = xe.edit_constants(CONSTANTS, TrafficSettings(max_cars=80, car_spawn_create_m=160.5),
                                LightingSettings(full_quality_lighting_while_driving=True))
        self.assertIn('<constant name="MaxCarElements">80</constant>', out)
        self.assertIn('<constant name="MaxTranslocatedCarElements">80</constant>', out)
        self.assertIn('<constant name="VehicleSpawnCreateOffset" type="float">160.5</constant>', out)
        self.assertIn('<constant name="MaxCarElementsLow">20</constant>', out)  # untouched
        self.assertNotIn(">1</constant>", out.split('"RenderFastInCar"')[1].split("</group>")[0])
        self.assertEqual(out.count("\r\n"), CONSTANTS.count("\r\n"))

    def test_untouched_when_vanilla(self):
        self.assertEqual(xe.edit_constants(CONSTANTS, TrafficSettings(), LightingSettings()), CONSTANTS)
        self.assertEqual(xe.edit_memory_map(MEMORY, MemorySettings()), MEMORY)

    def test_memory_quotas_never_lowered(self):
        out = xe.edit_memory_map(MEMORY, MemorySettings(available_memory_mb=64000, city_geometry_mb=1500))
        self.assertIn(f'<AvailableMemory Value="{64000 * xe.MIB}" />', out)
        self.assertIn(f'<Quota Id="CityStreaming" Value="{1500 * xe.MIB}" />', out)   # CITY_ROAMING raised
        self.assertIn('<Quota Id="CityStreaming" Value="2097152000" />', out)          # FARM already higher

    def test_file_apply_and_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            gd = Path(tmp)
            (gd / xe.GAME_CONSTANTS).parent.mkdir(parents=True)
            (gd / xe.MEMORY_MAP).parent.mkdir(parents=True)
            (gd / xe.GAME_CONSTANTS).write_bytes(CONSTANTS.encode())
            (gd / xe.MEMORY_MAP).write_bytes(MEMORY.encode())
            xe.apply(gd, MemorySettings(city_geometry_mb=8000), TrafficSettings(max_cars=80), LightingSettings())
            xe.apply(gd, MemorySettings(city_geometry_mb=8000), TrafficSettings(max_cars=90), LightingSettings())
            vals = xe.read_values(gd)
            self.assertEqual(vals["traffic.max_cars"], "90")
            self.assertEqual(vals["memory.city_geometry_mb"], "8000")
            xe.restore(gd)
            self.assertEqual((gd / xe.GAME_CONSTANTS).read_bytes(), CONSTANTS.encode())
            self.assertEqual((gd / xe.MEMORY_MAP).read_bytes(), MEMORY.encode())

    def test_missing_constant_is_an_error(self):
        with self.assertRaises(xe.XmlEditError):
            xe.edit_constants("<constants/>", TrafficSettings(max_cars=10), LightingSettings())


if __name__ == "__main__":
    unittest.main()
