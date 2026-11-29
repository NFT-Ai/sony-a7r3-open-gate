# ==========================================================================
# OPIS PO POLSKU
# --------------------------------------------------------------------------
# Testy narzedzia lab.py — parsera ELF i skanera drzewa plikow.
# test_non_elf  — plik nie-ELF zwraca None.
# test_elf_arm_32 — rozpoznanie ELF ARM 32-bit (machine, entry) i zliczenie w drzewie.
# Bez aparatu i bez firmware; dane syntetyczne w katalogu tymczasowym.
# ==========================================================================
import importlib.util
from pathlib import Path
import struct
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location("lab", Path(__file__).resolve().parents[1] / "lab.py")
lab = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(lab)


class LabTests(unittest.TestCase):
    def test_non_elf(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "text"
            p.write_bytes(b"hello")
            self.assertIsNone(lab.elf_info(p))

    def test_elf_arm_32(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "test.so"
            buf = bytearray(52)
            buf[:6] = b"\x7fELF\x01\x01"
            struct.pack_into("<H", buf, 18, 40)
            struct.pack_into("<I", buf, 24, 0x1234)
            p.write_bytes(buf)
            self.assertEqual(lab.elf_info(p)["machine"], "ARM")
            self.assertEqual(lab.elf_info(p)["entry"], 0x1234)
            self.assertEqual(lab.scan_tree(d)["count"], 1)

    def test_mbr_bounds(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "dump.bin"
            buf = bytearray(1024)
            buf[510:512] = b"\x55\xaa"
            buf[446 + 4] = 0x83
            struct.pack_into("<II", buf, 446 + 8, 1, 4)
            p.write_bytes(buf)
            report = lab.inspect_dump(p)
            self.assertFalse(report["mbr_candidates"][0]["within_file"])

    def test_no_mbr(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "dump.bin"
            p.write_bytes(bytes(2048))
            self.assertEqual(lab.inspect_dump(p)["mbr_candidates"], [])


if __name__ == "__main__":
    unittest.main()
