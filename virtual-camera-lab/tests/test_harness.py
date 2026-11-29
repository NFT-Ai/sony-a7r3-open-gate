# ==========================================================================
# OPIS PO POLSKU
# --------------------------------------------------------------------------
# Testy harnessu emulacyjnego (Unicorn) — wykonuja PRAWDZIWY kod firmware libmpr.so.
# Pomijane automatycznie, gdy brak unicorn/capstone lub libmpr.so (plik zastrzezony).
# Pokrycie:
#   test_1 fps_lookup           — tablica klatkazu.
#   test_2 setbase_is_framerate — SetBaseRecBufInitParam ustawia fps, nie wysokosc.
#   test_3 geometry_no_height_cap — realny FUN_0070b00c przyjmuje KAZDA wysokosc,
#                                   wlacznie z pelnym 3:2 (5304 linie); bufor nie blokuje.
#   test_4 config_fields_to_geometry — pola konfiguracji wplywaja do buildera geometrii.
#   test_5 bad_call_is_reported — zly wywolanie = ERROR (wartownik), nie ciche przejscie.
#   test_6 codec_aspect_never_3_2 — choke wideo->kodek emituje tylko {0,2,3}, nigdy 3:2.
# ==========================================================================
"""
Phase 4 harness tests. These execute REAL libmpr.so firmware code in Unicorn.

Skipped automatically unless BOTH the `unicorn`/`capstone` packages are importable
AND libmpr.so is present (env LIBMPR_SO, or the default local extraction path).
libmpr.so is proprietary and never committed (.gitignore), so CI without it skips.

Covers: fps lookup, SetBaseRecBufInitParam (frame rate), the real buffer-geometry
builder FUN_0070b00c (16:9 vs 3:2, incl. full-sensor 3:2 height), the config->geometry
field mapping, and — importantly — that a bad call is reported as an ERROR rather than
silently treated as a clean return (the earlier `except UcError: pass` bug).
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


def _load():
    spec = importlib.util.spec_from_file_location("unicorn_harness", HARNESS)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _lib():
    p = os.environ.get("LIBMPR_SO", DEFAULT_LIB)
    return p if Path(p).is_file() else None


HAVE = (importlib.util.find_spec("unicorn") is not None
        and importlib.util.find_spec("capstone") is not None)
LIB = _lib()


@unittest.skipUnless(HAVE, "unicorn/capstone not installed")
@unittest.skipUnless(LIB, "libmpr.so not available locally")
class HarnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = _load()
        cls.h = cls.mod.Harness(LIB)

    def test_1_fps_lookup(self):
        self.assertTrue(self.mod.run_fps(self.h))

    def test_2_setbase_is_framerate(self):
        self.assertTrue(self.mod.run_setbase(self.h))

    def test_3_geometry_no_height_cap(self):
        """Real FUN_0070b00c accepts every height incl. full-sensor 3:2 (5304 lines)."""
        self.assertTrue(self.mod.run_geometry(self.h))

    def test_4_config_fields_to_geometry(self):
        """this+0x14 fields (+0xa0=W, +0xa8=H ...) flow into the real geometry builder."""
        self.assertTrue(self.mod.run_config_object(self.h))

    def test_5_bad_call_is_reported_not_silently_passed(self):
        """A fetch from unmapped memory must raise EmuError, never look like a return."""
        with self.assertRaises(self.mod.EmuError):
            self.h.call(0xEEEE0000, [])   # unmapped Thumb address -> hard fault

    def test_6_codec_aspect_never_3_2(self):
        """ETAP 5: the real video->codec aspect choke emits only {0,2,3} (4:3/16:9/none),
        never a 3:2 code, for any VAspect input."""
        self.assertTrue(self.mod.run_codec_aspect(self.h))


if __name__ == "__main__":
    unittest.main()
