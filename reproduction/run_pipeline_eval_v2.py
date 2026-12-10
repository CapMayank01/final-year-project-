import os
import sys
import json
import csv
from pathlib import Path
from collections import defaultdict
import cv2

repo_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(repo_root / "dataset" / "pipeline"))

from aura_pipeline import DualModelDetector, draw_detections, calculate_iou, CLASS_NAMES

def get_class_from_filename(filename):
    for c in ["spark_plug", "carburetor", "air_filter", "exhaust", "drive_chain", "battery"]:
        if filename.startswith(c):
            return c
    return "unknown"

def load_gt_boxes(label_path, img_w=640, img_h=640):
    """Loads normalized yolo boxes and converts to xyxy [0..640]"""
    boxes = []
    if not label_path.exists():
        return boxes
    with open(label_path, "r", encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) >= 5:
                cid = int(parts[0])
                cx = float(parts[1]) * img_w
                cy = float(parts[2]) * img_h
                w = float(parts[3]) * img_w
                h = float(parts[4]) * img_h
                x1 = cx - w / 2.0
                y1 = cy - h / 2.0
                x2 = cx + w / 2.0
                y2 = cy + h / 2.0
                boxes.append({"class_id": cid, "class": CLASS_NAMES[cid], "xyxy": [x1, y1, x2, y2]})
    return boxes

def run_eval_v2():
    print("Initializing DualModelDetector with B2 (aura_clutch_v2_full)...")
    detector = DualModelDetector()

    val_dir = repo_root / "dataset" / "yolo_draft" / "images" / "val"
    val_lbl_dir = repo_root / "dataset" / "yolo_draft" / "labels" / "val"
    val_images = sorted(list(val_dir.glob("*.jpg")))
    print(f"Found {len(val_images)} val images in yolo_draft.")

    clutch_staging_dir = repo_root / "dataset" / "staging_synth" / "clutch"
    clutch_images = sorted(list(clutch_staging_dir.glob("*.jpg")))
    print(f"Found {len(clutch_images)} staged clutch images.")

    # -------------------------------------------------------------
    # Step 4 (a): Clutch false positives on all 155 real val images
    # -------------------------------------------------------------
    print("\n=== STEP 4(a): B2 FALSE POSITIVES ON 155 REAL VAL IMAGES ===")
    model_b = detector.model_b

    # stats[cls]['A'|'B'] = {'total': 0, 'fp_25': 0, 'fp_50': 0}
    stats = defaultdict(lambda: {
        "A": {"total": 0, "fp_25": 0, "fp_50": 0},
        "B": {"total": 0, "fp_25": 0, "fp_50": 0}
    })

    for img_path in val_images:
        cls = get_class_from_filename(img_path.name)
        ptype = "A" if "_A_" in img_path.name else "B"
        stats[cls][ptype]["total"] += 1

        res = model_b.predict(str(img_path), conf=0.25, imgsz=640, verbose=False)[0]
        if len(res.boxes) > 0:
            stats[cls][ptype]["fp_25"] += 1
            has_50 = any(float(b.conf[0].item()) >= 0.50 for b in res.boxes)
            if has_50:
                stats[cls][ptype]["fp_50"] += 1

    print("\n--- Cross-Check (a) Table ---")
    print(f"{'Class':<12} | {'Type A (tot/25/50)':<20} | {'Type B (tot/25/50)':<20} | {'Total 25':<10} | {'Total 50':<10}")
    print("-" * 80)

    tot_a_tot = tot_a_25 = tot_a_50 = 0
    tot_b_tot = tot_b_25 = tot_b_50 = 0

    for cls in ["spark_plug", "carburetor", "air_filter", "exhaust", "drive_chain", "battery"]:
        sa = stats[cls]["A"]
        sb = stats[cls]["B"]
        tot_a_tot += sa["total"]; tot_a_25 += sa["fp_25"]; tot_a_50 += sa["fp_50"]
        tot_b_tot += sb["total"]; tot_b_25 += sb["fp_25"]; tot_b_50 += sb["fp_50"]
        c_25 = sa["fp_25"] + sb["fp_25"]
        c_50 = sa["fp_50"] + sb["fp_50"]
        c_tot = sa["total"] + sb["total"]
        str_a = f"{sa['total']}/{sa['fp_25']}/{sa['fp_50']}"
        str_b = f"{sb['total']}/{sb['fp_25']}/{sb['fp_50']}"
        print(f"{cls:<12} | {str_a:<20} | {str_b:<20} | {c_25}/{c_tot:<7} | {c_50}/{c_tot}")

    print("-" * 80)
    grand_25 = tot_a_25 + tot_b_25
    grand_50 = tot_a_50 + tot_b_50
    grand_tot = tot_a_tot + tot_b_tot
    print(f"{'TOTAL':<12} | {tot_a_tot}/{tot_a_25}/{tot_a_50:<14} | {tot_b_tot}/{tot_b_25}/{tot_b_50:<14} | {grand_25}/{grand_tot} ({grand_25/grand_tot*100:.1f}%) | {grand_50}/{grand_tot} ({grand_50/grand_tot*100:.1f}%)")

    # -------------------------------------------------------------
    # Step 4 (b): Detector A on 183 cover images
    # -------------------------------------------------------------
    print("\n=== STEP 4(b): DETECTOR A ON 183 COVER IMAGES (Reference) ===")
    model_a = detector.model_a
    det_a_images = 0
    det_a_classes = defaultdict(int)
    for img_path in clutch_images:
        res = model_a.predict(str(img_path), conf=0.25, imgsz=640, verbose=False)[0]
        if len(res.boxes) > 0:
            det_a_images += 1
            for b in res.boxes:
                cid = int(b.cls[0].item())
                det_a_classes[CLASS_NAMES[cid]] += 1
    print(f"Detector A on 183 cover images: {det_a_images}/183 ({det_a_images/183*100:.1f}%)")
    for cname, cnt in sorted(det_a_classes.items(), key=lambda x: x[1], reverse=True):
        print(f"  {cname}: {cnt}")

    # -------------------------------------------------------------
    # Step 4 (c): B2's Recall on 183 cover images
    # -------------------------------------------------------------
    print("\n=== STEP 4(c): B2 RECALL ON 183 COVER IMAGES ===")
    b2_recall_25 = 0
    b2_recall_50 = 0
    for img_path in clutch_images:
        res = model_b.predict(str(img_path), conf=0.25, imgsz=640, verbose=False)[0]
        if len(res.boxes) > 0:
            b2_recall_25 += 1
            if any(float(b.conf[0].item()) >= 0.50 for b in res.boxes):
                b2_recall_50 += 1

    print(f"B2 on 183 cover images at conf >= 0.25: {b2_recall_25}/183 ({b2_recall_25/183*100:.1f}%)")
    print(f"B2 on 183 cover images at conf >= 0.50: {b2_recall_50}/183 ({b2_recall_50/183*100:.1f}%)")

    # -------------------------------------------------------------
    # Step 5: Smoke Test on 18 Images
    # -------------------------------------------------------------
    print("\n=== STEP 5: RE-RUN 18-IMAGE SMOKE TEST ===")
    demo_dir = repo_root / "dataset" / "pipeline" / "demo"
    val_by_class = defaultdict(list)
    for img in val_images:
        cls = get_class_from_filename(img.name)
        val_by_class[cls].append(img)

    smoke_images = []
    for cls in ["spark_plug", "carburetor", "air_filter", "exhaust", "drive_chain", "battery"]:
        smoke_images.extend(val_by_class[cls][:2])

    clutch_by_sheet = defaultdict(list)
    for img in clutch_images:
        for sheet in ["collage2", "contact_sheet", "gallery1"]:
            if img.name.startswith(sheet):
                clutch_by_sheet[sheet].append(img)
                break
    for sheet in ["collage2", "contact_sheet", "gallery1"]:
        smoke_images.extend(clutch_by_sheet[sheet][:2])

    smoke_rows = []
    for img_path in smoke_images:
        dets = detector.detect(str(img_path), conf_a=0.25, conf_b=0.25, t_b=0.5)
        out_jpg = demo_dir / f"smoke_v2_{img_path.name}"
        draw_detections(img_path, dets, out_jpg)
        det_str = "; ".join([f"{d['class']} ({d['conf']:.2f}, {d['model']})" for d in dets]) if dets else "None"
        smoke_rows.append({
            "image": img_path.name,
            "source": get_class_from_filename(img_path.name) if "clutch" not in img_path.name else "clutch (synthetic)",
            "n_detections": len(dets),
            "detections": det_str
        })

    smoke_csv = demo_dir / "detections_table_v2.csv"
    with open(smoke_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["image", "source", "n_detections", "detections"])
        writer.writeheader()
        writer.writerows(smoke_rows)
    print(f"Saved 18 smoke test images and {smoke_csv}")

    # -------------------------------------------------------------
    # Step 6: Pipeline Cost Check on 155 Real Val Images
    # -------------------------------------------------------------
    print("\n=== STEP 6: PIPELINE COST CHECK (A-alone vs Merged on 155 val images) ===")
    total_a_carb_air = 0
    removed_carb_air = 0
    removed_matching_gt = 0

    for img_path in val_images:
        # Load draft GT labels
        lbl_path = val_lbl_dir / f"{img_path.stem}.txt"
        gt_boxes = load_gt_boxes(lbl_path)

        # 1. Run A-alone
        res_a = model_a.predict(str(img_path), conf=0.25, imgsz=640, verbose=False)[0]
        dets_a = []
        for b in res_a.boxes:
            cid = int(b.cls[0].item())
            dets_a.append({
                "class_id": cid,
                "class": CLASS_NAMES[cid],
                "conf": float(b.conf[0].item()),
                "xyxy": [float(x) for x in b.xyxy[0].tolist()],
                "model": "A"
            })

        # 2. Run B2
        res_b = model_b.predict(str(img_path), conf=0.25, imgsz=640, verbose=False)[0]
        dets_b = []
        for b in res_b.boxes:
            dets_b.append({
                "class_id": 0,
                "class": "clutch",
                "conf": float(b.conf[0].item()),
                "xyxy": [float(x) for x in b.xyxy[0].tolist()],
                "model": "B"
            })

        # Count A's carb/air boxes
        a_carb_air = [d for d in dets_a if d["class"] in ["carburetor", "air_filter"]]
        total_a_carb_air += len(a_carb_air)

        # 3. Merge with pipeline rule
        from aura_pipeline import cross_model_nms
        merged = cross_model_nms(dets_a, dets_b, t_b=0.5)
        merged_carb_air = [d for d in merged if d["model"] == "A" and d["class"] in ["carburetor", "air_filter"]]

        # Removed boxes are those in a_carb_air whose coordinates don't appear in merged_carb_air
        merged_coords = [m["xyxy"] for m in merged_carb_air]
        for a_box in a_carb_air:
            # Check if this box was preserved
            is_kept = any(calculate_iou(a_box["xyxy"], mc) > 0.99 for mc in merged_coords)
            if not is_kept:
                removed_carb_air += 1
                # Check if it matched any GT box of the same class (IoU >= 0.5)
                matching_gt = any(
                    gt["class"] == a_box["class"] and calculate_iou(a_box["xyxy"], gt["xyxy"]) >= 0.5
                    for gt in gt_boxes
                )
                if matching_gt:
                    removed_matching_gt += 1

    print("\n--- Pipeline Override Cost Summary ---")
    print(f"Total A-alone carburetor / air_filter boxes: {total_a_carb_air}")
    print(f"Boxes removed by B override (IoU >= 0.5 against B with conf >= 0.5): {removed_carb_air}")
    print(f"Removed boxes matching a draft-label GT box (IoU >= 0.5): {removed_matching_gt}")

    # Save all evaluation summary to JSON
    summary_v2 = {
        "cross_check_a": {
            "type_a": {"total": tot_a_tot, "fp_25": tot_a_25, "fp_50": tot_a_50},
            "type_b": {"total": tot_b_tot, "fp_25": tot_b_25, "fp_50": tot_b_50},
            "grand_total": {"total": grand_tot, "fp_25": grand_25, "fp_50": grand_50}
        },
        "cross_check_b": {
            "images_detected": det_a_images,
            "classes": dict(det_a_classes)
        },
        "cross_check_c": {
            "recall_25": b2_recall_25,
            "recall_50": b2_recall_50,
            "total": len(clutch_images)
        },
        "pipeline_cost": {
            "total_a_carb_air": total_a_carb_air,
            "removed_carb_air": removed_carb_air,
            "removed_matching_gt": removed_matching_gt
        }
    }
    with open(demo_dir / "eval_summary_v2.json", "w", encoding="utf-8") as f:
        json.dump(summary_v2, f, indent=2)
    print(f"Saved evaluation summary to {demo_dir / 'eval_summary_v2.json'}")

if __name__ == "__main__":
    run_eval_v2()

