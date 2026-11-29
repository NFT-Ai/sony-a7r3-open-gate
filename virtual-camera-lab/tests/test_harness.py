"""
Phase 4 harness tests. These execute REAL libmpr.so firmware code in Unicorn.

They are skipped automatically unless BOTH:
  - the `unicorn` package is importable, and
  - libmpr.so is present (env LIBMPR_SO, or the default local extraction path).

libmpr.so is proprietary and never committed (see .gitignore), so CI without the
binary simply skips these; a developer with the local extraction runs them.
"""
import importlib.util
import os
import unittest
from pathlib import Path

HARNESS = Path(__file__).resolve().parents[1] / "unicorn_harness.py"
DEFAULT_LIB = (
    "/Users/mario/Desktop/REA/a7rIII/analysis/2026-11-29-nflasha/"
    "extfs/record-15/files/lib/libmpr.so"
)


def _load_harness():
    spec = importlib.util.spec_from_file_location("unicorn_harness", HARNESS)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _lib_path():
    p = os.environ.get("LIBMPR_SO", DEFAULT_LIB)
    return p if Path(p).is_file() else None


HAVE_UNICORN = importlib.util.find_spec("unicorn") is not None
LIB = _lib_path()


@unittest.skipUnless(HAVE_UNICORN, "unicorn not installed")
@unittest.skipUnless(LIB, "libmpr.so not available locally")
class HarnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = _load_harness()
        cls.h = cls.mod.Harness(LIB)

    def test_fps_lookup_table(self):
        """Real FUN_0071dc00 reproduces {24,24,25,30,50,60,100,120,200,240}, default 30."""
        exp = self.mod.EXPECTED_FPS
        for idx in range(12):
            want = exp[idx] if idx < 10 else 30
            self.assertEqual(self.h.call(self.mod.FPS_LOOKUP, [idx]), want,
                             f"fps_lookup({idx})")

    def test_setbaserecbufinitparam_is_framerate_not_height(self):
        """SetBaseRecBufInitParam writes record fps (+0x24) and alt/S&Q fps (+0x28)."""
        import struct
        uc = self.h.uc
        mod = self.mod
        THIS, RECLINE, CONV, OUT = (mod.SCRATCH, mod.SCRATCH + 0x100,
                                    mod.SCRATCH + 0x1000, mod.SCRATCH + 0x8000)
        ct = 7

        def one(fps_idx, alt, f7, f5):
            for base, n in ((THIS, 0x40), (RECLINE, 0x200), (CONV, 0x200), (OUT, 0x40)):
                uc.mem_write(base, b"\x00" * n)
            uc.mem_write(THIS + 0x20, struct.pack("<I", mod.SCRATCH + 0x200))
            uc.mem_write(RECLINE + 0x00, struct.pack("<I", 1))
            uc.mem_write(RECLINE + 0x04, struct.pack("<I", 0))
            uc.mem_write(RECLINE + 0x08, struct.pack("<I", ct))
            uc.mem_write(RECLINE + 0x1c, bytes([f7]))
            uc.mem_write(RECLINE + 0x1d, bytes([f5]))
            uc.mem_write(CONV + 0x74, struct.pack("<I", fps_idx))
            uc.mem_write(CONV + 0xb8, struct.pack("<H", alt))
            self.h.call(mod.SET_BASE_REC, [THIS, RECLINE, CONV, ct], stack_args=[OUT])
            v24 = struct.unpack("<I", uc.mem_read(OUT + 0x24, 4))[0]
            v28 = struct.unpack("<I", uc.mem_read(OUT + 0x28, 4))[0]
            return v24, v28

        self.assertEqual(one(3, 120, 0, 0), (30, 30))   # normal 30p
        self.assertEqual(one(0, 120, 1, 0), (24, 120))  # S&Q: record 24, capture 120
        self.assertEqual(one(5, 240, 1, 1), (60, 60))   # flag5 masks the alternate


if __name__ == "__main__":
    unittest.main()
