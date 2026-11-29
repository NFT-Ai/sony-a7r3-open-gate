# SONY VIRTUAL CAMERA LAB // PHASE 0

Offline, read-only investigation toolkit for a Sony camera flash dump. **Not a functioning camera emulator.** The presence of Sony libraries, device identifiers, sensor-mode symbols or experimental upstream kits does not prove that Open Gate or 10-bit recording works on this camera.

```text
╔══════════════════════════════════════════════════════╗
║  VIRTUAL CAMERA LAB // OFFLINE RESEARCH // NO PATCHES ║
╚══════════════════════════════════════════════════════╝
```

## Quick start

Requires Python 3.10+, no third-party dependencies:

```bash
python3 virtual-camera-lab/lab.py inspect /Users/mario/Sony-PMCA-RE/nflasha --out virtual-camera-lab/output/report.json
python3 -m unittest discover -s virtual-camera-lab/tests -v
```

Inspect a directory of already extracted filesystem files:

```bash
python3 virtual-camera-lab/lab.py scan /path/to/extracted-root --out virtual-camera-lab/output/files.json
```

This initial version:
- Reads file sizes, SHA-256 hashes, first bytes, candidate MBR/GPT partition entries and ext2/3/4 or FAT boot signatures without mounting or writing the dump.
- Scans extracted trees for ELF files and parses ELF class, endianness, architecture, entry point and program/section-header offsets; hashes each ELF.
- Does **not** extract partitions, load ARM code, invoke Sony functions, simulate hardware, or validate sensor modes.
- Never commits or uploads proprietary firmware or extracted contents.

## Roadmap

- [x] Phase 0: offline flash inventory, ELF identification, tests
- [ ] Phase 1: validated partition extraction and filesystem inventory (read-only)
- [x] Phase 2: library dependency/symbol map; Ghidra optional (see `research/a7r3/2026-11-29/`)
- [x] Phase 3: select single functions and determine ABI/dependencies
      (`FUN_0071dc00`, `SetBaseRecBufInitParam` — ABI resolved, Ghidra=ELF+0x10000)
- [~] Phase 4: controlled Unicorn execution with stubs + trace — **WORKING** for the two
      functions above (`unicorn_harness.py`, `tests/test_harness.py`); geometry path next
- [ ] Phase 5: synthetic sensor model and differential tests
- [ ] Phase 6: hardware validation only with separate explicit approval

### Phase 4 harness (component execution of real firmware)

```bash
# libmpr.so is proprietary and NOT committed — supply the local extraction path:
pip install unicorn capstone
python3 virtual-camera-lab/unicorn_harness.py /path/to/libmpr.so
python3 -m unittest discover -s virtual-camera-lab/tests -v   # harness tests skip if lib absent
```

Runs genuine ARM Thumb code from `libmpr.so` to *observe* what the firmware computes. Confirmed
by execution: the fps table `{24,24,25,30,50,60,100,120,200,240}`; that `SetBaseRecBufInitParam`
sets **frame rate** (record + S&Q), not image height; and that the real buffer-geometry builder
`FUN_0070b00c` accepts every height incl. full-sensor 3:2 (`7952×5304`) with **no height/aspect
cap** (`config this+0x14`: `+0xa0`=width, `+0xa8`=height). See
`research/a7r3/2026-11-29/H1-H2-OPEN-GATE.md` and `GEOMETRY-PIPELINE.md`.

The harness has a PLT/GOT resolver (operator new/memcpy/memset emulated, other imports stubbed)
and **strict return/error checking**: a call counts as clean only if it reaches the return
sentinel with no fault and within the instruction budget — faults are reported, never silently
treated as returns. This is still not a camera emulator and proves nothing about on-sensor timing
or encoder stability.

## Safety and provenance

Do not guess model or firmware version from filenames. Report strings as evidence only, not verified identity. Do not use A7 III firmware 4.04 patch offsets on A7R III. Preserve inherited upstream logs separately from our own observations. Do not write to the original flash dump.
