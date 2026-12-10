import os
import sys
import json
import csv
from pathlib import Path
from collections import defaultdict
import cv2

# Add dataset/pipeline to path
repo_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(repo_root / "dataset" / "pipeline"))

from aura_pipeline import DualModelDetector, draw_detections, CLASS_NAMES

def get_class_from_filename(filename):
    for c in ["spark_plug", "carburetor", "air_filter", "exhaust", "drive_chain", "battery"]:
        if filename.startswith(c):
            return c
    return "unknown"

def run_evaluation():
    print("Initializing DualModelDetector...")
    detector = DualModelDetector()

    demo_dir = repo_root / "dataset" / "pipeline" / "demo"
    demo_dir.mkdir(parents=True, exist_ok=True)

    val_dir = repo_root / "dataset" / "yolo_draft" / "images" / "val"
    val_images = sorted(list(val_dir.glob("*.jpg")))
    print(f"Found {len(val_images)} val images in yolo_draft.")

    clutch_staging_dir = repo_root / "dataset" / "staging_synth" / "clutch"
    clutch_images = sorted(list(clutch_staging_dir.glob("*.jpg")))
    print(f"Found {len(clutch_images)} staged clutch images.")

    # --- 1. SMOKE TEST ---
    print("\n=== RUNNING SMOKE TEST ===")
    # Select 2 images per class from yolo_draft val (12 images)
    val_by_class = defaultdict(list)
    for img in val_images:
        cls = get_class_from_filename(img.name)
        val_by_class[cls].append(img)

    smoke_images = []
    for cls in ["spark_plug", "carburetor", "air_filter", "exhaust", "drive_chain", "battery"]:
        selected = val_by_class[cls][:2]
        smoke_images.extend(selected)

    # Select 6 images from clutch staging: 2 from each sheet
    clutch_by_sheet = defaultdict(list)
    for img in clutch_images:
        for sheet in ["collage2", "contact_sheet", "gallery1"]:
            if img.name.startswith(sheet):
                clutch_by_sheet[sheet].append(img)
                break
    for sheet in ["collage2", "contact_sheet", "gallery1"]:
        smoke_images.extend(clutch_by_sheet[sheet][:2])

    print(f"Total smoke test images selected: {len(smoke_images)}")

    smoke_results = []
    for img_path in smoke_images:
        dets = detector.detect(str(img_path), conf_a=0.25, conf_b=0.25)
        out_img_path = demo_dir / f"annotated_{img_path.name}"
        draw_detections(img_path, dets, out_img_path)
        
        det_summary = "; ".join([f"{d['class']} ({d['conf']:.2f}, {d['model']})" for d in dets]) if dets else "None"
        smoke_results.append({
            "image": img_path.name,
            "source_ground_truth": get_class_from_filename(img_path.name) if "clutch" not in img_path.name else "clutch (synthetic)",
            "n_detections": len(dets),
            "detections": det_summary
        })

    # Save smoke test table
    smoke_csv = demo_dir / "detections_table.csv"
    with open(smoke_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["image", "source_ground_truth", "n_detections", "detections"])
        writer.writeheader()
        writer.writerows(smoke_results)
    print(f"Saved smoke test table to {smoke_csv}")

    # --- 2. CROSS-CHECK (a): Run B on 155 val images of yolo_draft ---
    print("\n=== RUNNING CROSS-CHECK (a): Model B on 155 val images of yolo_draft ===")
    from ultralytics import YOLO
    model_b = detector.model_b

    clutch_fp_by_class = defaultdict(lambda: {"total": 0, "fp_count": 0, "max_conf": 0.0})
    for img_path in val_images:
        cls = get_class_from_filename(img_path.name)
        clutch_fp_by_class[cls]["total"] += 1
        res = model_b.predict(str(img_path), conf=0.25, imgsz=640, verbose=False)[0]
        if len(res.boxes) > 0:
            clutch_fp_by_class[cls]["fp_count"] += 1
            confs = [float(b.conf[0].item()) for b in res.boxes]
            clutch_fp_by_class[cls]["max_conf"] = max(clutch_fp_by_class[cls]["max_conf"], max(confs))

    print("\n--- Cross-Check (a) Results (False Positives of Clutch on Real Photos) ---")
    print(f"{'Class':<15} | {'Val Images':<10} | {'Clutch FPs':<10} | {'FP Rate':<8} | {'Max Conf':<8}")
    print("-" * 60)
    total_val = 0
    total_fp = 0
    for cls in ["spark_plug", "carburetor", "air_filter", "exhaust", "drive_chain", "battery"]:
        stats = clutch_fp_by_class[cls]
        total_val += stats["total"]
        total_fp += stats["fp_count"]
        fp_rate = (stats["fp_count"] / stats["total"] * 100) if stats["total"] > 0 else 0
        print(f"{cls:<15} | {stats['total']:<10} | {stats['fp_count']:<10} | {fp_rate:6.1f}%  | {stats['max_conf']:.2f}")
    overall_fp_rate = (total_fp / total_val * 100) if total_val > 0 else 0
    print("-" * 60)
    print(f"{'TOTAL':<15} | {total_val:<10} | {total_fp:<10} | {overall_fp_rate:6.1f}%")

    # --- 3. CROSS-CHECK (b): Run A on engine-cover images ---
    print("\n=== RUNNING CROSS-CHECK (b): Model A on 183 engine-cover images ===")
    model_a = detector.model_a
    images_with_det = 0
    class_detections = defaultdict(int)

    for img_path in clutch_images:
        res = model_a.predict(str(img_path), conf=0.25, imgsz=640, verbose=False)[0]
        if len(res.boxes) > 0:
            images_with_det += 1
            for box in res.boxes:
                cid = int(box.cls[0].item())
                cname = CLASS_NAMES[cid]
                class_detections[cname] += 1

    print("\n--- Cross-Check (b) Results (Model A Detections on Synthetic Clutch Images) ---")
    print(f"Total engine-cover images tested: {len(clutch_images)}")
    print(f"Images with >=1 Model A detection: {images_with_det} ({images_with_det / len(clutch_images) * 100:.1f}%)")
    print("Detections by class:")
    for cname, count in sorted(class_detections.items(), key=lambda x: x[1], reverse=True):
        print(f"  {cname}: {count} boxes")
    if not class_detections:
        print("  None (0 detections)")

    # Save summary json
    summary = {
        "smoke_test_count": len(smoke_images),
        "cross_check_a": {
            "total_val_images": total_val,
            "total_clutch_fps": total_fp,
            "overall_fp_rate_pct": round(overall_fp_rate, 2),
            "by_class": {cls: clutch_fp_by_class[cls] for cls in clutch_fp_by_class}
        },
        "cross_check_b": {
            "total_tested": len(clutch_images),
            "images_with_any_detection": images_with_det,
            "pct_images_with_detection": round(images_with_det / len(clutch_images) * 100, 2),
            "detections_by_class": dict(class_detections)
        }
    }
    with open(demo_dir / "eval_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(f"\nSaved evaluation summary to {demo_dir / 'eval_summary.json'}")

if __name__ == "__main__":
    run_evaluation()

