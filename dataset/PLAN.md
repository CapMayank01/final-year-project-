# Aura Machina - Model Improvement & Delivery Plan

## 1. Verified Dataset Audit (from disk: `dataset/yolo_draft/`)
- **Total Images**: 775 (Train: 542, Val: 155, Test: 78)
- **Active Classes (6, fixed order)**:
  0: `spark_plug`, 1: `carburetor`, 2: `air_filter`, 3: `exhaust`, 4: `drive_chain`, 5: `battery`
- **Dropped Classes (0 images)**: `clutch`, `cdi_unit`, `kick_start_lever`
- **Label IDs Sanity**: Verified bounded in `[0, 5]` across all splits (`train`, `val`, `test`).
- **Disjointness**: 0 duplicate filenames, 0 MD5 hash collisions across splits.
- **Image & Box Counts per Split per Class**:
  - `spark_plug`: 140 train (278 boxes) | 40 val (76 boxes) | 20 test (49 boxes) | Total: 200 imgs (403 boxes)
  - `carburetor`: 137 train (417 boxes) | 39 val (117 boxes) | 20 test (78 boxes) | Total: 196 imgs (612 boxes)
  - `air_filter`: 139 train (269 boxes) | 40 val (77 boxes) | 20 test (22 boxes) | Total: 199 imgs (368 boxes)
  - `exhaust`: 42 train (40 boxes) | 12 val (14 boxes) | 6 test (6 boxes) | Total: 60 imgs (60 boxes)
  - `drive_chain`: 42 train (26 boxes) | 12 val (6 boxes) | 6 test (3 boxes) | Total: 60 imgs (35 boxes)
  - `battery`: 42 train (46 boxes) | 12 val (17 boxes) | 6 test (6 boxes) | Total: 60 imgs (69 boxes)
- **Low-Res Counts (manifest.csv)**:
  - `spark_plug`: 51
  - `carburetor`: 36
  - `air_filter`: 36
  - `exhaust`: 60 (all low-res; 6 marked `low_res_test`)
  - `drive_chain`: 4
  - `battery`: 60 (all low-res; 6 marked `low_res_test`)
  - Total low-res: 247 images

## 2. Experiments & Expected Time (Time budget: 90 mins total)
1. **Baseline B0 (`aura_v0_draft`)**: Already completed.
   - yolov10n, 100 epochs, best epoch 74, val mAP50=0.3996, mAP50-95=0.3248.
2. **E1 (`aura_e1_clean`)**:
   - Training-only label cleanup using B0 predictions (drop extreme-sized unconfirmed boxes <0.2% or >85% area; flag IoU>=0.7 conf>=0.6 wrong-class overlaps in `train_flags.csv`).
   - Dataset: `dataset/yolo_clean/`.
   - Model: yolov10n, 100 epochs, batch 8, workers 2, amp True.
   - Expected time: ~22 minutes.
3. **E2 (`aura_e2_v8n`)**:
   - Model: yolov8n.pt on the winner of {`yolo_draft`, `yolo_clean`}.
   - 100 epochs, batch 8, workers 2, amp True.
   - Expected time: ~20 minutes.
4. **E3 (`aura_e3_11n`)**:
   - Model: yolo11n.pt on the winner of {`yolo_draft`, `yolo_clean`}.
   - 100 epochs, batch 8, workers 2, amp True.
   - Expected time: ~20 minutes.
5. **Phase 3 Full-Data Model (`aura_v1_full`)**:
   - Train on all 775 images with winner's configuration, epochs = round(best_epoch * 1.1) (min 60), val=False.
   - Expected time: ~18-20 minutes.
   - Total estimated time: ~80 minutes (well within the 90 min budget).

## 3. Success & Selection Criteria
- Evaluated on **VAL split ONLY**.
- Primary metric: val **mAP50-95**.
- Tie-breaking rule (within 0.01 mAP50-95): prefer YOLOv8-style raw grid output (`[1, 10, 8400]`), then smaller parameter footprint.
- Realism guardrail: Differences $<0.05$ on individual classes with $\le 17$ boxes are treated as statistical noise.
- Preflight & Stop Conditions: Zero tolerance for data leakage, NaN loss, out-of-bounds IDs, or premature test split usage.

## 4. What We Will NOT Do
- We will NOT touch or evaluate the test split until Phase 3, and only if `test_triage.csv` exists with human verification (otherwise test evaluation is strictly skipped).
- We will NOT relabel `val` or `test` images.
- We will NOT claim any model-generated or model-cleaned labels are "verified" or "human-reviewed"; all are designated "model-assisted".
- We will NOT modify existing folders `dataset/yolo_draft/`, `dataset/staging/`, `dataset/raw/`, or `dataset/prelabel/v2_cleaned_labels/`.
- We will NOT commit weights or raw images to git.
- We will NOT attempt INT8 TFLite export on Windows.

