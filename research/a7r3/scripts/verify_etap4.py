#!/usr/bin/env python3
# ==========================================================================
# OPIS PO POLSKU
# --------------------------------------------------------------------------
# ETAP 4 — weryfikator mapy ROZDZIELCZOSCI wideo w libmpr.so (5/5).
# Sprawdza, czy wniosek ETAP 3 ma obejscie przez enumeracje rozdzielczosci. Nie ma.
# G1: GetPictureSize @0x860364 wylicza ograniczony zbior 13 rozdzielczosci wideo
#     (cmp r0,0xc; bhi -> invalid resolution).
# G2: maksimum to 3840x2160 (4K 16:9) — kodowania mov.w 3840/2160 obecne.
# G3: brak hi-res 3:2/4:3 — kodowania 2560 (4K 3:2) i 2880 (4K 4:3) NIEOBECNE,
#     mimo ze tablica sensora (ETAP 2) niesie 3840x2560 i 3840x2880.
# Blokada OG trzyma sie na OBU osiach: aspektu i rozdzielczosci.
# Uruchomienie: python3 verify_etap4.py --libmpr <libmpr.so>
# ==========================================================================
"""
ETAP 4 — reproducible verifier of the VIDEO resolution map in libmpr.so.

Tests whether the ETAP 3 conclusion (video cannot be 3:2) has a bypass through the video
*resolution* enumeration (independent of the aspect enum). It does not.

  G1  MprLibCore::GetPictureSize(MPR::VResolution, u16* w, u16* h) @0x860364 enumerates a
      bounded set of 13 video resolutions (cmp r0, 0xc; bhi -> "invalid resolution").

  G2  The maximum video resolution it emits is 3840x2160 (4K 16:9): the mov.w encodings for
      3840 (0x4ff47063) and 2160 (0x4ff40763) are present in the function body.

  G3  No high-resolution 3:2 or 4:3 video resolution is emitted: the mov.w encodings for
      2560 (0x4ff42063, the 4K 3:2 height) and 2880 (0x4ff43463, the 4K 4:3 height) are
      ABSENT from the function body -- even though av-cam.bin's sensor table (ETAP 2) carries
      3840x2560 and 3840x2880. The video API never exposes them.

Together with ETAP 3 (video aspect enum lacks 3:2; codec handoff maps only 4:3/16:9), this
shows the Open-Gate limit holds across BOTH the aspect axis and the resolution axis of the
standard video path.

Usage:  python3 verify_etap4.py --libmpr <path/to/libmpr.so>
"""
import argparse, struct, sys

LIBMPR_DEFAULT = ("/Users/mario/Desktop/REA/a7rIII/analysis/2026-11-29-nflasha/"
                  "extfs/record-15/files/lib/libmpr.so")
GETPICSIZE_FN = 0x860364
FN_LEN = 0x86

ENC = {  # mov.w r3, #imm  (verified via rizin `pa`)
    3840: "4ff47063", 2160: "4ff40763",
    2560: "4ff42063", 2880: "4ff43463",
    1920: "4ff4f063", 1080: "4ff48763",
}


def load_segs(d):
    e_phoff = struct.unpack_from("<I", d, 0x1C)[0]
    e_phnum = struct.unpack_from("<H", d, 0x2C)[0]
    e_phent = struct.unpack_from("<H", d, 0x2A)[0]
    segs = []
    for i in range(e_phnum):
        o = e_phoff + i * e_phent
        t, off, va, pa, fsz, msz, fl, al = struct.unpack_from("<8I", d, o)
        if t == 1:
            segs.append((va, off, fsz))
    return segs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--libmpr", default=LIBMPR_DEFAULT)
    a = ap.parse_args()
    d = open(a.libmpr, "rb").read()
    segs = load_segs(d)

    def v2o(va):
        for v, o, sz in segs:
            if v <= va < v + sz:
                return o + (va - v)
        return None

    body = d[v2o(GETPICSIZE_FN):v2o(GETPICSIZE_FN) + FN_LEN]
    checks = []
    def chk(ok, label, detail=""):
        checks.append((bool(ok), label, detail))

    # G1: bounded 13 resolutions (cmp r0,0xc = bytes 0c 28)
    chk(bytes.fromhex("0c28") in body,
        "G1 GetPictureSize is bounded to 13 video resolutions (cmp r0, 0xc)")

    # G2: 4K 16:9 is the maximum
    chk(bytes.fromhex(ENC[3840]) in body and bytes.fromhex(ENC[2160]) in body,
        "G2 max video resolution 3840x2160 (4K 16:9) is emitted")
    chk(bytes.fromhex(ENC[1920]) in body and bytes.fromhex(ENC[1080]) in body,
        "G2b FHD 1920x1080 emitted (sanity)")

    # G3: no hi-res 3:2 / 4:3 video resolution
    chk(bytes.fromhex(ENC[2560]) not in body,
        "G3a NO 4K 3:2 (height 2560) in video resolutions (absent though sensor has 3840x2560)")
    chk(bytes.fromhex(ENC[2880]) not in body,
        "G3b NO 4K 4:3 (height 2880) in video resolutions")

    npass = sum(1 for ok, _, _ in checks if ok)
    for ok, label, detail in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {label}" + (f"   ({detail})" if detail else ""))
    print(f"\nETAP4: {npass}/{len(checks)} checks passed")
    return 0 if npass == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
