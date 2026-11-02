import tempfile
import unittest
from pathlib import Path
from unittest import mock

from mde_unlocker import exe_patch as ep
from mde_unlocker.settings import ExeSettings

SIZE = ep.STREAM_GLOBALS_OFFSET + 64


def synthetic_original() -> bytes:
    """A fake exe image carrying the real original bytes at every patch site."""
    d = bytearray(b"\xcc" * SIZE)
    for fd in ep.FLOAT_DEFAULTS:
        d[fd.offset:fd.offset + 10] = fd.original
    d[ep.STREAM_SETTER_OFFSET:ep.STREAM_SETTER_OFFSET + 15] = ep.STREAM_SETTER_ORIGINAL
    d[ep.STREAM_GLOBALS_OFFSET:ep.STREAM_GLOBALS_OFFSET + 16] = ep.STREAM_GLOBALS_ORIGINAL
    for off, orig, _ in ep.REFLECTION_SITES:
        d[off:off + len(orig)] = orig
    return bytes(d)


ORIGINAL = synthetic_original()
FULL = ExeSettings(lod_scale=16, streaming_multiplier=8, sun_shadow_distance_scale=4,
                   light_range_scale=8, light_shadow_range_scale=8, full_res_reflections=True)


class BuildTests(unittest.TestCase):
    def test_vanilla_build_is_identity(self):
        self.assertEqual(ep.build(ORIGINAL, ExeSettings()), ORIGINAL)

    def test_roundtrip_values(self):
        patched = ep.build(ORIGINAL, FULL)
        self.assertEqual(ep.read(patched), FULL)
        self.assertEqual(ep.unpatch(patched), ORIGINAL)

    def test_only_patch_sites_change(self):
        patched = ep.build(ORIGINAL, FULL)
        diff = [i for i in range(SIZE) if patched[i] != ORIGINAL[i]]
        allowed = set()
        for fd in ep.FLOAT_DEFAULTS:
            allowed.update(range(fd.offset + 6, fd.offset + 10))
        allowed.update(range(ep.STREAM_SETTER_OFFSET, ep.STREAM_SETTER_OFFSET + 15))
        allowed.update(range(ep.STREAM_GLOBALS_OFFSET, ep.STREAM_GLOBALS_OFFSET + 16))
        for off, orig, _ in ep.REFLECTION_SITES:
            allowed.update(range(off, off + len(orig)))
        self.assertTrue(diff)
        self.assertTrue(set(diff) <= allowed)

    def test_setter_patch_encoding(self):
        p = ep.stream_setter_patch(8.0)
        self.assertEqual(len(p), 15)
        self.assertEqual(p.hex(), "b800000041660f6ec00f28d80f1f00")

    def test_rebuild_from_patched_is_idempotent(self):
        once = ep.build(ORIGINAL, FULL)
        again = ep.build(ep.unpatch(once), FULL)
        self.assertEqual(once, again)

    def test_rejects_unknown_layout(self):
        bad = bytearray(ORIGINAL)
        bad[ep.FLOAT_DEFAULTS[0].offset] ^= 0xFF
        with self.assertRaises(ep.PatchError):
            ep.build(bytes(bad), FULL)


class FileTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.exe = self.dir / ep.EXE_NAME
        self.exe.write_bytes(ORIGINAL)
        self.patcher = mock.patch.dict(ep.SUPPORTED_BUILDS, {ep.sha256(ORIGINAL): "synthetic"}, clear=True)
        self.patcher.start()

    def tearDown(self):
        self.patcher.stop()
        self.tmp.cleanup()

    def test_apply_restore_cycle(self):
        self.assertEqual(ep.inspect(self.dir).state, "original")
        ep.apply(self.dir, FULL)
        info = ep.inspect(self.dir)
        self.assertEqual(info.state, "patched")
        self.assertEqual(info.current, FULL)
        self.assertTrue((self.dir / (ep.EXE_NAME + ep.BACKUP_SUFFIX)).is_file())
        ep.apply(self.dir, ExeSettings(lod_scale=2.0))
        self.assertEqual(ep.inspect(self.dir).current, ExeSettings(lod_scale=2.0))
        ep.restore(self.dir)
        self.assertEqual(self.exe.read_bytes(), ORIGINAL)

    def test_patched_without_backup_is_recoverable(self):
        self.exe.write_bytes(ep.build(ORIGINAL, FULL))
        info = ep.inspect(self.dir)
        self.assertEqual(info.state, "patched")
        self.assertEqual(info.original, ORIGINAL)

    def test_unsupported_exe_refused(self):
        self.exe.write_bytes(b"MZ" + b"\0" * 100)
        with self.assertRaises(ep.PatchError):
            ep.apply(self.dir, FULL)

    def test_dry_run_writes_nothing(self):
        ep.apply(self.dir, FULL, dry_run=True)
        self.assertEqual(self.exe.read_bytes(), ORIGINAL)
        self.assertFalse((self.dir / (ep.EXE_NAME + ep.BACKUP_SUFFIX)).exists())


if __name__ == "__main__":
    unittest.main()
