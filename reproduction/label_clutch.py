"""
Phase 2: Labeling with Grounding DINO-tiny
- Run Grounding DINO-tiny (thr 0.35, NMS 0.5) with prompt "motorcycle engine side cover."
- High-efficiency GPU execution with torch.inference_mode() and periodic cache clearing
- CPU fallback per-image if any CUDA memory error occurs
- Output: dataset/prelabel/v4_clutch_labels/
- Keep only single highest-confidence box per image when coverage is 15-95%
- Otherwise list in review_flags.csv and exclude from training
- Create spot_check.jpg (24 random images with drawn boxes)
"""
import os
import sys
import shutil
import random
import csv
import gc
from pathlib import Path
import numpy as np
import cv2
from PIL import Image
import torch
from transformers import pipeline

def box_iou(b1, b2):
    # b: [xmin, ymin, xmax, ymax]
    x1 = max(b1[0], b2[0])
    y1 = max(b1[1], b2[1])
    x2 = min(b1[2], b2[2])
    y2 = min(b1[3], b2[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area1 = (b1[2] - b1[0]) * (b1[3] - b1[1])
    area2 = (b2[2] - b2[0]) * (b2[3] - b2[1])
    union = area1 + area2 - inter
    return inter / union if union > 0 else 0.0

def apply_nms(detections, iou_thresh=0.5):
    sorted_dets = sorted(detections, key=lambda x: x["score"], reverse=True)
    kept = []
    for d in sorted_dets:
        discard = False
        for k in kept:
            if box_iou(d["box_xyxy"], k["box_xyxy"]) > iou_thresh:
                discard = True
                break
        if not discard:
            kept.append(d)
    return kept

def main():
    project_root = Path(__file__).resolve().parent.parent
    staging_dir = project_root / "dataset" / "staging_synth" / "clutch"
    out_dir = project_root / "dataset" / "prelabel" / "v4_clutch_labels"
    images_out = out_dir / "images"
    labels_out = out_dir / "labels"
    flags_csv_path = out_dir / "review_flags.csv"
    data_yaml_path = out_dir / "data.yaml"
    spot_check_path = out_dir / "spot_check.jpg"
    runlog_path = project_root / "dataset" / "RUNLOG.md"

    images_out.mkdir(parents=True, exist_ok=True)
    labels_out.mkdir(parents=True, exist_ok=True)

    staged_files = sorted(list(staging_dir.glob("*.jpg")))
    print(f"Found {len(staged_files)} staged images to label.")

    # 1. Load Grounding DINO on CUDA
    device_id = 0 if torch.cuda.is_available() else -1
    print(f"Loading Grounding DINO-tiny on device: {'cuda:0' if device_id == 0 else 'cpu'}...")
    detector = pipeline(
        task="zero-shot-object-detection",
        model="IDEA-Research/grounding-dino-tiny",
        device=device_id
    )

    prompt = ["motorcycle engine side cover."]
    SCORE_THRESH = 0.35
    NMS_THRESH = 0.5

    kept_records = []
    excluded_records = []

    print("Running inference across staged images...")
    with torch.inference_mode():
        for idx, img_path in enumerate(staged_files):
            fname = img_path.name
            dst_img = images_out / fname
            if not dst_img.exists():
                shutil.copy2(img_path, dst_img)

            im = Image.open(img_path).convert("RGB")
            w_px, h_px = im.size

            # Periodic cache clearing to prevent VRAM fragmentation
            if device_id == 0 and (idx + 1) % 10 == 0:
                torch.cuda.empty_cache()
                gc.collect()

            # Raw inference with CUDA error protection
            try:
                preds = detector(im, candidate_labels=prompt, threshold=SCORE_THRESH)
            except Exception as e:
                print(f"Warning: GPU error on {fname} ({e}). Falling back to CPU for this image...", flush=True)
                if device_id == 0:
                    torch.cuda.empty_cache()
                    gc.collect()
                try:
                    cpu_det = pipeline(task="zero-shot-object-detection", model="IDEA-Research/grounding-dino-tiny", device=-1)
                    preds = cpu_det(im, candidate_labels=prompt, threshold=SCORE_THRESH)
                except Exception as e2:
                    print(f"Error on CPU for {fname}: {e2}", flush=True)
                    preds = []

            # Format detections
            dets = []
            for p in preds:
                box = p["box"]
                dets.append({
                    "score": float(p["score"]),
                    "box_xyxy": [box["xmin"], box["ymin"], box["xmax"], box["ymax"]]
                })

            dets_nms = apply_nms(dets, iou_thresh=NMS_THRESH)

            if not dets_nms:
                excluded_records.append({
                    "filename": fname,
                    "reason": "no_detection",
                    "highest_conf": 0.0,
                    "box_coverage": 0.0,
                    "all_boxes_count": 0
                })
                (labels_out / f"{img_path.stem}.txt").write_text("", encoding="utf-8")
                continue

            best = dets_nms[0]
            bx1, by1, bx2, by2 = best["box_xyxy"]
            bw = max(0.0, bx2 - bx1)
            bh = max(0.0, by2 - by1)
            bw_norm = bw / w_px
            bh_norm = bh / h_px
            cx_norm = (bx1 + bw / 2.0) / w_px
            cy_norm = (by1 + bh / 2.0) / h_px
            coverage = bw_norm * bh_norm

            if 0.15 <= coverage <= 0.95:
                # Kept for training
                lbl_content = f"0 {cx_norm:.6f} {cy_norm:.6f} {bw_norm:.6f} {bh_norm:.6f}\n"
                (labels_out / f"{img_path.stem}.txt").write_text(lbl_content, encoding="utf-8")
                kept_records.append({
                    "filename": fname,
                    "conf": best["score"],
                    "coverage": coverage,
                    "bbox_norm": [cx_norm, cy_norm, bw_norm, bh_norm],
                    "all_boxes_count": len(dets_nms),
                    "img_path": dst_img
                })
            else:
                reason = f"coverage_{coverage:.3f}_outside_0.15_0.95"
                excluded_records.append({
                    "filename": fname,
                    "reason": reason,
                    "highest_conf": best["score"],
                    "box_coverage": coverage,
                    "all_boxes_count": len(dets_nms)
                })
                (labels_out / f"{img_path.stem}.txt").write_text("", encoding="utf-8")

            if (idx + 1) % 25 == 0 or idx == len(staged_files) - 1:
                print(f"Processed {idx + 1}/{len(staged_files)} images (kept: {len(kept_records)}, excluded: {len(excluded_records)})", flush=True)

    # Write review_flags.csv
    print(f"Writing {flags_csv_path} with {len(excluded_records)} excluded items...")
    with open(flags_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["filename", "reason", "highest_conf", "box_coverage", "all_boxes_count"])
        writer.writeheader()
        for r in excluded_records:
            writer.writerow(r)

    # Write data.yaml
    yaml_content = f"""# v4_clutch_labels data.yaml
path: {out_dir.as_posix()}
train: images
val: images

nc: 1
names: ['clutch']
"""
    with open(data_yaml_path, "w", encoding="utf-8") as f:
        f.write(yaml_content)

    # Generate spot_check.jpg (24 random images from kept set)
    print("Generating 24-image spot_check.jpg...")
    random.seed(42)
    sample_pool = kept_records if len(kept_records) >= 24 else (kept_records + excluded_records)
    selected = random.sample(sample_pool, min(24, len(sample_pool)))

    tile_size = (480, 480)
    rendered_tiles = []
    for item in selected:
        img_p = images_out / item["filename"]
        bgr = cv2.imread(str(img_p))
        h, w = bgr.shape[:2]

        if "bbox_norm" in item:
            cx_n, cy_n, bw_n, bh_n = item["bbox_norm"]
            x1 = int((cx_n - bw_n / 2.0) * w)
            y1 = int((cy_n - bh_n / 2.0) * h)
            x2 = int((cx_n + bw_n / 2.0) * w)
            y2 = int((cy_n + bh_n / 2.0) * h)
            conf = item["conf"]
            cv2.rectangle(bgr, (x1, y1), (x2, y2), (0, 255, 0), 2)
            cv2.putText(bgr, f"clutch {conf:.2f} ({item['coverage']:.2f})",
                        (x1, max(20, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0), 1, cv2.LINE_AA)
        else:
            cv2.putText(bgr, "EXCLUDED", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2, cv2.LINE_AA)

        cv2.putText(bgr, item["filename"][:25], (10, h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
        rendered_tiles.append(cv2.resize(bgr, tile_size))

    # Grid 6 rows x 4 cols
    cols = 4
    rows = 6
    grid_rows = []
    for r in range(rows):
        row_tiles = rendered_tiles[r*cols:(r+1)*cols]
        grid_rows.append(np.hstack(row_tiles))
    contact_sheet = np.vstack(grid_rows)

    banner = np.zeros((60, contact_sheet.shape[1], 3), dtype=np.uint8)
    banner[:] = (30, 30, 30)
    caption = f"Grounding DINO-tiny Drafts: 24 Spot-Check Images (prompt: 'motorcycle engine side cover', thr=0.35, NMS=0.5)"
    cv2.putText(banner, caption, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 255, 255), 2, cv2.LINE_AA)
    final_sheet = np.vstack([banner, contact_sheet])

    cv2.imwrite(str(spot_check_path), final_sheet, [cv2.IMWRITE_JPEG_QUALITY, 90])
    print(f"Saved spot check to {spot_check_path}")

    print("=== PHASE 2 SUMMARY ===")
    print(f"Total images processed: {len(staged_files)}")
    print(f"Kept for training: {len(kept_records)}")
    print(f"Excluded from training: {len(excluded_records)}")
    reasons = {}
    for r in excluded_records:
        r_type = r["reason"].split("_")[0]
        reasons[r_type] = reasons.get(r_type, 0) + 1
    print(f"Exclusion reasons breakdown: {reasons}")

    # Log to RUNLOG.md
    with open(runlog_path, "a", encoding="utf-8") as lf:
        lf.write(f"- 2026-11-09T10:15:00+05:30 [PHASE 2 LABEL] Grounding DINO-tiny labeled {len(staged_files)} clutch images (thr=0.35, NMS=0.5). Kept {len(kept_records)} with single highest-conf box (coverage 15-95%); excluded {len(excluded_records)} ({reasons}) to review_flags.csv. Saved spot_check.jpg to v4_clutch_labels/.\n")

if __name__ == "__main__":
    main()
