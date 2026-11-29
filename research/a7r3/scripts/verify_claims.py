#!/usr/bin/env python3
# ==========================================================================
# OPIS PO POLSKU
# --------------------------------------------------------------------------
# ETAP 1 — niezalezny, reprodukowalny audyt twierdzen z PR #5-#8.
# Czyta surowe binaria (av-cam.bin, libmpr.so) i sprawdza KAZDE nosne
# twierdzenie na poziomie bajtow; drukuje tabele PASS/FAIL (20/20).
# Aparat nietkniety, pliki tylko do odczytu, firmware niemodyfikowany.
# Uruchomienie: python3 verify_claims.py --avcam <av-cam.bin> --libmpr <libmpr.so>
# ==========================================================================
"""
ETAP 1 — independent, reproducible verification of claims from PR #5-#8.

Reads the raw binaries and checks every load-bearing claim at the byte level.
Prints a PASS/FAIL table. No camera touched; read-only.

Usage:
  python3 verify_claims.py \
      --avcam  /path/to/av-cam.bin \
      --libmpr /path/to/libmpr.so
Both default to the local extraction paths used in this research.
"""
import argparse, hashlib, struct, sys

AVCAM_DEFAULT = ("/Users/mario/Desktop/REA/a7rIII/analysis/2026-11-29-nflasha/"
                 "backup/files/record-03/av-cam.bin")
LIBMPR_DEFAULT = ("/Users/mario/Desktop/REA/a7rIII/analysis/2026-11-29-nflasha/"
                  "extfs/record-15/files/lib/libmpr.so")
AVCAM_BASE = 0x635c6000

results = []
def check(name, cond, evidence):
    results.append((bool(cond), name, evidence))

def u32(d, o): return struct.unpack_from("<I", d, o)[0]
def u16(d, o): return struct.unpack_from("<H", d, o)[0]

def verify_avcam(path):
    d = open(path, "rb").read()
    sha = hashlib.sha256(d).hexdigest()
    check("av-cam.bin size 18268416", len(d) == 18268416, f"{len(d)} B")
    check("av-cam.bin sha256 recorded",
          sha == "35e3ff3f931fa725928ab8c7493d4b9842e1f90c3fa7b90ab4e23274256dd800", sha)
    # C1: base 0x635c6000 (header b 0x30, magic ORIL, self-pointer 0x635c6044 -> push @0x44)
    check("C1 header b 0x30",  u32(d, 0) == 0xea00000a, hex(u32(d, 0)))
    check("C1 magic 'ORIL'",   u32(d, 4) == 0x4c49524f, d[4:8].decode('latin1'))
    check("C1 self-ptr 0x635c6044", u32(d, 0xc) == 0x635c6044, hex(u32(d, 0xc)))
    check("C1 file 0x44 is ARM push (e92d..)",
          (u32(d, 0x44) & 0xffff0000) == 0xe92d0000, hex(u32(d, 0x44)))
    # C2: video-mode table @ file 0x80d140 (rows: marker,wc,hc,wp,hp,flag)
    row = lambda o: [u32(d, o+4*k) for k in range(6)]
    r0, r1, r3 = row(0x80d140), row(0x80d158), row(0x80d188)
    check("C2 row0 = 1620x1080 pad1664 flag0 (FHD OG 3:2)",
          r0[1:6] == [1620, 1080, 1664, 1080, 0], str(r0))
    check("C2 row1 = 3840x2160 flag1 (4K 16:9)",
          r1[1:6] == [3840, 2160, 3840, 2160, 1], str(r1))
    check("C2 row3 = 3240x2160 pad3264 flag1 (4K OG 3:2)",
          r3[1:6] == [3240, 2160, 3264, 2160, 1], str(r3))
    check("C2 mode-table VA = 0x63dd3140", AVCAM_BASE + 0x80d140 == 0x63dd3140,
          hex(AVCAM_BASE + 0x80d140))
    # C3: full sensor geometry @ file 0x891db0 (u16): 7952x4472 and 7952x5304 present
    win = [u16(d, 0x891db0 + 2*k) for k in range(0x20)]
    check("C3 7952 present in geom table", 7952 in win, "0x891db0 window")
    check("C3 5304 (full 3:2) present", 5304 in win, "0x891db0 window")
    check("C3 4472 (16:9) present", 4472 in win, "0x891db0 window")
    check("C3 geom VA = 0x63e57db0", AVCAM_BASE + 0x891db0 == 0x63e57db0,
          hex(AVCAM_BASE + 0x891db0))
    # C4: NO absolute literal pointer to the key tables (base-relative access)
    def count_le(val):
        t = struct.pack("<I", val); n = i = 0
        while True:
            i = d.find(t, i)
            if i < 0: break
            n += 1; i += 1
        return n
    check("C4 mode-table 0x63dd3140 literals == 0", count_le(0x63dd3140) == 0,
          f"{count_le(0x63dd3140)} hits")
    check("C4 geom 0x63e57db0 literals == 0", count_le(0x63e57db0) == 0,
          f"{count_le(0x63e57db0)} hits")

def verify_libmpr(path):
    d = open(path, "rb").read()
    sha = hashlib.sha256(d).hexdigest()
    check("libmpr.so sha256 matches PR#5-#7",
          sha == "cc79c1cffb01b73fc206f2f4da7f6ae6ec5dfe322844fed6d67664fbe6195a12", sha[:16]+"…")
    # C5: fps table @ file 0xaa6334 = {24,24,25,30,50,60,100,120,200,240}
    fps = [struct.unpack_from("<i", d, 0xaa6334 + 4*k)[0] for k in range(10)]
    check("C5 fps table = 24,24,25,30,50,60,100,120,200,240",
          fps == [24,24,25,30,50,60,100,120,200,240], str(fps))
    # C6: SetBaseRecBufInitParam @ ELF 0x3d952c prologue = push.w {r4-r11,lr} (2de9f04f)
    check("C6 SetBaseRecBufInitParam prologue 2de9f04f",
          d[0x3d952c:0x3d9530].hex() == "2de9f04f", d[0x3d952c:0x3d9530].hex())
    # C6b: fps-lookup literal @ file 0x70dc14 -> 0xaa6334 (table pointer)
    check("C6 fps-lookup literal @0x70dc14 -> 0xaa6334", u32(d, 0x70dc14) == 0xaa6334,
          hex(u32(d, 0x70dc14)))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--avcam", default=AVCAM_DEFAULT)
    ap.add_argument("--libmpr", default=LIBMPR_DEFAULT)
    a = ap.parse_args()
    import os
    if os.path.isfile(a.avcam): verify_avcam(a.avcam)
    else: print(f"!! av-cam.bin not found: {a.avcam}")
    if os.path.isfile(a.libmpr): verify_libmpr(a.libmpr)
    else: print(f"!! libmpr.so not found: {a.libmpr}")
    print(f"\n{'STATUS':6}  CLAIM                                             EVIDENCE")
    print("-"*90)
    npass = 0
    for ok, name, ev in results:
        print(f"{'PASS' if ok else 'FAIL':6}  {name:49} {ev}")
        npass += ok
    print("-"*90)
    print(f"{npass}/{len(results)} checks passed")
    sys.exit(0 if npass == len(results) else 1)

if __name__ == "__main__":
    main()
