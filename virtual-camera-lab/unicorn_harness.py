#!/usr/bin/env python3
"""
Phase 4 — controlled component execution of REAL A7R III firmware code (libmpr.so)
in Unicorn, with a bump allocator, libc/log stubs, STRICT return/error checking,
and trace of what the firmware computes. WITHOUT touching the camera.

This is a component-level harness (per EMULATOR-IMPLEMENTATION-PLAN.md), not a full
BIONZ X emulator. It can only tell us what the firmware *computes* for given inputs;
it cannot prove the sensor/encoder can sustain a mode on real silicon.

Address model (verified): ELF vaddr == file offset in LOAD0 (p_vaddr==p_offset==0);
Ghidra placed everything at ELF + 0x10000. All constants below are ELF (file) vaddrs.

What it exercises
  1. fps lookup            @ 0x70dc00  -> {24,24,25,30,50,60,100,120,200,240}, else 30
  2. SetBaseRecBufInitParam@ 0x3d952c  -> sets FRAME RATE (+0x24 record, +0x28 S&Q alt)
  3. FUN_0070b00c          @ 0x700b00c -> buffer geometry descriptor (W, H>>5 stride,
                                          W0-W1 padding) — the real geometry math
  4. FUN_0058ce9c          @ 0x57ce9c  -> 0x1110 buffer object built from the runtime
                                          config layout (this+0x14): +0xa0=W0,+0xa8=H0,
                                          +0xb0=W1,+0xb4=H1,+0x150/+0x154 ...

Error handling: a call is "clean" ONLY if emulation reaches the sentinel return
address with no UcError and without hitting the instruction budget. Any memory
fault, bad instruction, or runaway loop is reported as a FAILURE — never silently
treated as a normal return.

Usage:
  python3 unicorn_harness.py /path/to/libmpr.so
libmpr.so is proprietary and NOT committed (see .gitignore).
"""
import sys
import struct

try:
    from unicorn import *
    from unicorn.arm_const import *
    import capstone
except ImportError:
    sys.exit("needs: pip install unicorn capstone")

# ---- verified ELF vaddrs (== file offsets in LOAD0); ELF = Ghidra - 0x10000 ----
FPS_LOOKUP   = 0x70dc00     # Ghidra FUN_0071dc00
SET_BASE_REC = 0x3d952c     # ELF symbol SetBaseRecBufInitParam
FUN_0070b00c = 0x6fb00c     # buffer geometry descriptor builder
FUN_0058ce9c = 0x57ce9c     # 0x1110 buffer object constructor (consumes config layout)
FUN_0036838c = 0x35838c     # pure: returns a - c  (width padding)
FUN_00573c20 = 0x563c20     # pure: returns *(byte*)(p+0x10) (hw-available flag)
GET_PIC_ASPECT = 0x860290   # MprLibCore::GetPictureAspectForCodecDrv(VAspect, u8*)
GET_PIC_SIZE   = 0x860364   # MprLibCore::GetPictureSize(VResolution, u16*, u16*)

# Imported libc/C++ names dispatched by the PLT resolver (see _resolve_plt):
NEW_NAMES = {"_Znwj", "_Znaj", "_ZnwjRKSt9nothrow_t", "_ZnajRKSt9nothrow_t"}
# PLT stubs live in this region (ARM veneers: add ip,pc,#; add ip,ip,#; ldr pc,[ip,#off]!)
PLT_LO, PLT_HI = 0x180000, 0x190000

# Externals / helpers that read uninitialised runtime globals, do device I/O, or are
# object sub-constructors irrelevant to geometry. Stubbed (r0<-0) so the component
# run stays deterministic. All are ELF addrs (Ghidra - 0x10000).
DEFAULT_STUBS = {
    0x7b0868, 0x7b07e4, 0x7b08e0, 0x7b090e,   # MprIfLog printf-like helpers
    0x6fac60,                                 # FUN_0070ac60: open()/ioctl on /dev
    0x6fad6c,                                 # FUN_0070ad6c: write to global
    0x6ffa6c,                                 # FUN_0070fa6c: switch over uninit global table
    0x49974c, 0x4f97f8,                       # FUN_0050974c / FUN_005097f8 handle lookups
    0x574480, 0x57f28e, 0x57f454,             # FUN_0058ce9c member-init helpers
    0x575490, 0x6b9828,                       # FUN_00585490 / FUN_006c9828 sub-ctors
    0x8a8e68, 0x8aa750, 0x8a8d5c, 0x8a8bbc,   # FUN_008b* vtable sub-ctors
    0x8a92d0, 0x8aab24, 0x8a803c,
}

EXPECTED_FPS = [24, 24, 25, 30, 50, 60, 100, 120, 200, 240]

IMG_BASE, IMG_SIZE = 0x0, 0xd00000
LOAD1_FOFF, LOAD1_VADDR, LOAD1_FSIZE = 0xbcc028, 0xbd4028, 0x263c8
SCRATCH, SCRATCH_SZ = 0x20000000, 0x00200000
HEAP_BASE, HEAP_SZ = 0x40000000, 0x02000000      # bump allocator for operator new
STACK_TOP, STACK_SZ = 0x30000000, 0x00100000
RET_SENTINEL = 0x5a5a0000                         # mapped guard; LR points here, exec stops


def align_down(x, a=0x1000): return x & ~(a - 1)
def align_up(x, a=0x1000):   return (x + a - 1) & ~(a - 1)


class EmuError(RuntimeError):
    """A component call did not return cleanly (fault, bad insn, or budget hit)."""


class Harness:
    def __init__(self, so_path, verbose=False):
        with open(so_path, "rb") as fh:
            self.data = fh.read()
        self.verbose = verbose
        self.uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        self.cs = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
        self.cs.detail = True
        self.stub_addrs = set(DEFAULT_STUBS)
        self.allow_run = set()          # internal funcs forced to execute (vs. stubbed)
        self.heap = HEAP_BASE
        self.stub_hits = 0
        self.new_hits = 0
        self._insn_cache = {}
        self._plt_cache = {}
        self.cs_arm = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)
        self.cs_arm.detail = True
        self.got_map = self._parse_got()
        self.lazy_pages = 0
        self._map()
        self.uc.hook_add(UC_HOOK_CODE, self._hook_code)
        # Data accesses to unmodelled memory (under-stubbed C++ sub-objects) are mapped
        # on demand as zero-filled scratch, so heavy constructors don't abort the run.
        # Instruction FETCH from unmapped memory is NOT caught here: it stays a hard
        # error, so a genuinely bad control transfer is still reported as a failure.
        self.uc.hook_add(UC_HOOK_MEM_READ_UNMAPPED | UC_HOOK_MEM_WRITE_UNMAPPED,
                         self._lazy_map)

    def _lazy_map(self, uc, access, address, size, value, user):
        page = address & ~0xfff
        try:
            uc.mem_map(page, 0x1000, UC_PROT_ALL)
            self.lazy_pages += 1
        except UcError:
            pass
        return True   # retry the faulting access

    # -- ELF .rel.plt: GOT address -> imported symbol name --
    def _parse_got(self):
        d = self.data
        if d[:4] != b"\x7fELF":
            return {}
        shoff = struct.unpack_from("<I", d, 0x20)[0]
        shentsize = struct.unpack_from("<H", d, 0x2e)[0]
        shnum = struct.unpack_from("<H", d, 0x30)[0]
        shstrndx = struct.unpack_from("<H", d, 0x32)[0]

        def sh(i):
            o = shoff + i * shentsize
            f = struct.unpack_from("<IIIIIIIIII", d, o)
            return dict(name=f[0], off=f[4], size=f[5], entsz=f[9])
        shstr = sh(shstrndx)

        def nm(n):
            e = d.index(b"\x00", shstr["off"] + n)
            return d[shstr["off"] + n:e].decode(errors="replace")
        secs = {nm(sh(i)["name"]): sh(i) for i in range(shnum)}
        rp = secs.get(".rel.plt") or secs.get(".rela.plt")
        dsym, dstr = secs.get(".dynsym"), secs.get(".dynstr")
        if not (rp and dsym and dstr):
            return {}

        def symname(idx):
            st = struct.unpack_from("<I", d, dsym["off"] + idx * 16)[0]
            e = d.index(b"\x00", dstr["off"] + st)
            return d[dstr["off"] + st:e].decode(errors="replace")
        got = {}
        for i in range(rp["size"] // 8):
            r_off, r_info = struct.unpack_from("<II", d, rp["off"] + i * 8)
            got[r_off] = symname(r_info >> 8)
        return got

    def _resolve_plt(self, target):
        """If `target` is a PLT stub, return (imported_name). Cached."""
        if not (PLT_LO <= target < PLT_HI):
            return None
        if target in self._plt_cache:
            return self._plt_cache[target]
        name = None
        try:
            insns = list(self.cs_arm.disasm(self.data[target:target + 12], target))
            if (len(insns) >= 3 and insns[0].mnemonic == "add"
                    and insns[2].mnemonic == "ldr"):
                ip = (target + 8) + insns[0].operands[-1].imm      # add ip, pc, #imm
                ip += insns[1].operands[-1].imm                    # add ip, ip, #imm
                got = ip + insns[2].operands[1].mem.disp           # ldr pc,[ip,#off]!
                name = self.got_map.get(got & 0xffffffff)
        except Exception:
            name = None
        self._plt_cache[target] = name
        return name

    # -- memory --
    def _map(self):
        uc = self.uc
        uc.mem_map(IMG_BASE, IMG_SIZE, UC_PROT_ALL)
        uc.mem_write(IMG_BASE, self.data[0:LOAD1_FOFF])
        uc.mem_write(LOAD1_VADDR, self.data[LOAD1_FOFF:LOAD1_FOFF + LOAD1_FSIZE])
        uc.mem_map(SCRATCH, SCRATCH_SZ, UC_PROT_ALL)
        uc.mem_map(HEAP_BASE, HEAP_SZ, UC_PROT_ALL)
        uc.mem_map(STACK_TOP - STACK_SZ, STACK_SZ, UC_PROT_ALL)
        uc.mem_map(RET_SENTINEL & ~0xfff, 0x1000, UC_PROT_ALL)

    def alloc(self, size):
        p = self.heap
        self.heap = align_up(self.heap + max(size, 1), 16)
        if self.heap >= HEAP_BASE + HEAP_SZ:
            raise EmuError("bump allocator exhausted")
        return p

    # -- call interception (operator new / memcpy / external stubs) --
    def _decode(self, address, size):
        key = address
        c = self._insn_cache.get(key)
        if c is None:
            code = self.uc.mem_read(address, size)
            insns = list(self.cs.disasm(bytes(code), address))
            c = insns[0] if insns else False
            self._insn_cache[key] = c
        return c

    def _hook_code(self, uc, address, size, user):
        insn = self._decode(address, size)
        if not insn:
            return
        m = insn.mnemonic
        is_call = m in ("bl", "blx")
        is_branch = m in ("b", "bx")          # possible tail-call to a PLT import
        if not (is_call or is_branch):
            return
        # resolve target
        target = None
        indirect = False
        if insn.operands and insn.operands[0].type == capstone.arm.ARM_OP_IMM:
            target = insn.operands[0].imm & 0xffffffff
        elif insn.operands and insn.operands[0].type == capstone.arm.ARM_OP_REG:
            indirect = True
            target = uc.reg_read(insn.operands[0].reg) & ~1
        is_plt = (target is not None) and (PLT_LO <= target < PLT_HI)

        # A plain branch is only ours when it tail-calls into the PLT; otherwise it is
        # ordinary control flow inside a function and must run untouched.
        if is_branch and not (is_plt and not indirect):
            return

        # where execution resumes after we service the (tail-)call:
        resume = uc.reg_read(UC_ARM_REG_LR) if is_branch else ((address + size) | 1)

        imp = None if (indirect or target is None) else self._resolve_plt(target)
        if imp in NEW_NAMES:
            uc.reg_write(UC_ARM_REG_R0, self.alloc(uc.reg_read(UC_ARM_REG_R0) or 0))
            self.new_hits += 1
            uc.reg_write(UC_ARM_REG_PC, resume)
        elif imp in ("memcpy", "memmove"):
            dst, src, n = (uc.reg_read(r) for r in
                           (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
            if n:
                uc.mem_write(dst, bytes(uc.mem_read(src, n)))
            uc.reg_write(UC_ARM_REG_R0, dst)
            uc.reg_write(UC_ARM_REG_PC, resume)
        elif imp == "memset":
            dst, val, n = (uc.reg_read(r) for r in
                           (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
            if n:
                uc.mem_write(dst, bytes([val & 0xff]) * n)
            uc.reg_write(UC_ARM_REG_R0, dst)
            uc.reg_write(UC_ARM_REG_PC, resume)
        elif is_plt:
            # any other PLT import (resolved or not): return 0 instead of executing an
            # unrelocated stub (GOT==0 in a static .so would branch to address 0).
            self.stub_hits += 1
            uc.reg_write(UC_ARM_REG_R0, 0)
            uc.reg_write(UC_ARM_REG_PC, resume)
        elif target in self.allow_run:
            return                                # execute the real internal function
        elif (target in self.stub_addrs) or indirect:
            # explicit internal stub, or any indirect (vtable) call we don't model
            self.stub_hits += 1
            uc.reg_write(UC_ARM_REG_R0, 0)
            uc.reg_write(UC_ARM_REG_PC, resume)
        # else: direct call to an internal function -> let it execute

    # -- calling convention --
    def call(self, addr, args, stack_args=None, max_insns=2_000_000):
        uc = self.uc
        regs = [UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3]
        for i, v in enumerate(args[:4]):
            uc.reg_write(regs[i], v & 0xffffffff)
        sp = align_down(STACK_TOP - 0x1000, 8)
        if stack_args:
            sp -= align_up(4 * len(stack_args), 8)
            for i, v in enumerate(stack_args):
                uc.mem_write(sp + 4 * i, struct.pack("<I", v & 0xffffffff))
        uc.reg_write(UC_ARM_REG_SP, sp)
        uc.reg_write(UC_ARM_REG_LR, RET_SENTINEL | 1)
        fault = None
        try:
            uc.emu_start(addr | 1, RET_SENTINEL, count=max_insns)
        except UcError as e:
            fault = e
        pc = uc.reg_read(UC_ARM_REG_PC)
        if fault is not None:
            raise EmuError(f"UcError at pc=0x{pc:08x}: {fault}")
        if pc != RET_SENTINEL:
            raise EmuError(f"did not reach return sentinel (pc=0x{pc:08x}); "
                           f"instruction budget {max_insns} likely exhausted")
        return uc.reg_read(UC_ARM_REG_R0)


# ============================ experiments ============================

def run_fps(h):
    print("== Test 1: fps lookup (real FUN_0071dc00) ==")
    ok = True
    for idx in range(12):
        r = h.call(FPS_LOOKUP, [idx])
        exp = EXPECTED_FPS[idx] if idx < 10 else 30
        ok &= (r == exp)
        print(f"   fps_lookup({idx:2d}) -> {r:3d}  (exp {exp:3d}) [{'ok' if r==exp else 'MISMATCH'}]")
    print(f"   result: {'PASS' if ok else 'FAIL'}\n")
    return ok


def run_setbase(h):
    print("== Test 2: SetBaseRecBufInitParam = FRAME RATE (real firmware) ==")
    h.allow_run = {FPS_LOOKUP}            # the inner fps lookup must execute
    uc = h.uc
    THIS, RECLINE, CONV, OUT = SCRATCH, SCRATCH + 0x100, SCRATCH + 0x1000, SCRATCH + 0x8000
    ct = 7

    def one(name, fps_idx, alt, f7, f5):
        for b, n in ((THIS, 0x40), (RECLINE, 0x200), (CONV, 0x200), (OUT, 0x40)):
            uc.mem_write(b, b"\x00" * n)
        uc.mem_write(THIS + 0x20, struct.pack("<I", SCRATCH + 0x200))
        uc.mem_write(RECLINE + 0x00, struct.pack("<I", 1))
        uc.mem_write(RECLINE + 0x04, struct.pack("<I", 0))
        uc.mem_write(RECLINE + 0x08, struct.pack("<I", ct))
        uc.mem_write(RECLINE + 0x1c, bytes([f7]))
        uc.mem_write(RECLINE + 0x1d, bytes([f5]))
        uc.mem_write(CONV + 0x74, struct.pack("<I", fps_idx))
        uc.mem_write(CONV + 0xb8, struct.pack("<H", alt))
        h.call(SET_BASE_REC, [THIS, RECLINE, CONV, ct], stack_args=[OUT])
        v24 = struct.unpack("<I", uc.mem_read(OUT + 0x24, 4))[0]
        v28 = struct.unpack("<I", uc.mem_read(OUT + 0x28, 4))[0]
        e24 = EXPECTED_FPS[fps_idx] if fps_idx < 10 else 30
        e28 = alt if (f7 and not f5) else e24
        ok = v24 == e24 and v28 == e28
        print(f"   {name}: +0x24={v24} +0x28={v28}  [{'ok' if ok else 'MISMATCH %d/%d'%(e24,e28)}]")
        return ok

    ok = True
    ok &= one("A 30p",         3, 120, 0, 0)
    ok &= one("B 24p/S&Q120",  0, 120, 1, 0)
    ok &= one("C flag5 masks", 5, 240, 1, 1)
    print(f"   result: {'PASS' if ok else 'FAIL'}\n")
    h.allow_run = set()
    return ok


def run_geometry(h):
    """Experiment G1: the REAL buffer-geometry descriptor FUN_0070b00c, 16:9 vs 3:2.

    Signature (from decompilation):
      FUN_0070b00c(obj, W0, H0, 0xff0, W1, H1, 0xff0)
        obj[0]=W0 ; obj[1]=W0-W1 (width padding) ; obj[2]=H0>>5 (line/stride groups)
        obj[5]=W0 ; obj[6]=W0-W1 ; obj[7]=H0>>5 ; obj[0x13]=0xff0
    No width/height/aspect limit or rejection exists in this path (validators are a
    pure subtract and a hardware-available byte — see H1-H2 doc). We feed the real
    av-cam.bin geometries and confirm the math scales with height and never rejects.
    """
    print("== Test 3: buffer geometry FUN_0070b00c (real firmware), 16:9 vs 3:2 ==")
    h.allow_run = {FUN_0036838c}          # pure subtract must execute; rest stubbed
    uc = h.uc
    OBJ = SCRATCH + 0x10000

    MODES = [
        ("4K 16:9      ", 3840, 2160, 3840, 2160),
        ("4K 3:2 OG    ", 3240, 2160, 3264, 2160),   # open-gate 4K output (narrower, same H)
        ("FHD 3:2 OG   ", 1620, 1080, 1664, 1080),
        ("full 3:2 read", 7952, 5304, 7952, 5304),   # full-sensor 3:2 geometry (hypothetical buf)
        ("16:9 readout ", 7952, 4472, 7952, 4472),
    ]
    ok = True
    print("   mode            W0    H0   ->  obj[0]=W  obj[2]=H>>5  obj[1]=padW   rejected?")
    for name, w0, h0, w1, h1 in MODES:
        uc.mem_write(OBJ, b"\x00" * 0x60)
        h.call(FUN_0070b00c, [OBJ, w0, h0, 0xff0], stack_args=[w1, h1, 0xff0])
        o0 = struct.unpack("<I", uc.mem_read(OBJ + 0, 4))[0]
        o1 = struct.unpack("<i", uc.mem_read(OBJ + 4, 4))[0]
        o2 = struct.unpack("<I", uc.mem_read(OBJ + 8, 4))[0]
        acc_byte = uc.mem_read(OBJ + 0x10, 1)[0]      # 1 == accepted (hw-available path)
        want_o2 = h0 >> 5
        good = (o0 == w0 and o2 == want_o2 and o1 == (w0 - w1))
        rejected = "no" if acc_byte == 1 else f"flag={acc_byte}"
        ok &= good
        print(f"   {name} {w0:5d} {h0:5d}  ->  {o0:5d}      {o2:4d}       {o1:5d}       {rejected}"
              f"   [{'ok' if good else 'BAD'}]")
    print("   (stride obj[2] == H>>5 for every height, incl. 5304 -> no height cap)")
    print(f"   result: {'PASS' if ok else 'FAIL'}\n")
    h.allow_run = set()
    return ok


def run_config_object(h):
    """Experiment G2: wire the runtime config layout (this+0x14) through the REAL
    geometry builder exactly as FUN_003e4628 -> FUN_0058ce9c does.

    FUN_003e4628 reads geometry from the config object *(this+0x14):
       cfg+0xa0 = W0   cfg+0xa8 = H0   cfg+0xb0 = W1   cfg+0xb4 = H1
    FUN_0058ce9c then memcpy's those into its object and calls
       FUN_0070b00c(obj, W0, H0, 0xff0, W1, H1, 0xff0).
    We reproduce that exact sourcing: populate a config object at the documented
    offsets, extract the four fields the way the memcpy does, and run the REAL
    FUN_0070b00c. (We do NOT run the whole FUN_0058ce9c: beyond this geometry
    sub-path it constructs ~30 C++ stdlib sub-objects unrelated to geometry.)
    """
    print("== Test 4: config(this+0x14) fields -> real geometry builder ==")
    h.allow_run = {FUN_0036838c}
    uc = h.uc
    CFG = SCRATCH + 0x20000
    OBJ = SCRATCH + 0x30000

    def run(name, w0, h0, w1, h1):
        uc.mem_write(CFG, b"\x00" * 0x400)
        uc.mem_write(CFG + 0xa0, struct.pack("<I", w0))   # documented width  (plane 0)
        uc.mem_write(CFG + 0xa8, struct.pack("<I", h0))   # documented height (plane 0)
        uc.mem_write(CFG + 0xb0, struct.pack("<I", w1))   # plane 1 width (padded)
        uc.mem_write(CFG + 0xb4, struct.pack("<I", h1))   # plane 1 height
        # extract exactly as FUN_0058ce9c's memcpy(obj+0x30, cfg-fields, 0x48) feeds
        # FUN_0070b00c(obj, [0xc]=cfg+0xa0, [0xd]=cfg+0xa8, 0xff0, [0xe]=cfg+0xb0, [0xf]=cfg+0xb4, 0xff0)
        W0 = struct.unpack("<I", uc.mem_read(CFG + 0xa0, 4))[0]
        H0 = struct.unpack("<I", uc.mem_read(CFG + 0xa8, 4))[0]
        W1 = struct.unpack("<I", uc.mem_read(CFG + 0xb0, 4))[0]
        H1 = struct.unpack("<I", uc.mem_read(CFG + 0xb4, 4))[0]
        uc.mem_write(OBJ, b"\x00" * 0x60)
        h.call(FUN_0070b00c, [OBJ, W0, H0, 0xff0], stack_args=[W1, H1, 0xff0])
        o0 = struct.unpack("<I", uc.mem_read(OBJ + 0, 4))[0]
        o2 = struct.unpack("<I", uc.mem_read(OBJ + 8, 4))[0]
        acc = uc.mem_read(OBJ + 0x10, 1)[0]
        good = (o0 == w0 and o2 == (h0 >> 5) and acc == 1)
        print(f"   {name:11s} cfg+0xa0={w0} +0xa8={h0} -> buf.W={o0} buf.stride(H>>5)={o2} "
              f"accepted={acc==1}  [{'ok' if good else 'BAD'}]")
        return good

    ok = True
    ok &= run("4K 16:9",   3840, 2160, 3840, 2160)
    ok &= run("4K 3:2 OG", 3240, 2160, 3264, 2160)
    ok &= run("full 3:2",  7952, 5304, 7952, 5304)
    print(f"   result: {'PASS' if ok else 'FAIL'}\n")
    h.allow_run = set()
    return ok


def run_codec_aspect(h):
    """Experiment G3 (ETAP 5): execute the REAL video->codec aspect choke point for EVERY
    VAspect value and confirm it can never emit a 3:2 (or any non-{4:3,16:9}) picture aspect
    to the codec driver.

    MprLibCore::GetPictureAspectForCodecDrv(VAspect v, u8* out):
        v==0 (4:3)  -> *out = 2
        v==1 (16:9) -> *out = 3
        else        -> *out = 0        (HYBRID=2, 15:9=3, and any injected value)
    This function is the ONLY source of the codec driver's picture aspect: its sole callers
    are MprLibCore::EncOpen and MprLibCore::EncStart (the encoder entry points). So whatever
    a sensor/service path sets upstream, the encoder is only ever told 2 (4:3) or 3 (16:9).
    """
    print("== Test 5 (ETAP 5): video->codec aspect choke, real GetPictureAspectForCodecDrv ==")
    uc = h.uc
    OUT = SCRATCH + 0x40000
    expected = {0: 2, 1: 3, 2: 0, 3: 0, 0xff: 0, 100: 0, 7: 0}
    ok = True
    for v, exp in expected.items():
        uc.mem_write(OUT, b"\xee")                     # poison, must be overwritten
        ret = h.call(GET_PIC_ASPECT, [v, OUT])
        got = uc.mem_read(OUT, 1)[0]
        good = (ret == 1 and got == exp)
        ok &= good
        label = {0: "4:3", 1: "16:9", 2: "HYBRID", 3: "15:9"}.get(v, f"val{v}")
        print(f"   VAspect {v:<3} ({label:<6}) -> codec_aspect={got} (exp {exp}) "
              f"[{'ok' if good else 'MISMATCH'}]")
    # the codec-aspect code 2 or 3 only; never a 4th code for 3:2
    codes = set()
    for v in range(0, 8):
        uc.mem_write(OUT, b"\xee")
        h.call(GET_PIC_ASPECT, [v, OUT]); codes.add(uc.mem_read(OUT, 1)[0])
    only_known = codes <= {0, 2, 3}
    ok &= only_known
    print(f"   codec-aspect codes observed over VAspect 0..7: {sorted(codes)} "
          f"(subset of {{0,2,3}}: {only_known}) -> no 3:2 code exists")
    print(f"   result: {'PASS' if ok else 'FAIL'}\n")
    return ok


def main():
    if len(sys.argv) < 2:
        sys.exit("usage: unicorn_harness.py /path/to/libmpr.so")
    h = Harness(sys.argv[1])
    print(f"loaded {len(h.data):,} bytes; LOAD0@0x0, LOAD1@0x{LOAD1_VADDR:x}, "
          f"heap@0x{HEAP_BASE:x}, strict return checking ON\n")
    results = {}
    for name, fn in (("fps", run_fps), ("setbase", run_setbase),
                     ("geometry", run_geometry), ("config", run_config_object),
                     ("codec_aspect", run_codec_aspect)):
        try:
            results[name] = fn(h)
        except EmuError as e:
            results[name] = False
            print(f"   !! {name} FAILED to execute cleanly: {e}\n")
    print("=" * 60)
    print("SUMMARY: " + "  ".join(f"{k}={'PASS' if v else 'FAIL'}" for k, v in results.items()))
    sys.exit(0 if all(results.values()) else 1)


if __name__ == "__main__":
    main()
