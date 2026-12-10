import os
import sys
import json
from pathlib import Path
from ultralytics import YOLO

def train_and_eval_v2():
    repo_root = Path(__file__).resolve().parent.parent
    data_yaml = str(repo_root / "dataset" / "yolo_clutch2" / "data.yaml")

    print("Launching B2 training: aura_clutch_v2 (100 epochs, patience 30, seed 0)...")
    model = YOLO(r"C:\aura_train\weights\yolov10n.pt")
    model.train(
        data=data_yaml,
        imgsz=640,
        batch=8,
        workers=2,
        amp=True,
        epochs=100,
        patience=30,
        seed=0,
        deterministic=True,
        name="aura_clutch_v2",
        project=r"C:\aura_train\runs",
        exist_ok=True
    )

    # Evaluate best model
    best_pt = Path(r"C:\aura_train\runs\aura_clutch_v2\weights\best.pt")
    if not best_pt.exists():
        best_pt = Path(r"C:\aura_train\runs\aura_clutch_v2\weights\last.pt")

    print(f"\nEvaluating {best_pt}...")
    eval_model = YOLO(str(best_pt))
    val_results = eval_model.val(data=data_yaml, imgsz=640, split="val")

    # Separately evaluate on the 66 val negatives ONLY
    # Identify val negatives (label files of size 0)
    val_lbl_dir = repo_root / "dataset" / "yolo_clutch2" / "labels" / "val"
    val_img_dir = repo_root / "dataset" / "yolo_clutch2" / "images" / "val"
    negative_images = []
    for lbl_file in sorted(val_lbl_dir.glob("*.txt")):
        if lbl_file.stat().st_size == 0:
            img_file = val_img_dir / f"{lbl_file.stem}.jpg"
            if img_file.exists():
                negative_images.append(img_file)

    print(f"\nFound {len(negative_images)} val negative images. Evaluating false positives...")
    fps_25 = 0
    fps_50 = 0
    fp_details = []

    for img_path in negative_images:
        res = eval_model.predict(str(img_path), conf=0.25, imgsz=640, verbose=False)[0]
        has_25 = len(res.boxes) > 0
        has_50 = False
        confs = []
        if has_25:
            fps_25 += 1
            for b in res.boxes:
                c = float(b.conf[0].item())
                confs.append(c)
                if c >= 0.50:
                    has_50 = True
            if has_50:
                fps_50 += 1
            fp_details.append({"image": img_path.name, "confs": confs, "has_50": has_50})

    print(f"\n=== B2 VAL NEGATIVES FALSE POSITIVE EVALUATION ===")
    print(f"Total Val Negatives: {len(negative_images)}")
    print(f"Clutch boxes at conf >= 0.25: {fps_25} / {len(negative_images)} ({fps_25 / len(negative_images) * 100:.1f}%)")
    print(f"Clutch boxes at conf >= 0.50: {fps_50} / {len(negative_images)} ({fps_50 / len(negative_images) * 100:.1f}%)")

    # Save results to json for reporting
    results_summary = {
        "val_all_images": 92,
        "val_positives": 26,
        "val_negatives": len(negative_images),
        "fps_at_0.25": fps_25,
        "fps_at_0.50": fps_50,
        "fp_details": fp_details
    }
    with open(r"C:\aura_train\runs\aura_clutch_v2\neg_val_fp_results.json", "w", encoding="utf-8") as f:
        json.dump(results_summary, f, indent=2)

if __name__ == "__main__":
    train_and_eval_v2()

