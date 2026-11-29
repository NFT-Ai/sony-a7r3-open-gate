#!/usr/bin/env python3
"""Extract regular files from an ext filesystem; record links/devices as metadata.

Source is opened rb. No mounting, symlink creation, device creation or execution.
Requires Python 3.14 and dissect.extfs 3.15 (see requirements-extfs.txt).
"""
import argparse
import hashlib
import json
import stat
from pathlib import Path

from dissect.extfs import ExtFS


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def extract(source, output):
    output.mkdir(parents=True, exist_ok=False)
    before = sha256(source)
    entries, errors, visited = [], [], set()
    root = output / "files"
    root.mkdir()
    with source.open("rb") as stream:
        fs = ExtFS(stream)

        def walk(node, directory, source_parts=()):
            if node.inum in visited:
                raise ValueError("Repeated directory inode")
            visited.add(node.inum)
            for child in node.iterdir():
                name = child.filename
                if name in (".", ".."):
                    continue
                if not name or "/" in name or "\\" in name:
                    raise ValueError("Unsafe directory entry")
                target = directory / name
                parts = (*source_parts, name)
                item = {"path": "/" + "/".join(parts), "inode": child.inum,
                        "size": child.size, "filetype": oct(child.filetype)}
                if target.exists():
                    # macOS commonly uses a case-insensitive filesystem; ext2 does not.
                    target = directory / f"{name}.__inode_{child.inum}"
                    item["host_name_collision"] = True
                item["local"] = str(target.relative_to(output))
                entries.append(item)
                try:
                    if child.filetype == stat.S_IFDIR:
                        target.mkdir()
                        walk(child, target, parts)
                    elif child.filetype == stat.S_IFREG:
                        digest = hashlib.sha256()
                        size = 0
                        with child.open() as src, target.open("xb") as dst:
                            while data := src.read(1024 * 1024):
                                dst.write(data)
                                size += len(data)
                                digest.update(data)
                        if size != child.size or sha256(target) != digest.hexdigest():
                            raise ValueError("File size or hash mismatch")
                        item["sha256"] = digest.hexdigest()
                    elif child.filetype == stat.S_IFLNK:
                        with child.open() as src:
                            item["symlink_target"] = src.read().decode("utf-8", errors="backslashreplace")
                        item["materialized"] = False
                    else:
                        item["materialized"] = False
                except Exception as exc:
                    errors.append({"path": item["path"], "error": str(exc)})

        walk(fs.root, root)
    after = sha256(source)
    if before != after:
        raise ValueError("Source image changed")
    report = {"image": source.name, "sha256_before": before, "sha256_after": after,
              "filesystem": "ext2/3/4 as parsed by dissect.extfs", "entries": entries, "errors": errors,
              "regular_files": sum("sha256" in x for x in entries),
              "symlinks_metadata_only": sum("symlink_target" in x for x in entries)}
    (output / "manifest.json").write_text(json.dumps(report, indent=2) + "\n")
    print(source.name, "regular files", report["regular_files"], "links", report["symlinks_metadata_only"], "errors", len(errors))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    extract(args.source.resolve(), args.output.resolve())
