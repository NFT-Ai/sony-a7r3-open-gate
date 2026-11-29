#!/usr/bin/env python3
# ==========================================================================
# OPIS PO POLSKU
# --------------------------------------------------------------------------
# ETAP 5 — weryfikator, ze choke point jest JEDYNYM zrodlem aspektu kodeka (3/3).
# Statycznie (bez zaleznosci):
# D1: GetPictureAspectForCodecDrv @0x860290 ma DOKLADNIE 2 callery
#     (skan wszystkich instrukcji Thumb BL/BLX w segmencie wykonywalnym).
# D2: oba callery sa w EncOpen (@0x860768) i EncStart (@0x8609a8) — jedyne wejscia
#     enkodera; kazde kodowanie bierze aspekt z funkcji emitujacej tylko 4:3/16:9.
# Dynamicznie (gdy dostepne unicorn + libmpr.so):
# D3: wykonanie PRAWDZIWEJ funkcji dla VAspect 0..7 daje kody kodeka ⊆ {0,2,3} —
#     nigdy kodu 3:2. Statyka i dynamika daja ten sam wynik.
# Uruchomienie: python3 verify_etap5.py --libmpr <libmpr.so>
# ==========================================================================
"""
ETAP 5 — reproducible verifier that the aspect choke is the SOLE source of the codec
driver's picture aspect, reached only through the encoder entry points.

Static (always runs, no deps):
  D1  MprLibCore::GetPictureAspectForCodecDrv @0x860290 has EXACTLY two callers, decoded by
      scanning every Thumb BL/BLX in the executable segment.
  D2  Both callers are inside MprLibCore::EncOpen (@0x860768) and MprLibCore::EncStart
      (@0x8609a8) -- the encoder open/start entry points. => every encode derives its codec
      aspect from the 4:3/16:9-only function; there is no second aspect source.

Dynamic (runs only if `unicorn` is importable AND libmpr.so is available):
  D3  Executing the REAL GetPictureAspectForCodecDrv for VAspect in 0..7 yields codec-aspect
      codes that are a subset of {0,2,3} -- it can never emit a 3:2 code at runtime.

Usage:  python3 verify_etap5.py --libmpr <path/to/libmpr.so>
"""
import argparse, bisect, struct, subprocess, sys
from pathlib import Path

LIBMPR_DEFAULT = ("/Users/mario/Desktop/REA/a7rIII/analysis/2026-11-29-nflasha/"
                  "extfs/record-15/files/lib/libmpr.so")
GPAFCD = 0x860290
ENCOPEN = 0x860768
ENCSTART = 0x8609A8


def load_segs(d):
    e_phoff = struct.unpack_from("<I", d, 0x1C)[0]
    e_phnum = struct.unpack_from("<H", d, 0x2C)[0]
    e_phent = struct.unpack_from("<H", d, 0x2A)[0]
    segs = []
    for i in range(e_phnum):
        o = e_phoff + i * e_phent
        t, off, va, pa, fsz, msz, fl, al = struct.unpack_from("<8I", d, o)
        if t == 1:
            segs.append((va, off, fsz, fl))
    return segs


def bl_callers(d, segs, target):
    hits = []
    for va, off, fsz, fl in segs:
        if not (fl & 1):
            continue
        j = off
        end = off + fsz
        while j + 4 <= end:
            hw1 = d[j] | (d[j + 1] << 8)
            if (hw1 & 0xF800) == 0xF000:
                hw2 = d[j + 2] | (d[j + 3] << 8)
                if (hw2 & 0xC000) == 0xC000:
                    S = (hw1 >> 10) & 1
                    imm10 = hw1 & 0x3FF
                    J1 = (hw2 >> 13) & 1
                    J2 = (hw2 >> 11) & 1
                    imm11 = hw2 & 0x7FF
                    I1 = 1 - (J1 ^ S)
                    I2 = 1 - (J2 ^ S)
                    o23 = (S << 24) | (I1 << 23) | (I2 << 22) | (imm10 << 12) | (imm11 << 1)
                    if S:
                        o23 -= (1 << 25)
                    pc = (va + (j - off)) + 4
                    tgt = pc + o23
                    if ((hw2 >> 12) & 1) == 0:
                        tgt &= ~3
                    if tgt in (target, target & ~1):
                        hits.append(va + (j - off))
                    j += 4
                    continue
            j += 2
    return hits


def func_syms(path):
    out = subprocess.run(["nm", "-D", "--defined-only", path],
                         capture_output=True, text=True).stdout
    syms = []
    for line in out.splitlines():
        p = line.split()
        if len(p) >= 3 and p[1] in ("T", "t", "W", "w"):
            try:
                syms.append((int(p[0], 16), p[2]))
            except ValueError:
                pass
    syms.sort()
    return syms


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--libmpr", default=LIBMPR_DEFAULT)
    a = ap.parse_args()
    d = open(a.libmpr, "rb").read()
    segs = load_segs(d)
    checks = []
    def chk(ok, label, detail=""):
        checks.append((bool(ok), label, detail))

    callers = bl_callers(d, segs, GPAFCD)
    chk(len(callers) == 2,
        "D1 GetPictureAspectForCodecDrv has exactly 2 callers",
        f"{[hex(c) for c in callers]}")

    syms = func_syms(a.libmpr)
    addrs = [x for x, _ in syms]
    def containing(t):
        i = bisect.bisect_right(addrs, t) - 1
        return syms[i] if i >= 0 else (0, "?")
    cont = {containing(c)[0] for c in callers}
    chk(cont == {ENCOPEN, ENCSTART},
        "D2 both callers are inside EncOpen(0x860768) and EncStart(0x8609a8)",
        f"{[hex(x) for x in sorted(cont)]}")

    # D3: dynamic (optional)
    try:
        import importlib.util
        have_uc = importlib.util.find_spec("unicorn") is not None
    except Exception:
        have_uc = False
    if have_uc and Path(a.libmpr).is_file():
        hp = Path(__file__).resolve().parents[3] / "virtual-camera-lab" / "unicorn_harness.py"
        spec = importlib.util.spec_from_file_location("uh", hp)
        uh = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(uh)
        h = uh.Harness(a.libmpr)
        OUT = uh.SCRATCH + 0x40000
        codes = set()
        for v in range(8):
            h.uc.mem_write(OUT, b"\xee")
            h.call(uh.GET_PIC_ASPECT, [v, OUT])
            codes.add(h.uc.mem_read(OUT, 1)[0])
        chk(codes <= {0, 2, 3},
            "D3 (dynamic) codec-aspect codes over VAspect 0..7 subset of {0,2,3} (no 3:2)",
            f"{sorted(codes)}")
    else:
        print("[skip] D3 dynamic check (unicorn or libmpr unavailable)")

    npass = sum(1 for ok, _, _ in checks if ok)
    for ok, label, detail in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {label}" + (f"   ({detail})" if detail else ""))
    print(f"\nETAP5: {npass}/{len(checks)} checks passed")
    return 0 if npass == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
