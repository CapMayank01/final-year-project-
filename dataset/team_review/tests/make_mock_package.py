#!/usr/bin/env python3
"""
make_mock_package.py
Builds a 12-image mock package for testing the personal review tools:
- 6 images with 2 boxes
- 4 images with 0 boxes
- 2 images with 1 box
- names like a_001.jpg
"""
import csv
import shutil
from pathlib import Path
from PIL import Image, ImageDraw

CLASSES = [
    "spark_plug",
    "carburetor",
    "air_filter",
    "exhaust",
    "drive_chain",
    "battery",
    "clutch"
]

RULES = "spark_plug = plug itself. Only cap/boot = EXCLUDE (cap_only). Label every visible instance. Judge each image on its own; no model predictions."

def create_mock_package(target_dir="temp/mock_personal_package"):
    pkg = Path(target_dir)
    pkg.mkdir(parents=True, exist_ok=True)
    images_dir = pkg / "images"
    labels_dir = pkg / "labels"
    images_dir.mkdir(parents=True, exist_ok=True)
    labels_dir.mkdir(parents=True, exist_ok=True)

    # classes.txt
    (pkg / "classes.txt").write_text("\n".join(CLASSES) + "\n", encoding="utf-8")

    # rules.txt
    (pkg / "rules.txt").write_text(RULES + "\n", encoding="utf-8")

    # copy personal_template.html if available
    tmpl = Path("dataset/team_review/personal_template.html")
    if tmpl.exists():
        shutil.copy(tmpl, pkg / "personal_template.html")

    # 12 images: a_001.jpg to a_012.jpg
    # 6 images with 2 boxes: a_001 - a_006
    # 4 images with 0 boxes: a_007 - a_010
    # 2 images with 1 box:   a_011 - a_012
    box_specs = {
        1: [(0, 0.25, 0.25, 0.2, 0.2), (1, 0.65, 0.65, 0.3, 0.3)],
        2: [(1, 0.3, 0.3, 0.2, 0.2), (2, 0.7, 0.7, 0.2, 0.2)],
        3: [(2, 0.4, 0.4, 0.25, 0.25), (3, 0.8, 0.5, 0.2, 0.3)],
        4: [(3, 0.3, 0.5, 0.2, 0.2), (4, 0.6, 0.3, 0.25, 0.25)],
        5: [(4, 0.5, 0.5, 0.3, 0.3), (5, 0.2, 0.7, 0.2, 0.2)],
        6: [(5, 0.4, 0.6, 0.3, 0.2), (6, 0.7, 0.4, 0.2, 0.3)],
        7: [],
        8: [],
        9: [],
        10: [],
        11: [(6, 0.5, 0.5, 0.4, 0.4)],
        12: [(0, 0.35, 0.35, 0.3, 0.3)],
    }

    index_rows = []
    # Mix splits and tiers to test sorting
    # a_001: test / manual_check, prefill OK
    # a_002: test / manual_review, prefill FIX
    # a_003: test / auto_cleaned, prefill ""
    # a_004: val / auto_cleaned, prefill OK
    # a_005: val / auto_cleaned, prefill ""
    # a_006: train / auto_cleaned, prefill ""
    # a_007-a_009: train
    # a_010-a_012: clutch_set
    meta = [
        ("test", "manual_check", "OK"),
        ("test", "manual_review", "FIX"),
        ("test", "auto_cleaned", ""),
        ("val", "auto_cleaned", "OK"),
        ("val", "auto_cleaned", ""),
        ("val", "auto_cleaned", ""),
        ("train", "auto_cleaned", ""),
        ("train", "auto_cleaned", ""),
        ("train", "auto_cleaned", ""),
        ("clutch_set", "auto_cleaned", ""),
        ("clutch_set", "auto_cleaned", ""),
        ("clutch_set", "auto_cleaned", ""),
    ]

    for i in range(1, 13):
        name = f"a_{i:03d}.jpg"
        stem = f"a_{i:03d}"
        img_path = images_dir / name
        lbl_path = labels_dir / f"{stem}.txt"

        # Generate image
        im = Image.new("RGB", (640, 480), color=(30 + i * 15, 60 + i * 10, 90 + i * 5))
        draw = ImageDraw.Draw(im)
        draw.rectangle([20, 20, 620, 460], outline=(200, 200, 200), width=3)
        draw.text((40, 40), f"Mock Image {name}", fill=(255, 255, 255))
        im.save(img_path, "JPEG", quality=90)

        # Generate label
        boxes = box_specs[i]
        lines = []
        for cid, cx, cy, w, h in boxes:
            lines.append(f"{cid} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")
        lbl_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")

        # index.csv row
        split, tier, prefill = meta[i - 1]
        cls_folder = CLASSES[i % len(CLASSES)]
        index_rows.append({
            "name": name,
            "split": split,
            "class_folder": cls_folder,
            "source_type": "mock_source",
            "tier": tier,
            "low_res": "False",
            "synthetic_suspected": "False",
            "prefill_verdict": prefill
        })

    # Write index.csv
    with open(pkg / "index.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "name", "split", "class_folder", "source_type", "tier",
            "low_res", "synthetic_suspected", "prefill_verdict"
        ])
        writer.writeheader()
        writer.writerows(index_rows)

    print(f"Created mock package at {pkg} with 12 images, labels, classes, rules, index.csv")
    return pkg


if __name__ == "__main__":
    create_mock_package()
