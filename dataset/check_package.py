import os
import csv
import sys

BASE = r"E:\desktop1\ml\AuraMachina\dataset"
PACKAGE_DIR = os.path.join(BASE, "team_review")
IMAGES_DIR = os.path.join(PACKAGE_DIR, "images")
LABELS_DIR = os.path.join(PACKAGE_DIR, "labels")
INDEX_PATH = os.path.join(PACKAGE_DIR, "index.csv")
CLASSES_PATH = os.path.join(PACKAGE_DIR, "classes.txt")
RULES_PATH = os.path.join(PACKAGE_DIR, "rules.txt")
README_PATH = os.path.join(PACKAGE_DIR, "README_TEAM.txt")

def main():
    print("=" * 60)
    print("RUNNING check_package.py VERIFICATION")
    print("=" * 60)

    # 1. Check directories and required files exist
    for p, desc in [(PACKAGE_DIR, "team_review dir"),
                    (IMAGES_DIR, "images dir"),
                    (LABELS_DIR, "labels dir"),
                    (INDEX_PATH, "index.csv"),
                    (CLASSES_PATH, "classes.txt"),
                    (RULES_PATH, "rules.txt"),
                    (README_PATH, "README_TEAM.txt")]:
        if not os.path.exists(p):
            print(f"FAILED: Missing {desc} at {p}")
            sys.exit(1)
        print(f"PASS: {desc} exists.")

    # 2. Check classes.txt
    with open(CLASSES_PATH, "r", encoding="utf-8") as f:
        classes = [line.strip() for line in f if line.strip()]
    expected_classes = ["spark_plug", "carburetor", "air_filter", "exhaust", "drive_chain", "battery", "clutch"]
    assert classes == expected_classes, f"Class list mismatch: {classes} vs {expected_classes}"
    print(f"PASS: classes.txt has exactly 7 expected classes: {classes}")

    # 3. Check images and unique names
    image_files = os.listdir(IMAGES_DIR)
    assert len(image_files) == len(set(image_files)), "Image filenames are not unique!"
    print(f"PASS: Image count = {len(image_files)} (all unique filenames)")

    # 4. Check labels
    label_files = os.listdir(LABELS_DIR)
    assert len(label_files) == len(set(label_files)), "Label filenames are not unique!"
    print(f"PASS: Label count = {len(label_files)} (all unique filenames)")

    # 5. Assert image count = label count
    assert len(image_files) == len(label_files), f"Count mismatch: {len(image_files)} images vs {len(label_files)} labels"
    print(f"PASS: image count == label count ({len(image_files)})")

    # Check each image has matching label stem
    img_stems = {os.path.splitext(f)[0] for f in image_files}
    lbl_stems = {os.path.splitext(f)[0] for f in label_files}
    diff_img_lbl = img_stems.symmetric_difference(lbl_stems)
    assert len(diff_img_lbl) == 0, f"Stem mismatch between images and labels: {len(diff_img_lbl)} mismatches"
    print("PASS: 1-to-1 stem match between every image and label file")

    # 6. Validate label IDs and values
    class_box_counts = {i: 0 for i in range(7)}
    invalid_lines = []
    total_boxes = 0

    for lf in label_files:
        lp = os.path.join(LABELS_DIR, lf)
        with open(lp, "r", encoding="utf-8") as f:
            for lno, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                parts = line.split()
                if len(parts) != 5:
                    invalid_lines.append((lf, lno, f"Expected 5 fields, got {len(parts)}"))
                    continue
                try:
                    cid = int(parts[0])
                    cx, cy, w, h = float(parts[1]), float(parts[2]), float(parts[3]), float(parts[4])
                except ValueError as e:
                    invalid_lines.append((lf, lno, f"Parse error: {e}"))
                    continue

                if not (0 <= cid <= 6):
                    invalid_lines.append((lf, lno, f"Class ID {cid} outside 0..6"))
                    continue
                if not (0.0 <= cx <= 1.0 and 0.0 <= cy <= 1.0 and 0.0 <= w <= 1.0 and 0.0 <= h <= 1.0):
                    invalid_lines.append((lf, lno, f"Coordinates outside 0..1: {parts[1:]}"))
                    continue

                class_box_counts[cid] += 1
                total_boxes += 1

    assert len(invalid_lines) == 0, f"Found {len(invalid_lines)} invalid label lines: {invalid_lines[:5]}"
    print(f"PASS: All {total_boxes} boxes across all labels have valid IDs (0..6) and normalized coordinates (0..1)")

    # 7. Check index.csv
    with open(INDEX_PATH, newline='', encoding='utf-8') as f:
        reader = list(csv.DictReader(f))
    
    assert len(reader) == len(image_files), f"index.csv row count ({len(reader)}) != image count ({len(image_files)})"
    index_names = {r['name'] for r in reader}
    assert index_names == set(image_files), "index.csv names do not match image files!"
    print(f"PASS: index.csv has exactly one row per image ({len(reader)} rows)")

    # 8. Print per-split and per-class counts
    split_counts = {}
    prefill_counts = {}
    for r in reader:
        sp = r['split']
        split_counts[sp] = split_counts.get(sp, 0) + 1
        pv = r['prefill_verdict']
        if pv:
            prefill_counts[pv] = prefill_counts.get(pv, 0) + 1

    print("\n--- PER-SPLIT IMAGE COUNTS ---")
    for sp in sorted(split_counts.keys()):
        print(f"  {sp:<12}: {split_counts[sp]} images")
    print(f"  {'TOTAL':<12}: {sum(split_counts.values())} images")

    print("\n--- PREFILL VERDICT COUNTS (Test split) ---")
    for pv, cnt in sorted(prefill_counts.items()):
        print(f"  {pv:<12}: {cnt}")
    print(f"  Blank       : {split_counts.get('test', 0) - sum(prefill_counts.values())}")

    print("\n--- PER-CLASS BOX COUNTS ---")
    for cid in range(7):
        print(f"  ID {cid} ({classes[cid]:<12}): {class_box_counts[cid]} boxes")
    print(f"  {'TOTAL BOXES':<16}: {total_boxes} boxes")

    print("\nALL PACKAGE CHECKS PASSED SUCCESSFULLY.")
    print("=" * 60)

if __name__ == "__main__":
    main()

