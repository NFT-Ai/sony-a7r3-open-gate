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
- [ ] Phase 2: library dependency/symbol map; Ghidra optional
- [ ] Phase 3: select a single function and determine ABI/dependencies
- [ ] Phase 4: controlled Unicorn/QEMU execution with hardware stubs and trace logs
- [ ] Phase 5: synthetic sensor model and differential tests
- [ ] Phase 6: hardware validation only with separate explicit approval

## Safety and provenance

Do not guess model or firmware version from filenames. Report strings as evidence only, not verified identity. Do not use A7 III firmware 4.04 patch offsets on A7R III. Preserve inherited upstream logs separately from our own observations. Do not write to the original flash dump.
