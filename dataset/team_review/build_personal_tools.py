#!/usr/bin/env python3
"""
build_personal_tools.py
Generates one self-contained HTML review file per reviewer.
Each file contains that reviewer's images (shrunk JPEGs), draft boxes,
class list, rules, and the same editing/export features as review_tool.html.
"""
import argparse
import base64
import csv
import hashlib
import io
import json
import os
import sys
from pathlib import Path

# T1.1 Arguments
def parse_args():
    p = argparse.ArgumentParser(description="Build personal HTML review tools.")
    p.add_argument("--reviewers", type=int, default=3)
    p.add_argument("--names", type=str, default="", help="Comma-separated names, default reviewer1..N")
    p.add_argument("--max-side", type=int, default=1024)
    p.add_argument("--quality", type=int, default=80)
    p.add_argument("--out", type=str, default="dataset/team_personal")
    p.add_argument("--limit", type=int, default=0, help="If > 0, only process this many rows (for tests)")
    p.add_argument("--package", type=str, default="dataset/team_review")
    return p.parse_args()


def bool_field(val):
    """Convert 'True'/'False'/'1'/'0'/'true'/'false' to Python bool."""
    return str(val).strip().lower() in ("true", "1")


def read_label_file(path):
    """Read a YOLO label file, return list of [cls, cx, cy, w, h], skipped count."""
    boxes = []
    skipped = 0
    if not path.exists():
        return boxes, skipped, True  # missing
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            parts = line.split()
            if len(parts) != 5:
                skipped += 1
                continue
            try:
                cls = int(parts[0])
                cx, cy, w, h = float(parts[1]), float(parts[2]), float(parts[3]), float(parts[4])
                boxes.append([cls, cx, cy, w, h])
            except (ValueError, IndexError):
                skipped += 1
    return boxes, skipped, False


def shrink_image(image_path, max_side, quality):
    """Load, EXIF-rotate, convert, shrink and return (b64, w, h)."""
    from PIL import Image, ImageOps
    im = Image.open(image_path)
    im = ImageOps.exif_transpose(im)
    im = im.convert("RGB")
    im.thumbnail((max_side, max_side))  # never upscales
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality, optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return b64, im.width, im.height


def sort_key(r):
    split_order = {"test": 0, "val": 1, "train": 2, "clutch_set": 3}
    tier_order = {"manual_check": 0, "manual_review": 1, "auto_cleaned": 2}
    return (
        split_order.get(r["split"], 9),
        tier_order.get(r["tier"], 3) if r["split"] == "test" else 0,
        r["name"]
    )


def build_files(args, max_side=None, quality=None):
    """Main build logic. Returns list of (name, path, size_bytes)."""
    if max_side is None:
        max_side = args.max_side
    if quality is None:
        quality = args.quality

    package_dir = Path(args.package)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    # T1.2 Read index.csv
    index_path = package_dir / "index.csv"
    required_cols = ["name", "split", "class_folder", "source_type", "tier",
                     "low_res", "synthetic_suspected", "prefill_verdict"]
    rows = []
    with open(index_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        actual_cols = reader.fieldnames or []
        for col in required_cols:
            if col not in actual_cols:
                print(f"ERROR: Missing required column: {col}", file=sys.stderr)
                sys.exit(2)
        for row in reader:
            rows.append(row)

    # T1.2 Limit
    if args.limit > 0:
        rows = rows[:args.limit]

    # T1.3 Sort
    rows = sorted(rows, key=sort_key)

    # T1.1 Names
    N = args.reviewers
    if args.names.strip():
        names = [n.strip() for n in args.names.split(",")]
        if len(names) < N:
            names += [f"reviewer{i+1}" for i in range(len(names), N)]
    else:
        names = [f"reviewer{i+1}" for i in range(N)]

    # T1.4 Shard assignment
    shard_rows = []
    reviewer_items = {i: [] for i in range(N)}
    for pos, row in enumerate(rows):
        rev_idx = (pos % N)  # 0-based
        rev_name = names[rev_idx]
        shard_rows.append({
            "name": row["name"],
            "position": pos,
            "reviewer_index": rev_idx + 1,
            "reviewer_name": rev_name
        })
        reviewer_items[rev_idx].append(row)

    shard_csv_path = out_dir / "shard_assignment.csv"
    with open(shard_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["name", "position", "reviewer_index", "reviewer_name"])
        writer.writeheader()
        writer.writerows(shard_rows)

    # T1.5 Read labels
    labels_dir = package_dir / "labels"
    images_dir = package_dir / "images"

    # Read template
    template_path = package_dir / "personal_template.html"
    if not template_path.exists():
        print(f"ERROR: Template not found: {template_path}", file=sys.stderr)
        sys.exit(3)
    template = template_path.read_text(encoding="utf-8")
    if "/*__EMBEDDED_DATA__*/" not in template:
        print("ERROR: Template missing /*__EMBEDDED_DATA__*/ marker", file=sys.stderr)
        sys.exit(3)

    # Read classes and rules
    classes = (package_dir / "classes.txt").read_text(encoding="utf-8").splitlines()
    classes = [c.strip() for c in classes if c.strip()]
    rules = (package_dir / "rules.txt").read_text(encoding="utf-8").strip()

    total_skipped_lines = 0
    total_missing_labels = 0
    output_files = []

    for rev_idx in range(N):
        rev_name = names[rev_idx]
        items_rows = reviewer_items[rev_idx]

        items_data = []
        for row in items_rows:
            img_name = row["name"]
            stem = Path(img_name).stem
            img_path = images_dir / img_name
            label_path = labels_dir / (stem + ".txt")

            # T1.5 Labels
            boxes, skipped, missing = read_label_file(label_path)
            total_skipped_lines += skipped
            if missing:
                total_missing_labels += 1
                boxes = []

            # T1.6 Image encoding
            if img_path.exists():
                b64, w, h = shrink_image(img_path, max_side, quality)
            else:
                b64, w, h = "", 0, 0
                print(f"WARNING: Image not found: {img_path}")

            items_data.append({
                "name": img_name,
                "split": row["split"],
                "class_folder": row.get("class_folder", ""),
                "source_type": row.get("source_type", ""),
                "tier": row.get("tier", ""),
                "low_res": bool_field(row.get("low_res", "false")),
                "synthetic_suspected": bool_field(row.get("synthetic_suspected", "false")),
                "prefill_verdict": row.get("prefill_verdict", ""),
                "w": w,
                "h": h,
                "boxes": boxes,
                "b64": b64
            })

        # T1.7 Fingerprint
        item_names_sorted = sorted(it["name"] for it in items_data)
        fp_str = "\n".join(item_names_sorted)
        fingerprint = hashlib.sha1(fp_str.encode("utf-8")).hexdigest()[:12]

        # T1.7 Data object
        data_obj = {
            "version": "personal v1",
            "reviewer": rev_name,
            "k": rev_idx + 1,
            "n": N,
            "fingerprint": fingerprint,
            "classes": classes,
            "rules": rules,
            "items": items_data
        }

        # T1.8 Embed into template
        json_str = json.dumps(data_obj, separators=(",", ":"))
        json_str = json_str.replace("</", "<\\/")
        embedded_line = f"window.EMBEDDED = {json_str};"
        html = template.replace("/*__EMBEDDED_DATA__*/", embedded_line)

        # Write output
        out_path = out_dir / f"review_{rev_name}.html"
        out_path.write_text(html, encoding="utf-8")
        size_bytes = out_path.stat().st_size
        output_files.append((rev_name, out_path, size_bytes, len(items_data)))

    # T1.9 Print table and write sizes.csv
    print(f"\n{'Name':<20} {'Images':>8} {'Size MB':>10}")
    print("-" * 42)
    sizes_rows = []
    max_size_mb = 0.0
    for name, path, size_bytes, count in output_files:
        mb = size_bytes / (1024 * 1024)
        max_size_mb = max(max_size_mb, mb)
        print(f"{name:<20} {count:>8} {mb:>10.2f}")
        sizes_rows.append({"reviewer": name, "images": count, "size_mb": f"{mb:.2f}"})

    sizes_csv_path = out_dir / "sizes.csv"
    with open(sizes_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["reviewer", "images", "size_mb"])
        writer.writeheader()
        writer.writerows(sizes_rows)

    if max_size_mb > 60:
        print(f"\nWARNING: largest file is {max_size_mb:.2f} MB > 60 MB. REBUILDING SMALLER...")
        print("REBUILT SMALLER")
        return build_files(args, max_side=800, quality=75)

    # T1.10 Overlap check
    total_across = sum(r[3] for r in output_files)
    all_names = []
    for rev_idx in range(N):
        all_names += [it["name"] for it in reviewer_items[rev_idx][:args.limit if args.limit > 0 else None]]
    unique_names = len(set(all_names))
    # Names in shard but not in any file would be unusual since we build from shard directly
    missing_in_files = 0
    all_in_shards = set(r["name"] for r in shard_rows)
    all_in_items = set(all_names)
    missing_in_files = len(all_in_shards - all_in_items)
    print(f"\nOverlap check: total_images_across_files={total_across}, unique_names={unique_names}, missing_from_all_files={missing_in_files}")
    if total_skipped_lines > 0:
        print(f"WARNING: Skipped {total_skipped_lines} malformed label lines")
    if total_missing_labels > 0:
        print(f"WARNING: {total_missing_labels} images had no label file (boxes=[])")
    print(f"Skipped label lines total: {total_skipped_lines}")
    print(f"Missing label files total: {total_missing_labels}")

    return output_files


def main():
    args = parse_args()
    output_files = build_files(args)
    print(f"\nDone. {len(output_files)} files written to {args.out}/")


if __name__ == "__main__":
    main()
