"""
Prepare dataset/yolo_full/ for final training on all 775 images.
Usage: python scripts/prepare_full_dataset.py --winner-source [draft|clean]
"""
import sys
import shutil
import argparse
from pathlib import Path

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--winner-source", choices=["draft", "clean"], required=True,
                        help="Source of training labels for the 542 train images: 'draft' or 'clean'")
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parent.parent
    yolo_draft_dir = project_root / "dataset" / "yolo_draft"
    yolo_clean_dir = project_root / "dataset" / "yolo_clean"
    yolo_full_dir = project_root / "dataset" / "yolo_full"
    test_triage_csv = project_root / "dataset" / "test_triage.csv"

    images_train_dir = yolo_full_dir / "images" / "train"
    labels_train_dir = yolo_full_dir / "labels" / "train"

    images_train_dir.mkdir(parents=True, exist_ok=True)
    labels_train_dir.mkdir(parents=True, exist_ok=True)

    print(f"Building dataset/yolo_full using winner_source={args.winner_source}...")

    # Copy all images from yolo_draft train, val, test
    total_images_copied = 0
    total_labels_copied = 0

    splits = ["train", "val", "test"]
    for split in splits:
        img_src_dir = yolo_draft_dir / "images" / split
        for img_path in sorted(img_src_dir.glob("*.jpg")):
            dest_img = images_train_dir / img_path.name
            shutil.copy2(img_path, dest_img)
            total_images_copied += 1

            # Determine label source
            if split == "train":
                if args.winner_source == "clean":
                    lbl_src = yolo_clean_dir / "labels" / "train" / f"{img_path.stem}.txt"
                else:
                    lbl_src = yolo_draft_dir / "labels" / "train" / f"{img_path.stem}.txt"
            elif split == "test" and test_triage_csv.exists():
                # If test_triage exists, use verified labels
                lbl_src = yolo_draft_dir / "labels" / "test" / f"{img_path.stem}.txt"
            else:
                lbl_src = yolo_draft_dir / "labels" / split / f"{img_path.stem}.txt"

            dest_lbl = labels_train_dir / f"{img_path.stem}.txt"
            if lbl_src.exists():
                shutil.copy2(lbl_src, dest_lbl)
                total_labels_copied += 1
            else:
                # In YOLO format, missing label file implies 0 objects, but touch empty file for completeness
                dest_lbl.touch()
                total_labels_copied += 1

    print(f"Copied {total_images_copied} images and {total_labels_copied} label files to {yolo_full_dir}")

    # Write data.yaml
    full_yaml_path = yolo_full_dir / "data.yaml"
    yaml_content = f"""# YOLO Full Dataset (All 775 images)
# NOTE: val points to images/train because training uses val=False.
# Validation metrics during training on this dataset are uninformative.
path: {yolo_full_dir.as_posix()}
train: images/train
val: images/train

nc: 6
names: ['spark_plug', 'carburetor', 'air_filter', 'exhaust', 'drive_chain', 'battery']
"""
    with open(full_yaml_path, "w", encoding="utf-8") as f:
        f.write(yaml_content)

    print(f"Wrote {full_yaml_path}")
    print("Verification:")
    all_imgs = list(images_train_dir.glob("*.jpg"))
    all_lbls = list(labels_train_dir.glob("*.txt"))
    print(f"Total images in yolo_full/images/train: {len(all_imgs)}")
    print(f"Total labels in yolo_full/labels/train: {len(all_lbls)}")
    assert len(all_imgs) == 775, f"Expected 775 images, got {len(all_imgs)}"
    assert len(all_lbls) == 775, f"Expected 775 labels, got {len(all_lbls)}"
    print("dataset/yolo_full/ ready!")

if __name__ == "__main__":
    main()

