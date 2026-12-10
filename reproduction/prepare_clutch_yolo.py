import os
import shutil
from pathlib import Path

def prepare_splits():
    repo_root = Path(__file__).resolve().parent.parent
    prelabel_dir = repo_root / "dataset" / "prelabel" / "v4_clutch_labels"
    img_dir = prelabel_dir / "images"
    lbl_dir = prelabel_dir / "labels"

    # Only keep non-empty label files (kept images)
    kept_labels = [f for f in lbl_dir.glob("*.txt") if f.stat().st_size > 0]
    print(f"Total kept images with labels: {len(kept_labels)}")

    # 1. Prepare yolo_clutch_split
    split_dir = repo_root / "dataset" / "yolo_clutch_split"
    for split in ["train", "val"]:
        (split_dir / "images" / split).mkdir(parents=True, exist_ok=True)
        (split_dir / "labels" / split).mkdir(parents=True, exist_ok=True)

    counts = {"train": 0, "val": 0}
    for lbl in kept_labels:
        stem = lbl.stem
        img_name = f"{stem}.jpg"
        img_src = img_dir / img_name
        if not img_src.exists():
            print(f"Warning: image {img_src} not found!")
            continue

        if stem.startswith("gallery1"):
            target_split = "val"
        else:
            target_split = "train"

        counts[target_split] += 1
        shutil.copy2(img_src, split_dir / "images" / target_split / img_name)
        shutil.copy2(lbl, split_dir / "labels" / target_split / lbl.name)

    print(f"yolo_clutch_split created: train={counts['train']}, val={counts['val']}")

    split_yaml = split_dir / "data.yaml"
    split_yaml_content = f"""path: {split_dir.as_posix()}
train: images/train
val: images/val
nc: 1
names: ['clutch']
"""
    with open(split_yaml, "w", encoding="utf-8") as f:
        f.write(split_yaml_content)
    print(f"Wrote {split_yaml}")

    # 2. Prepare yolo_clutch_full
    full_dir = repo_root / "dataset" / "yolo_clutch_full"
    (full_dir / "images" / "train").mkdir(parents=True, exist_ok=True)
    (full_dir / "labels" / "train").mkdir(parents=True, exist_ok=True)

    full_count = 0
    for lbl in kept_labels:
        stem = lbl.stem
        img_name = f"{stem}.jpg"
        img_src = img_dir / img_name
        full_count += 1
        shutil.copy2(img_src, full_dir / "images" / "train" / img_name)
        shutil.copy2(lbl, full_dir / "labels" / "train" / lbl.name)

    print(f"yolo_clutch_full created: train={full_count}")

    full_yaml = full_dir / "data.yaml"
    full_yaml_content = f"""path: {full_dir.as_posix()}
train: images/train
val: images/train
nc: 1
names: ['clutch']
"""
    with open(full_yaml, "w", encoding="utf-8") as f:
        f.write(full_yaml_content)
    print(f"Wrote {full_yaml}")

if __name__ == "__main__":
    prepare_splits()

