#!/usr/bin/env python3
"""Sony Virtual Camera Lab phase 0: read-only binary inspection (stdlib only)."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct

MACHINES = {3: "x86", 40: "ARM", 62: "x86-64", 183: "AArch64", 8: "MIPS"}
SECTOR = 512


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def elf_info(path):
    with open(path, "rb") as f:
        header = f.read(64)
    if len(header) < 20 or header[:4] != b"\x7fELF":
        return None
    bits = {1: 32, 2: 64}.get(header[4])
    endian = {1: "<", 2: ">"}.get(header[5])
    if bits is None or endian is None:
        return {"error": "invalid ELF identification"}
    required = 52 if bits == 32 else 64
    if len(header) < required:
        return {"error": "truncated ELF header"}
    machine = struct.unpack_from(endian + "H", header, 18)[0]
    entry_offset, phoff_offset, shoff_offset = ((24, 28, 32) if bits == 32 else (24, 32, 40))
    value_format = "I" if bits == 32 else "Q"
    return {
        "bits": bits,
        "endianness": "little" if endian == "<" else "big",
        "machine_id": machine,
        "machine": MACHINES.get(machine, "unknown"),
        "entry": struct.unpack_from(endian + value_format, header, entry_offset)[0],
        "program_headers_offset": struct.unpack_from(endian + value_format, header, phoff_offset)[0],
        "section_headers_offset": struct.unpack_from(endian + value_format, header, shoff_offset)[0],
    }


def inspect_dump(path):
    path = Path(path)
    size = path.stat().st_size
    with path.open("rb") as f:
        head = f.read(4096)
    partitions = []
    if len(head) >= 512 and head[510:512] == b"\x55\xaa":
        for index in range(4):
            item = head[446 + 16 * index:462 + 16 * index]
            ptype = item[4]
            lba, count = struct.unpack_from("<II", item, 8)
            if ptype and count:
                partitions.append({
                    "index": index + 1, "type_hex": f"0x{ptype:02x}",
                    "start_lba": lba, "sector_count": count,
                    "start_byte": lba * SECTOR,
                    "end_byte_exclusive": (lba + count) * SECTOR,
                    "within_file": (lba + count) * SECTOR <= size,
                })
    signatures = []
    if head[510:512] == b"\x55\xaa":
        signatures.append("MBR-compatible boot signature (not proof of partition table)")
    if head[512:520] == b"EFI PART":
        signatures.append("GPT header at LBA 1")
    if len(head) >= 1082 and head[1080:1082] == b"\x53\xef":
        signatures.append("ext-family superblock magic at byte 1080")
    if len(head) >= 90 and (head[54:62].startswith(b"FAT") or head[82:90].startswith(b"FAT")):
        signatures.append("FAT boot sector marker")
    return {
        "input": str(path), "size_bytes": size,
        "sha256": sha256_file(path), "first_64_bytes_hex": head[:64].hex(),
        "signatures_at_image_start": signatures,
        "mbr_candidates": partitions,
        "warning": "Partition entries are candidates only; no mount or filesystem extraction performed.",
    }


def scan_tree(root):
    root = Path(root)
    results = []
    for base, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = [d for d in dirs if not (Path(base) / d).is_symlink()]
        for name in sorted(files):
            path = Path(base) / name
            if path.is_symlink() or not path.is_file():
                continue
            try:
                info = elf_info(path)
                if info is not None:
                    results.append({
                        "path": str(path.relative_to(root)),
                        "size_bytes": path.stat().st_size,
                        "sha256": sha256_file(path),
                        "elf": info,
                    })
            except (OSError, ValueError) as error:
                results.append({"path": str(path.relative_to(root)), "error": str(error)})
    return {"root": str(root), "elf_files": results, "count": len(results)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("inspect", "scan"):
        cmd = sub.add_parser(name)
        cmd.add_argument("path", type=Path)
        cmd.add_argument("--out", type=Path, help="JSON output path")
    args = parser.parse_args()
    if args.command == "inspect" and not args.path.is_file():
        parser.error("inspect requires a regular file")
    if args.command == "scan" and not args.path.is_dir():
        parser.error("scan requires a directory")
    report = inspect_dump(args.path) if args.command == "inspect" else scan_tree(args.path)
    payload = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(payload, encoding="utf-8")
        print(f"Wrote {args.out}")
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
