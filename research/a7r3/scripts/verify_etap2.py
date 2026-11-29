#!/usr/bin/env python3
# ==========================================================================
# OPIS PO POLSKU
# --------------------------------------------------------------------------
# ETAP 2 — bajtowy weryfikator struktur geometrii w av-cam.bin (16/16).
# E1: tablica trybow @0x63dd3140 = rekordy 24-bajtowe; rekord OG 3:2 3240x2160
#     ma flag==1, TAKI SAM jak 16:9 4K 3840x2160 (flag = klasa 4K, nie bramka OG).
# E2: tablica sensora @0x63e57db0 = grupy 4 par (W,H) [16:9,4:3,3:2,1:1];
#     pelny odczyt 3:2 = 7952x5304 == Open Gate (rowny 16:9 7952x4472).
# E3: obszar @0x637b15f4 to KOD (akcesory Thumb), nie tablica timingu (korekta H5).
# Uruchomienie: python3 verify_etap2.py --avcam <av-cam.bin>
# ==========================================================================
"""
ETAP 2 — reproducible, byte-level verifier of the geometry structures in av-cam.bin.

Proves the structural claims of ETAP 2 directly from the firmware bytes (no PR text taken
as evidence):

  E1  Mode/record table @ VA 0x63dd3140 is an array of 24-byte records
      {tag:u32, W_act:u32, H_act:u32, W_buf:u32, H_buf:u32, flag:u32}, laid out in
      period-7 variant groups; the OG 3:2 record 3240x2160 is present with flag==1,
      the SAME flag as the 16:9 4K record 3840x2160 (=> flag is a 4K/2160 class marker,
      not an Open-Gate gate).

  E2  Sensor aspect-ratio geometry table @ VA 0x63e57db0 is organised as groups of four
      (W,H) u16 pairs ordered [16:9, 4:3, 3:2, 1:1]. The full-readout group (g0) is
      {7952x4472, 7072x5304, 7952x5304, 5304x5304}; i.e. column 2 (3:2) of the full group
      is 7952x5304 == Open Gate, a peer of the cropped 16:9 7952x4472.

  E3  The region @ VA 0x637b15f4 is CODE (Thumb accessor functions ending in `bx lr`
      == 0x4770, using `add rX,pc` == 0x447b base-relative addressing), NOT a timing
      *table*. This corrects the earlier H5 label "timing register table @0x637b15f4".

Exit code 0 and "ETAP2: N/N checks passed" iff every check holds.

Usage:
  python3 verify_etap2.py --avcam <path/to/record-03/av-cam.bin>
"""
import argparse, struct, sys

BASE = 0x635C6000
AVCAM_DEFAULT = ("/Users/mario/Desktop/REA/a7rIII/analysis/2026-11-29-nflasha/"
                 "backup/files/record-03/av-cam.bin")

MODE_TABLE_VA = 0x63DD3140
SENSOR_VA     = 0x63E57DB0
CODE_VA       = 0x637B15F4


def va_off(va):  # av-cam.bin is a contiguous loader image: VA = file_off + BASE
    return va - BASE


def rec24(data, va):
    return struct.unpack_from("<6I", data, va_off(va))


def u16(data, va):
    return struct.unpack_from("<H", data, va_off(va))[0]


def pair(data, va):
    return struct.unpack_from("<HH", data, va_off(va))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--avcam", default=AVCAM_DEFAULT)
    a = ap.parse_args()
    data = open(a.avcam, "rb").read()

    checks = []  # (ok, label, detail)

    def chk(ok, label, detail=""):
        checks.append((bool(ok), label, detail))

    # ---- E1: mode/record table, 24-byte records, period-7 groups ----
    g0 = [rec24(data, MODE_TABLE_VA + i * 0x18) for i in range(7)]
    g1 = [rec24(data, MODE_TABLE_VA + 0xA8 + i * 0x18) for i in range(7)]
    chk(g0 == g1, "E1a mode table repeats with period 7 records (0xA8 bytes)",
        f"group0==group1: {g0 == g1}")

    # locate the OG and 16:9 4K records in group 0
    by_wh = {(r[1], r[2]): r for r in g0}
    og = by_wh.get((3240, 2160))
    uhd = by_wh.get((3840, 2160))
    chk(og is not None, "E1b OG 3:2 record 3240x2160 present", f"{og}")
    chk(uhd is not None, "E1c 16:9 4K record 3840x2160 present", f"{uhd}")
    if og and uhd:
        chk(og[5] == 1 and uhd[5] == 1,
            "E1d flag==1 for BOTH OG and 16:9 4K (flag = 4K/2160 class, not OG gate)",
            f"flag(OG)={og[5]} flag(UHD)={uhd[5]}")
        chk(og[4] == uhd[4] == 2160,
            "E1e OG and 16:9 4K share record height 2160 (OG is narrower, not taller)",
            f"H_buf OG={og[4]} UHD={uhd[4]}")
    # record is 24 bytes: field5 (flag) must be 0/1 for all 7
    chk(all(r[5] in (0, 1) for r in g0),
        "E1f flag field (offset +0x14) is boolean across the group",
        f"flags={[r[5] for r in g0]}")

    # ---- E2: sensor aspect table, groups of 4 pairs = [16:9,4:3,3:2,1:1] ----
    # g0 pairs begin at 0x63e57dbe (after the 1,0,0,0 marker at 0x63e57db8)
    SG0 = 0x63E57DBE
    groups = {}
    for gi, gva in enumerate([SG0, SG0 + 0x10, SG0 + 0x20, SG0 + 0x30]):
        groups[gi] = [pair(data, gva + 4 * j) for j in range(4)]

    def aspect_ok(grp):
        ars = [(w / h) if h else 0 for w, h in grp]
        want = [16 / 9, 4 / 3, 3 / 2, 1.0]
        return all(abs(a - b) < 0.02 for a, b in zip(ars, want))

    full = groups[0]
    chk(aspect_ok(full),
        "E2a full-readout group columns are [16:9, 4:3, 3:2, 1:1] by aspect",
        f"{full}")
    chk(full[0] == (7952, 4472), "E2b full 16:9 = 7952x4472", f"{full[0]}")
    chk(full[2] == (7952, 5304), "E2c full 3:2 (col2) = 7952x5304 == Open Gate", f"{full[2]}")
    chk(full[1] == (7072, 5304), "E2d full 4:3 = 7072x5304", f"{full[1]}")
    chk(full[3] == (5304, 5304), "E2e full 1:1 = 5304x5304", f"{full[3]}")
    # 3:2 uses the SAME width as 16:9 but the FULL height; 16:9 is the cropped one
    chk(full[2][0] == full[0][0] and full[2][1] > full[0][1],
        "E2f full 3:2 shares 16:9 width 7952 but taller (5304>4472): 16:9 is cropped",
        f"3:2={full[2]} 16:9={full[0]}")
    # the 4K and FHD classes also carry a real 3:2 column
    chk(aspect_ok(groups[2]) and groups[2][2] == (3840, 2560),
        "E2g 4K-class group = 3840x{2160,2880,2560,3840}; 3:2 col = 3840x2560",
        f"{groups[2]}")
    chk(aspect_ok(groups[3]) and groups[3][2] == (1616, 1080),
        "E2h FHD-class group 3:2 col = 1616x1080", f"{groups[3]}")

    # ---- E3: 0x637b15f4 region is CODE, not a timing table ----
    # function body starts at 0x637b15f8 after the 7952 literal at 0x637b15f4
    body = data[va_off(0x637B15F8):va_off(0x637B15F8) + 0x28]
    has_bxlr = b"\x70\x47" in body               # bx lr
    has_addpc = b"\x7b\x44" in body              # add r3, pc  (base-relative)
    chk(has_bxlr and has_addpc,
        "E3a 0x637b15f8 contains `add r3,pc` (0x447b) and `bx lr` (0x4770) => Thumb code",
        f"bx_lr={has_bxlr} add_pc={has_addpc}")
    # the literal at 0x637b15f4 is 7952 (0x1f10) consumed by nearby code, not a table cell
    chk(struct.unpack_from("<I", data, va_off(CODE_VA))[0] == 7952,
        "E3b literal pool @0x637b15f4 == 7952 (width constant used by the accessor)",
        f"{hex(struct.unpack_from('<I', data, va_off(CODE_VA))[0])}")

    # ---- report ----
    npass = sum(1 for ok, _, _ in checks if ok)
    for ok, label, detail in checks:
        mark = "PASS" if ok else "FAIL"
        print(f"[{mark}] {label}" + (f"   ({detail})" if detail else ""))
    print(f"\nETAP2: {npass}/{len(checks)} checks passed")
    return 0 if npass == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
