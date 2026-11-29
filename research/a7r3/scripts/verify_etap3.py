#!/usr/bin/env python3
# ==========================================================================
# OPIS PO POLSKU
# --------------------------------------------------------------------------
# ETAP 3 — weryfikator sciezki konsumenta aspektu w libmpr.so (6/6).
# Dowodzi ASYMETRII miedzy aspektem zdjec a wideo, ktora lokalizuje blokade OG:
# F1: enum zdjec MPR::SAspect ZAWIERA 3:2 (CnvStillAspect @0x8561bc).
# F2: enum wideo MPR::VAspect NIE zawiera 3:2 (CnvVideoAspect @0x857a8c):
#     {4:3,16:9,HYBRID,15:9,INVALID,Unknown} — brak 3:2.
# F3: przekaz wideo->kodek mapuje TYLKO 4:3 i 16:9 (GetPictureAspectForCodecDrv
#     @0x860290): v==0 -> 2, v==1 -> 3, reszta -> 0. Nigdy 3:2.
# Wniosek: sensor czyta 3:2, ale tylko dla zdjec; tor wideo nie zna 3:2.
# Uruchomienie: python3 verify_etap3.py --libmpr <libmpr.so>
# ==========================================================================
"""
ETAP 3 — reproducible verifier of the aspect-ratio consumer path in libmpr.so.

Proves, from libmpr.so bytes, the ASYMMETRY between still and video aspect handling that
localises the Open-Gate limit to the VIDEO aspect / codec handoff (not sensor geometry):

  F1  STILL aspect enum (MPR::SAspect) INCLUDES 3:2.
      MprMonCtrl::CnvStillAspect @0x8561bc loads a 4-entry string table @0xafacfc;
      entry 1 is "3:2". => stills can be 3:2 (the 42 MP 7952x5304 readout, ETAP 2).

  F2  VIDEO aspect enum (MPR::VAspect) does NOT include 3:2.
      MprMonCtrl::CnvVideoAspect @0x857a8c switches r1 in {0,1,2,3,0xff} and returns, from
      the literal pool @0x857ac0, the names {"4:3","16:9","HYBRID","15:9","INVALID","Unknown"}.
      No "3:2" among them.

  F3  The video->codec-driver aspect handoff maps ONLY 4:3 and 16:9.
      MprLibCore::GetPictureAspectForCodecDrv(MPR::VAspect, uchar*) @0x860290 is exactly:
          if (v==0) *out=2; else if (v==1) *out=3; else *out=0; return 1;
      i.e. only VAspect 0 (4:3) and 1 (16:9) yield a codec code; everything else -> 0.
      No branch ever emits a 3:2 picture-aspect to the codec driver.

Conclusion proven by these three: the sensor reads 3:2 full-frame, but ONLY on the stills
path; the video aspect vocabulary and the codec handoff never carry 3:2. The Open-Gate limit
is in the video aspect/codec layer, not in sensor or buffer geometry.

Usage:  python3 verify_etap3.py --libmpr <path/to/libmpr.so>
"""
import argparse, struct, sys

LIBMPR_DEFAULT = ("/Users/mario/Desktop/REA/a7rIII/analysis/2026-11-29-nflasha/"
                  "extfs/record-15/files/lib/libmpr.so")

SASPECT_FN   = 0x8561BC
SASPECT_TBL  = 0xAFACFC
VASPECT_FN   = 0x857A8C
VASPECT_POOL = 0x857AC0
GPAFCD_FN    = 0x860290

# VAspect switch order recovered from CnvVideoAspect disassembly (enum value -> pool index)
VASPECT_ORDER = {0: 0, 1: 5, 2: 1, 3: 2, 0xFF: 3, "default": 4}

# exact body of GetPictureAspectForCodecDrv (0x860290 .. +0x1c), from libmpr.so
GPAFCD_BYTES = bytes.fromhex(
    "80b5 00af 10b1 0128 04d1 01e0 0223 02e0 0323 00e0 0023 0b70 0120 80bd".replace(" ", ""))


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

    def rstr(va, n=24):
        o = v2o(va)
        if o is None:
            return None
        b = d[o:o + n]
        z = b.find(0)
        return (b[:z] if z >= 0 else b).decode("latin1")

    def norm(s):
        return s.replace(" ", "") if s else s

    checks = []
    def chk(ok, label, detail=""):
        checks.append((bool(ok), label, detail))

    # ---- F1: stills include 3:2 ----
    sto = v2o(SASPECT_TBL)
    s_names = [norm(rstr(struct.unpack_from("<I", d, sto + 4 * i)[0])) for i in range(4)]
    chk("3:2" in s_names, "F1a MPR::SAspect string table contains '3:2' (stills can be 3:2)",
        f"{s_names}")
    chk(s_names == ["normal", "3:2", "16:9", "1:1"],
        "F1b SAspect table = [normal, 3:2, 16:9, 1:1]", f"{s_names}")

    # ---- F2: video aspect enum lacks 3:2 ----
    po = v2o(VASPECT_POOL)
    pool = [struct.unpack_from("<I", d, po + 4 * i)[0] for i in range(6)]
    v_names = {k: norm(rstr(pool[idx])) for k, idx in VASPECT_ORDER.items()}
    chk(set(v_names.values()) >= {"4:3", "16:9", "HYBRID", "15:9"},
        "F2a MPR::VAspect names = {4:3,16:9,HYBRID,15:9,...}", f"{v_names}")
    chk("3:2" not in v_names.values(),
        "F2b NO '3:2' among video aspect names (video cannot be 3:2)", f"{v_names}")

    # ---- F3: codec handoff maps only 4:3 and 16:9 ----
    go = v2o(GPAFCD_FN)
    body = d[go:go + len(GPAFCD_BYTES)]
    chk(body == GPAFCD_BYTES,
        "F3a GetPictureAspectForCodecDrv body matches {v==0:*=2; v==1:*=3; else:*=0}",
        body.hex())
    # structural: the three stored constants are exactly 2,3,0 (movs r3,#imm = 0x23 imm)
    stored = [body[i - 1] for i in range(len(body)) if body[i] == 0x23 and i >= 1]
    # movs r3,#imm encodes as (imm, 0x23): find pairs (imm,0x23)
    consts = [body[i] for i in range(len(body) - 1) if body[i + 1] == 0x23]
    chk(sorted(consts) == [0, 2, 3],
        "F3b codec-aspect constants emitted are exactly {0,2,3} (4:3->2, 16:9->3, else->0)",
        f"{consts}")

    npass = sum(1 for ok, _, _ in checks if ok)
    for ok, label, detail in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {label}" + (f"   ({detail})" if detail else ""))
    print(f"\nETAP3: {npass}/{len(checks)} checks passed")
    return 0 if npass == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
