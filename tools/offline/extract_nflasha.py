#!/usr/bin/env python3
"""Preserve an nflasha dump and extract candidate FAT volumes, offline only.

Partition layout is an observed hypothesis for the supplied ILCE-7RM3 dump,
not a general Sony format specification. Never writes to the source image.
"""
import argparse
import hashlib
import json
import shutil
import struct
from pathlib import Path, PurePosixPath

from pyfatfs.PyFatFS import PyFatFS

EXPECTED = "6b1e4ffad41c500c677d96b895769bd2179bd86f727cf73cbb1e90dc22d609dc"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def copy_range(source, target, offset, size):
    if offset < 0 or size < 0 or offset + size > source.stat().st_size:
        raise ValueError("Requested range is outside source image")
    sha = hashlib.sha256()
    with source.open("rb") as src, target.open("xb") as dst:
        src.seek(offset)
        remaining = size
        while remaining:
            data = src.read(min(4 * 1024 * 1024, remaining))
            if not data:
                raise ValueError("Unexpected end of image")
            dst.write(data)
            sha.update(data)
            remaining -= len(data)
    target.chmod(0o444)
    if digest(target) != sha.hexdigest():
        raise ValueError(f"Copy verification failed: {target}")
    return sha.hexdigest()


def extract(source, out):
    out.mkdir(parents=True, exist_ok=False)
    n = source.stat().st_size
    if shutil.disk_usage(out).free < n * 3:
        raise ValueError("Need at least three image sizes of free disk space")
    report = {"source": str(source), "size": n, "target_model_user_confirmed": "ILCE-7RM3",
              "firmware_version": "unconfirmed", "errors": [], "partitions": [], "files": []}
    snapshot = out / "nflasha.bin"
    report["sha256"] = copy_range(source, snapshot, 0, n)
    if report["sha256"] != EXPECTED:
        raise ValueError("Image differs from the dump examined in this session")
    print("Verified complete nflasha copy:", report["sha256"], flush=True)
    with snapshot.open("rb") as stream:
        header = stream.read(512)
    if header[:8] != b"82461.00":
        raise ValueError("Unexpected header identifier")
    count = struct.unpack_from("<I", header, 8)[0]
    if not 0 < count <= (512 - 32) // 16:
        raise ValueError("Record count does not fit header")
    report["candidate_record_count"] = count
    partitions = out / "partitions"
    partitions.mkdir()
    end = 65536
    for index in range(count):
        offset, size, word2, word3 = struct.unpack_from("<IIII", header, 32 + index * 16)
        if offset != end or offset + size > n:
            raise ValueError("Unexpected partition bounds")
        end = offset + size
        record = {"record": index + 1, "offset": offset, "size": size,
                  "word2_unknown": word2, "word3_unknown": word3}
        report["partitions"].append(record)
        if not size:
            continue
        name = f"record-{index+1:02d}"
        image = partitions / f"{name}.bin"
        record["sha256"] = copy_range(snapshot, image, offset, size)
        with image.open("rb") as stream:
            boot = stream.read(512)
        record["first_16_bytes_hex"] = boot[:16].hex()
        label = boot[54:62]
        if label not in (b"FAT12   ", b"FAT16   ") or boot[510:512] != b"\x55\xaa":
            record["extraction"] = "raw image preserved; filesystem not identified"
            continue
        record["fat_label"] = label.decode("ascii").strip()
        bps = struct.unpack_from("<H", boot, 11)[0]
        sectors = struct.unpack_from("<H", boot, 19)[0] or struct.unpack_from("<I", boot, 32)[0]
        record["fat_volume_bytes"] = bps * sectors
        root = out / "files" / name
        root.mkdir(parents=True)
        file_count = 0
        try:
            with PyFatFS(str(image), read_only=True) as fat:
                record["root_entries"] = fat.listdir("/")
                for remote, dirs, files in fat.walk("/"):
                    relative = PurePosixPath(remote.lstrip("/"))
                    if ".." in relative.parts:
                        raise ValueError("Unsafe directory path")
                    folder = root.joinpath(*relative.parts)
                    folder.mkdir(parents=True, exist_ok=True)
                    for entry in files:
                        if entry.name in (".", "..") or "/" in entry.name or "\\" in entry.name:
                            raise ValueError("Unsafe file name")
                        remote_file = str(PurePosixPath(remote) / entry.name)
                        target = folder / entry.name
                        info = fat.getinfo(remote_file, namespaces=["details"])
                        item = {"record": index + 1, "path": remote_file,
                                "size": info.size, "local": str(target.relative_to(out))}
                        try:
                            sha = hashlib.sha256()
                            written = 0
                            with fat.openbin(remote_file, "r") as src, target.open("xb") as dst:
                                while data := src.read(1024 * 1024):
                                    dst.write(data)
                                    written += len(data)
                                    sha.update(data)
                            if written != info.size or digest(target) != sha.hexdigest():
                                raise ValueError("Extracted size or hash mismatch")
                            item["sha256"] = sha.hexdigest()
                            file_count += 1
                        except Exception as exc:
                            item["error"] = str(exc)
                            report["errors"].append({"record": index + 1, "path": remote_file, "error": str(exc)})
                        report["files"].append(item)
            record["extraction"] = "completed"
        except Exception as exc:
            record["extraction"] = "incomplete"
            report["errors"].append({"record": index + 1, "error": str(exc)})
        record["extracted_file_count"] = file_count
        print(name, record["fat_label"], file_count, "files", record["extraction"], flush=True)
    report["unmapped_tail"] = {"offset": end, "size": n - end,
                                "preserved_in": "nflasha.bin"}
    report["source_sha256_after"] = digest(source)
    report["snapshot_sha256_after"] = digest(snapshot)
    if report["source_sha256_after"] != EXPECTED or report["snapshot_sha256_after"] != EXPECTED:
        raise ValueError("Source or snapshot changed during extraction")
    (out / "manifest.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    rows = ["record\tsize\tsha256\tpath"]
    rows += [f"{f['record']}\t{f['size']}\t{f.get('sha256', 'ERROR')}\t{f['path']}" for f in report["files"]]
    (out / "files.tsv").write_text("\n".join(rows) + "\n")
    print("Files:", len(report["files"]), "Errors:", len(report["errors"]), flush=True)
    print("Source and copy match SHA256 after extraction.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    extract(args.source.resolve(), args.output.resolve())
