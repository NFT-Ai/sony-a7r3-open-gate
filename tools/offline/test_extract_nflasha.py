# ==========================================================================
# OPIS PO POLSKU
# --------------------------------------------------------------------------
# Testy integralnosci kopiowania zakresu bajtow (extract_nflasha.copy_range).
# Bez aparatu, bez fixtur firmware, bez sieci.
# test_exact_range_and_original_preserved — kopia = dokladny zakres, SHA-256 zgodny,
#                                           plik zrodlowy nienaruszony.
# test_refuses_existing_destination — odmawia nadpisania istniejacego celu.
# ==========================================================================
"""Small integrity regressions; no camera, firmware fixtures or network needed."""
import hashlib
import tempfile
import unittest
from pathlib import Path

from extract_nflasha import copy_range


class CopyIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source.bin"
        self.payload = bytes(range(256)) * 17
        self.source.write_bytes(self.payload)

    def test_exact_range_and_original_preserved(self):
        target = self.root / "copy.bin"
        result = copy_range(self.source, target, 7, 1025)
        self.assertEqual(target.read_bytes(), self.payload[7:1032])
        self.assertEqual(result, hashlib.sha256(self.payload[7:1032]).hexdigest())
        self.assertEqual(self.source.read_bytes(), self.payload)

    def test_refuses_existing_destination(self):
        target = self.root / "existing.bin"
        target.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            copy_range(self.source, target, 0, 1)
        self.assertEqual(target.read_bytes(), b"keep")

    def test_invalid_ranges_create_no_output(self):
        for offset, size in [(-1, 1), (0, -1), (len(self.payload), 1)]:
            target = self.root / "invalid.bin"
            with self.subTest(offset=offset, size=size):
                with self.assertRaises(ValueError):
                    copy_range(self.source, target, offset, size)
                self.assertFalse(target.exists())

    def test_source_cannot_be_destination(self):
        with self.assertRaises(FileExistsError):
            copy_range(self.source, self.source, 0, 1)
        self.assertEqual(self.source.read_bytes(), self.payload)


if __name__ == "__main__":
    unittest.main()
