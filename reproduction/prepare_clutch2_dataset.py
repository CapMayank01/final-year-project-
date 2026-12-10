import os
import shutil
import random
import csv
from pathlib import Path
from collections import defaultdict

def prepare_yolo_clutch2():
    repo_root = Path(__file__).resolve().parent.parent
    yolo_clutch2_dir = repo_root / "dataset" / "yolo_clutch2"
    
    # Clean/create target directories
    for split in ["train", "val"]:
        (yolo_clutch2_dir / "images" / split).mkdir(parents=True, exist_ok=True)
        (yolo_clutch2_dir / "labels" / split).mkdir(parents=True, exist_ok=True)

    # Load manifest to verify type
    manifest = {}
    with open(repo_root / "dataset" / "manifest.csv", "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            manifest[Path(r["new_name"]).name] = r

    # 1. Positives (81 kept engine cover images from yolo_clutch_split)
    clutch_split_dir = repo_root / "dataset" / "yolo_clutch_split"
    pos_counts = {"train": 0, "val": 0}
    for split in ["train", "val"]:
        src_img_dir = clutch_split_dir / "images" / split
        src_lbl_dir = clutch_split_dir / "labels" / split
        for img_path in sorted(src_img_dir.glob("*.jpg")):
            lbl_path = src_lbl_dir / f"{img_path.stem}.txt"
            if not lbl_path.exists():
                raise FileNotFoundError(f"Missing label for positive: {lbl_path}")
            shutil.copy2(img_path, yolo_clutch2_dir / "images" / split / img_path.name)
            shutil.copy2(lbl_path, yolo_clutch2_dir / "labels" / split / lbl_path.name)
            pos_counts[split] += 1

    print(f"Positives copied: train={pos_counts['train']}, val={pos_counts['val']}")

    # 2. Train Negatives from yolo_draft/train (type A only, balanced across 6 classes, seed 42)
    draft_train_dir = repo_root / "dataset" / "yolo_draft" / "images" / "train"
    train_type_a_by_class = defaultdict(list)
    for img_path in sorted(draft_train_dir.glob("*.jpg")):
        name = img_path.name
        if name in manifest and manifest[name]["type"] == "A":
            cls = manifest[name]["class"]
            train_type_a_by_class[cls].append(img_path)

    rng = random.Random(42)
    target_per_class = 40  # 240 / 6 classes
    train_negatives = []
    train_neg_counts = {}

    for cls in sorted(train_type_a_by_class.keys()):
        pool = train_type_a_by_class[cls]
        n_available = len(pool)
        if n_available <= target_per_class:
            selected = list(pool)
        else:
            selected = rng.sample(pool, target_per_class)
        train_neg_counts[cls] = (len(selected), n_available)
        train_negatives.extend(selected)

    print("Train Negatives Sampling (selected / available type A):")
    for cls, (sel, avail) in train_neg_counts.items():
        print(f"  {cls}: {sel} / {avail}")
    print(f"Total train negatives: {len(train_negatives)}")

    for img_path in train_negatives:
        shutil.copy2(img_path, yolo_clutch2_dir / "images" / "train" / img_path.name)
        # Empty label file for negative
        lbl_path = yolo_clutch2_dir / "labels" / "train" / f"{img_path.stem}.txt"
        with open(lbl_path, "w", encoding="utf-8") as f:
            pass  # 0 bytes

    # 3. Val Negatives from yolo_draft/val (all type A images)
    draft_val_dir = repo_root / "dataset" / "yolo_draft" / "images" / "val"
    val_negatives = []
    val_neg_counts = defaultdict(int)
    for img_path in sorted(draft_val_dir.glob("*.jpg")):
        name = img_path.name
        if name in manifest and manifest[name]["type"] == "A":
            cls = manifest[name]["class"]
            val_negatives.append(img_path)
            val_neg_counts[cls] += 1

    print("Val Negatives (all type A):")
    for cls, cnt in sorted(val_neg_counts.items()):
        print(f"  {cls}: {cnt}")
    print(f"Total val negatives: {len(val_negatives)}")

    for img_path in val_negatives:
        shutil.copy2(img_path, yolo_clutch2_dir / "images" / "val" / img_path.name)
        # Empty label file for negative
        lbl_path = yolo_clutch2_dir / "labels" / "val" / f"{img_path.stem}.txt"
        with open(lbl_path, "w", encoding="utf-8") as f:
            pass

    # 4. Write data.yaml
    data_yaml = yolo_clutch2_dir / "data.yaml"
    data_yaml_content = f"""path: {yolo_clutch2_dir.as_posix()}
train: images/train
val: images/val
nc: 1
names: ['clutch']
"""
    with open(data_yaml, "w", encoding="utf-8") as f:
        f.write(data_yaml_content)
    print(f"Wrote {data_yaml}")

    # Summary table
    print("\n=== YOLO_CLUTCH2 COUNT TABLE ===")
    print(f"{'Split':<8} | {'Positives':<10} | {'Negatives':<10} | {'Total Images':<12} | {'Empty Labels':<12}")
    print("-" * 60)
    print(f"{'Train':<8} | {pos_counts['train']:<10} | {len(train_negatives):<10} | {pos_counts['train'] + len(train_negatives):<12} | {len(train_negatives):<12}")
    print(f"{'Val':<8} | {pos_counts['val']:<10} | {len(val_negatives):<10} | {pos_counts['val'] + len(val_negatives):<12} | {len(val_negatives):<12}")
    print(f"{'Total':<8} | {pos_counts['train'] + pos_counts['val']:<10} | {len(train_negatives) + len(val_negatives):<10} | {pos_counts['train'] + pos_counts['val'] + len(train_negatives) + len(val_negatives):<12} | {len(train_negatives) + len(val_negatives):<12}")

if __name__ == "__main__":
    prepare_yolo_clutch2()

