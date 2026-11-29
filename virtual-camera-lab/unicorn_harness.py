#!/usr/bin/env python3
"""
Phase 4 — controlled component execution of REAL A7R III firmware code (libmpr.so)
in Unicorn, with hardware/log stubs and trace logging.

This runs genuine ARM Thumb functions extracted from the camera's libmpr.so to
*observe* what the firmware computes, WITHOUT touching the camera. It is a
component-level harness (per EMULATOR-IMPLEMENTATION-PLAN.md), not a full BIONZ X
emulator.

Address model (verified):
  - ELF symbol SetBaseRecBufInitParam lives at vaddr 0x3d952c (= file offset,
    because LOAD0 has p_vaddr == p_offset == 0).
  - Ghidra placed the same function at 0x3e952c, i.e. GHIDRA = ELF + 0x10000.
    All ELF vaddrs below are the real (file) addresses.

Functions exercised:
  - fps lookup     @ ELF 0x70dc00   returns DAT[0x70dc14][idx] for idx<10 else 30,
                                     table = {24,24,25,30,50,60,100,120,200,240}
  - SetBaseRecBufInitParam @ ELF 0x3d952c
        (RecLineInfo*, MovieRecConvParam*, ContentType, BaseRecBufferInitParam*)
        writes BaseRecBufferInitParam+0x24 = record fps,
               BaseRecBufferInitParam+0x28 = alternate (S&Q) fps.

Usage:
  python3 unicorn_harness.py /path/to/libmpr.so

libmpr.so is NOT committed (see .gitignore); supply the locally extracted copy.
"""
import sys
import struct

try:
    from unicorn import *
    from unicorn.arm_const import *
except ImportError:
    sys.exit("unicorn not installed: pip install unicorn capstone")

# ---- verified ELF vaddrs (== file offsets in LOAD0) ----
FPS_LOOKUP     = 0x70dc00   # FUN_0071dc00 (Ghidra) - 0x10000
SET_BASE_REC   = 0x3d952c   # MRecFltMgr_bni::SetBaseRecBufInitParam
LOG_STUB_1     = 0x7b0868   # FUN_007c0868 (Ghidra) - 0x10000  (log printf-like)
LOG_STUB_2     = 0x7b07e4   # FUN_007c07e4 (Ghidra) - 0x10000  (log int)
FPS_TABLE_PTR  = 0x70dc14   # literal holding &fps_table (0xaa6334)

EXPECTED_FPS = [24, 24, 25, 30, 50, 60, 100, 120, 200, 240]

# ---- memory map ----
IMG_BASE   = 0x00000000
IMG_SIZE   = 0x00d00000     # covers LOAD0 (code/rodata) + LOAD1 (rw data/bss)
LOAD1_FOFF = 0x00bcc028
LOAD1_VADDR = 0x00bd4028
LOAD1_FSIZE = 0x000263c8

SCRATCH    = 0x20000000     # inputs/outputs we craft
SCRATCH_SZ = 0x00100000
STACK_TOP  = 0x30000000
STACK_SZ   = 0x00100000


def align_down(x, a=0x1000): return x & ~(a - 1)
def align_up(x, a=0x1000):   return (x + a - 1) & ~(a - 1)


class Harness:
    def __init__(self, so_path):
        with open(so_path, "rb") as fh:
            self.data = fh.read()
        self.uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        self._map()
        self._install_stubs()
        self.stub_log_hits = 0

    def _map(self):
        uc = self.uc
        uc.mem_map(IMG_BASE, IMG_SIZE, UC_PROT_ALL)
        # LOAD0: file[0 : LOAD1_FOFF] at vaddr 0 (code + rodata, incl. fps table)
        uc.mem_write(IMG_BASE, self.data[0:LOAD1_FOFF])
        # LOAD1: rw data at its own vaddr
        uc.mem_write(LOAD1_VADDR, self.data[LOAD1_FOFF:LOAD1_FOFF + LOAD1_FSIZE])
        uc.mem_map(SCRATCH, SCRATCH_SZ, UC_PROT_ALL)
        uc.mem_map(STACK_TOP - STACK_SZ, STACK_SZ, UC_PROT_ALL)

    def _install_stubs(self):
        # Neutralise the logging helpers: on entry, return immediately (PC <- LR).
        def hook_code(uc, address, size, user):
            a = address & ~1
            if a in (LOG_STUB_1, LOG_STUB_2):
                self.stub_log_hits += 1
                lr = uc.reg_read(UC_ARM_REG_LR)
                uc.reg_write(UC_ARM_REG_PC, lr)   # simulate `bx lr`
        self.uc.hook_add(UC_HOOK_CODE, hook_code)

    def call(self, addr, args, stack_args=None, ret_timeout=5_000_000):
        """Call a Thumb function with AAPCS args (r0..r3 then stack)."""
        uc = self.uc
        regs = [UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3]
        for i, v in enumerate(args[:4]):
            uc.reg_write(regs[i], v & 0xffffffff)
        sp = align_down(STACK_TOP - 0x1000, 8)
        if stack_args:
            # Reserve 8-aligned space, then place args so [sp] holds the first.
            total = align_up(4 * len(stack_args), 8)
            sp -= total
            for i, v in enumerate(stack_args):
                uc.mem_write(sp + 4 * i, struct.pack("<I", v & 0xffffffff))
        uc.reg_write(UC_ARM_REG_SP, sp)
        ret_magic = 0x00000001        # thumb-tagged bogus return address -> stop here
        uc.reg_write(UC_ARM_REG_LR, ret_magic)
        try:
            uc.emu_start(addr | 1, ret_magic & ~1, timeout=ret_timeout, count=200000)
        except UcError:
            # emulation stops when PC reaches ret_magic (unmapped/aligned) — expected
            pass
        return uc.reg_read(UC_ARM_REG_R0)


def run_fps(h):
    print("== Test 1: fps lookup (real FUN_0071dc00) ==")
    ok = True
    for idx in range(0, 12):
        r = h.call(FPS_LOOKUP, [idx])
        exp = EXPECTED_FPS[idx] if idx < 10 else 30
        tag = "ok" if r == exp else "MISMATCH"
        if r != exp:
            ok = False
        print(f"   fps_lookup({idx:2d}) -> {r:3d}   (expected {exp:3d})  [{tag}]")
    print(f"   result: {'PASS' if ok else 'FAIL'}\n")
    return ok


def run_setbase(h):
    print("== Test 2: SetBaseRecBufInitParam (real firmware) ==")
    uc = h.uc
    THIS      = SCRATCH + 0x000
    RECLINE   = SCRATCH + 0x100
    CONVPARAM = SCRATCH + 0x1000
    OUTPARAM  = SCRATCH + 0x8000

    content_type = 7  # arbitrary ContentType value we also put in RecLineInfo[+8]

    def test_case(name, fps_idx, alt_fps, flag7, flag5):
        # zero regions
        uc.mem_write(THIS, b"\x00" * 0x40)
        uc.mem_write(RECLINE, b"\x00" * 0x200)
        uc.mem_write(CONVPARAM, b"\x00" * 0x200)
        uc.mem_write(OUTPARAM, b"\x00" * 0x40)
        # this+0x20 -> a readable dummy log handle (points into scratch)
        uc.mem_write(THIS + 0x20, struct.pack("<I", SCRATCH + 0x200))
        # RecLineInfo: count=1; entry0 at +0: [+0]=count, [+4]=index, [+8]=ContentType,
        #   byte[+0x1c]=flag7, byte[+0x1d]=flag5  (loop stride 0x88, i.e. 0x22 ints)
        uc.mem_write(RECLINE + 0x00, struct.pack("<I", 1))            # count
        uc.mem_write(RECLINE + 0x04, struct.pack("<I", 0))           # index -> convparam row 0
        uc.mem_write(RECLINE + 0x08, struct.pack("<I", content_type))
        uc.mem_write(RECLINE + 0x1c, bytes([flag7 & 0xff]))
        uc.mem_write(RECLINE + 0x1d, bytes([flag5 & 0xff]))
        # MovieRecConvParam row 0 (stride 0x14c): +0x74 = fps index, +0xb8 = alt fps (u16)
        uc.mem_write(CONVPARAM + 0x74, struct.pack("<I", fps_idx))
        uc.mem_write(CONVPARAM + 0xb8, struct.pack("<H", alt_fps))
        # call: r0=this, r1=RecLineInfo, r2=MovieRecConvParam, r3=ContentType, [sp]=OutParam
        h.call(SET_BASE_REC, [THIS, RECLINE, CONVPARAM, content_type],
               stack_args=[OUTPARAM])
        v24 = struct.unpack("<I", uc.mem_read(OUTPARAM + 0x24, 4))[0]
        v28 = struct.unpack("<I", uc.mem_read(OUTPARAM + 0x28, 4))[0]
        exp24 = EXPECTED_FPS[fps_idx] if fps_idx < 10 else 30
        # +0x28 = convparam+0xb8 only when (flag7 != 0 and flag5 == 0), else = +0x24
        exp28 = alt_fps if (flag7 != 0 and flag5 == 0) else exp24
        ok = (v24 == exp24 and v28 == exp28)
        print(f"   {name}")
        print(f"      in : fps_idx={fps_idx} (->{exp24}fps) alt={alt_fps} flag7={flag7} flag5={flag5}")
        print(f"      out: +0x24(record fps)={v24}  +0x28(alt fps)={v28}   "
              f"[{'ok' if ok else 'MISMATCH exp %d/%d' % (exp24, exp28)}]")
        return ok

    ok = True
    ok &= test_case("A: 30p normal (no S&Q)",      fps_idx=3, alt_fps=120, flag7=0, flag5=0)
    ok &= test_case("B: 24p record, S&Q 120 capture", fps_idx=0, alt_fps=120, flag7=1, flag5=0)
    ok &= test_case("C: 60p record, flag5 masks alt",  fps_idx=5, alt_fps=240, flag7=1, flag5=1)
    print(f"   stub log calls intercepted: {h.stub_log_hits}")
    print(f"   result: {'PASS' if ok else 'FAIL'}\n")
    return ok


def main():
    if len(sys.argv) < 2:
        sys.exit("usage: unicorn_harness.py /path/to/libmpr.so")
    h = Harness(sys.argv[1])
    print(f"loaded {len(h.data):,} bytes; mapped LOAD0@0x0, LOAD1@0x{LOAD1_VADDR:x}\n")
    t1 = run_fps(h)
    t2 = run_setbase(h)
    print("=" * 56)
    print(f"SUMMARY: fps_lookup={'PASS' if t1 else 'FAIL'}  "
          f"SetBaseRecBufInitParam={'PASS' if t2 else 'FAIL'}")
    sys.exit(0 if (t1 and t2) else 1)


if __name__ == "__main__":
    main()
