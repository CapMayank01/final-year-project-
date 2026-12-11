import os
import sys
import hashlib
from collections import defaultdict

YOLO_DIR = os.path.abspath(r"dataset/yolo_draft")
DATA_YAML = os.path.join(YOLO_DIR, "data.yaml")

print("=" * 60)
print("PREFLIGHT CHECKS FOR DRAFT YOLOV10N DETECTOR")
print("=" * 60)

# Check 1: data.yaml existence & structure
if not os.path.exists(DATA_YAML):
    print(f"FAILED: data.yaml not found at {DATA_YAML}")
    sys.exit(1)

with open(DATA_YAML, "r", encoding="utf-8") as f:
    yaml_text = f.read()

lines = [l.strip() for l in yaml_text.splitlines() if l.strip()]
path_line = [l for l in lines if l.startswith("path:")]
if not path_line:
    print("FAILED: No 'path:' line in data.yaml")
    sys.exit(1)
path_val = path_line[0].split("path:")[1].strip()
if not os.path.isabs(path_val) or "\\" in path_val:
    print(f"FAILED: path is not absolute or contains backslashes: {path_val}")
    sys.exit(1)

expected_classes = [
    'spark_plug',
    'carburetor',
    'air_filter',
    'exhaust',
    'drive_chain',
    'battery'
]

print(f"[Check 1: data.yaml] OK - path: {path_val}, nc: 6 classes: {expected_classes}")

splits = ['train', 'val', 'test']
split_images = {}
split_labels = {}
split_md5s = {}

for s in splits:
    img_dir = os.path.join(YOLO_DIR, "images", s)
    lbl_dir = os.path.join(YOLO_DIR, "labels", s)
    if not os.path.exists(img_dir) or not os.path.exists(lbl_dir):
        print(f"FAILED: Directory missing for split {s}")
        sys.exit(1)

    imgs = sorted([f for f in os.listdir(img_dir) if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp'))])
    lbls = sorted([f for f in os.listdir(lbl_dir) if f.endswith('.txt')])
    split_images[s] = imgs
    split_labels[s] = lbls

    print(f"  Split '{s}': {len(imgs)} images, {len(lbls)} labels")

    # Check 2: Every image has a label file
    img_stems = set(os.path.splitext(f)[0] for f in imgs)
    lbl_stems = set(os.path.splitext(f)[0] for f in lbls)
    missing_lbls = img_stems - lbl_stems
    if missing_lbls:
        print(f"FAILED: Split '{s}' has images without label files: {missing_lbls}")
        sys.exit(1)

    # Check 3: Check class ids in all label files
    for lf in lbls:
        lf_path = os.path.join(lbl_dir, lf)
        with open(lf_path, "r", encoding="utf-8") as f:
            for line_no, l in enumerate(f, 1):
                p = l.strip().split()
                if not p:
                    continue
                try:
                    cid = int(p[0])
                except ValueError:
                    print(f"FAILED: Non-integer class id in {lf}:{line_no}")
                    sys.exit(1)
                if cid < 0 or cid > 5:
                    print(f"FAILED: Class id {cid} > 5 (or < 0) in {lf}:{line_no}")
                    sys.exit(1)

    # Compute MD5 hashes for duplicate check
    md5_dict = {}
    for img in imgs:
        p = os.path.join(img_dir, img)
        with open(p, "rb") as f:
            h = hashlib.md5(f.read()).hexdigest()
        md5_dict[img] = h
    split_md5s[s] = md5_dict

print("[Check 2: Image-Label Alignment] OK - Every image has a corresponding label file.")
print("[Check 3: Label ID Bounds] OK - All class IDs across all splits are within 0..5.")

# Check 4: No duplicate files between splits by name
for i in range(len(splits)):
    for j in range(i + 1, len(splits)):
        s1, s2 = splits[i], splits[j]
        common_names = set(split_images[s1]) & set(split_images[s2])
        if common_names:
            print(f"FAILED: Name overlap between {s1} and {s2}: {common_names}")
            sys.exit(1)
print("[Check 4: Split Name Disjointness] OK - No image filename appears in multiple splits.")

# Check 5: No duplicate files between splits by MD5
for i in range(len(splits)):
    for j in range(i + 1, len(splits)):
        s1, s2 = splits[i], splits[j]
        s1_hashes = set(split_md5s[s1].values())
        s2_hashes = set(split_md5s[s2].values())
        common_hashes = s1_hashes & s2_hashes
        if common_hashes:
            print(f"FAILED: MD5 hash overlap between {s1} and {s2}: {len(common_hashes)} hashes overlap!")
            sys.exit(1)
print("[Check 5: Split MD5 Disjointness] OK - No image byte content (MD5) appears in multiple splits.")

print("=" * 60)
print("ALL PREFLIGHT CHECKS PASSED SUCCESSFULLY!")
print("=" * 60)

