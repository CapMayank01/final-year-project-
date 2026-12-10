import os
import shutil
from pathlib import Path

def prepare_clutch2_full():
    repo_root = Path(__file__).resolve().parent.parent
    src_dir = repo_root / "dataset" / "yolo_clutch2"
    target_dir = repo_root / "dataset" / "yolo_clutch2_full"

    (target_dir / "images" / "train").mkdir(parents=True, exist_ok=True)
    (target_dir / "labels" / "train").mkdir(parents=True, exist_ok=True)

    count = 0
    for split in ["train", "val"]:
        src_imgs = src_dir / "images" / split
        src_lbls = src_dir / "labels" / split
        for img in src_imgs.glob("*.jpg"):
            lbl = src_lbls / f"{img.stem}.txt"
            shutil.copy2(img, target_dir / "images" / "train" / img.name)
            shutil.copy2(lbl, target_dir / "labels" / "train" / lbl.name)
            count += 1

    print(f"yolo_clutch2_full created with {count} images and labels.")

    yaml_path = target_dir / "data.yaml"
    yaml_content = f"""path: {target_dir.as_posix()}
train: images/train
val: images/train
nc: 1
names: ['clutch']
"""
    with open(yaml_path, "w", encoding="utf-8") as f:
        f.write(yaml_content)
    print(f"Wrote {yaml_path}")

if __name__ == "__main__":
    prepare_clutch2_full()

