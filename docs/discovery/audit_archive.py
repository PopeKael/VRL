"""Read-only inventory and in-memory thumbnail timing. Writes JSON to stdout only."""
import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import random
import re
import stat
import time

IMAGE = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tif", ".tiff",
         ".heic", ".heif", ".avif", ".raw", ".cr2", ".nef", ".orf", ".dng", ".jfif"}
INTERNAL = {".codex", ".git", ".obsidian", "__pycache__", ".thumbnails", ".cache"}


def reparse(entry):
    return entry.is_symlink() or bool(getattr(entry.stat(follow_symlinks=False),
        "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def inventory(root, thumbnails=True):
    start = time.perf_counter()
    ext, depth, dirs, naming, top, months = (Counter() for _ in range(6))
    errors, samples = [], []
    rng = random.Random(17)
    total = image_count = byte_count = 0
    stack = [(root, 0, "")]
    while stack:
        folder, level, branch = stack.pop()
        try:
            with os.scandir(folder) as entries:
                for e in entries:
                    try:
                        if reparse(e):
                            dirs["reparse skipped"] += 1
                            continue
                        if e.is_dir(follow_symlinks=False):
                            if e.name.casefold() in INTERNAL:
                                dirs["internal skipped"] += 1
                                continue
                            dirs["directories"] += 1
                            stack.append((Path(e.path), level+1, branch or e.name))
                        elif e.is_file(follow_symlinks=False):
                            total += 1
                            suffix = Path(e.name).suffix.lower()
                            ext[suffix or "(none)"] += 1
                            if suffix not in IMAGE:
                                continue
                            image_count += 1
                            byte_count += e.stat(follow_symlinks=False).st_size
                            depth[str(level)] += 1
                            top[branch or "(root)"] += 1
                            if re.match(r"^\d{4}-\d{2}-\d{2}[-_ ]", e.name):
                                naming["date prefix"] += 1
                                months[e.name[:7]] += 1
                            elif re.match(r"^[0-9a-fA-F]{8}-[0-9a-fA-F-]{27}", e.name):
                                naming["UUID prefix"] += 1
                            else:
                                naming["other"] += 1
                            if len(samples) < 20:
                                samples.append(e.path)
                            else:
                                j = rng.randrange(image_count)
                                if j < 20:
                                    samples[j] = e.path
                    except OSError as exc:
                        errors.append(type(exc).__name__)
        except OSError as exc:
            errors.append(type(exc).__name__)
    scan_seconds = round(time.perf_counter()-start, 3)
    timings, failures = [], Counter()
    try:
        from PIL import Image, ImageOps
        for path in samples if thumbnails else []:
            t = time.perf_counter()
            try:
                with Image.open(path) as image:
                    ImageOps.exif_transpose(image).thumbnail((240, 180))
                timings.append(round((time.perf_counter()-t)*1000, 2))
            except (OSError, ValueError, Image.DecompressionBombError) as exc:
                failures[type(exc).__name__] += 1
    except ImportError:
        failures["Pillow unavailable"] += 1
    return {"files":total, "images":image_count, "image_bytes":byte_count,
            "extensions":dict(ext.most_common()), "image_depth":dict(depth),
            "directory_counts":dict(dirs), "naming":dict(naming),
            "largest_top_level_branches":top.most_common(15), "errors":dict(Counter(errors)),
            "largest_date_months":months.most_common(10), "distinct_date_months":len(months),
            "scan_seconds":scan_seconds, "thumbnail_sample_ms":timings,
            "thumbnail_failures":dict(failures)}


def internal_inventory(root):
    if not root.is_dir():
        return {"present":False}
    items, errors = [], []
    for folder, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = [d for d in dirs if not (Path(folder)/d).is_symlink()]
        for name in dirs + files:
            p = Path(folder)/name
            try:
                s = p.stat()
                items.append({"path":str(p.relative_to(root)), "directory":p.is_dir(),
                              "bytes":0 if p.is_dir() else s.st_size})
            except OSError as exc:
                errors.append(type(exc).__name__)
    return {"present":True, "entries":len(items), "items":items[:250],
            "truncated":len(items)>250, "errors":errors[:10]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--no-thumbnails", action="store_true")
    args = parser.parse_args()
    if not args.root.is_dir():
        raise SystemExit("Archive unavailable")
    print(json.dumps({"inventory":inventory(args.root, not args.no_thumbnails),
                      "codex":internal_inventory(args.root/".codex")}, indent=2))
