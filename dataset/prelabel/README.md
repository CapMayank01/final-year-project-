# Dataset Prelabeling & Model-Assisted Annotations

This directory contains the model-assisted draft annotations generated for the 595 staged images in `dataset/staging/`.

> **CRITICAL DISCLAIMER**:
> Every bounding box and label in this directory is an **unreviewed machine draft** produced by an automated open-vocabulary detector. No box or label should be considered ground truth until a human annotator has reviewed and corrected it in Roboflow. In research papers and documentation, this workflow must be described strictly as **model-assisted labelling** (never manual ground truth).

---

## Directory Overview

```
dataset/prelabel/
├── README.md               # This documentation file
├── scripts/                # Generation and post-processing scripts
│   ├── run_pilot.py        # Pilot auto-labeling script (45 images)
│   ├── run_full.py         # Full dataset inference pipeline (595 images)
│   └── clean_labels.py     # Rule-based label cleanup and prioritization script
├── v1_draft_labels/        # Raw detector output (Reference Archive)
│   ├── images/             # 595 image copies
│   ├── labels/             # 595 raw YOLO txt files (1,290 draft boxes)
│   ├── data.yaml           # 8-class YOLO configuration
│   ├── review_priority.csv # Initial review prioritization
│   ├── detections_checkpoint.jsonl # Complete per-box detection logs
│   ├── spot_check_1..3.jpg # 16-sample contact sheets from the raw run
│   └── pilot/              # The initial 45-image pilot run archive & previews
└── v2_cleaned_labels/      # Rule-cleaned version (UPLOAD TARGET FOR ROBOFLOW)
    ├── images/             # 595 image copies
    ├── labels/             # 595 cleaned YOLO txt files (1,146 candidate boxes)
    ├── data.yaml           # 8-class YOLO configuration
    ├── detections.json     # Intermediate per-box detections with confidence scores
    ├── review_priority.csv # Prioritized review ledger (manual_check, manual_review, auto_cleaned)
    ├── spot_check_auto_cleaned.jpg # Contact sheet of auto-cleaned Type A images
    └── spot_check_manual_check.jpg # Contact sheet of flagged ambiguous Type A images
```

---

## Label Versions

### 1. `v1_draft_labels` (Raw Detector Output)
- **Model**: `IDEA-Research/grounding-dino-tiny` on `cuda:0`.
- **Text Queries**: `"spark plug"`, `"carburetor"`, `"air filter box"` (classes 0, 1, 2) evaluated across all 595 images.
- **Inference Parameters**: Score threshold `0.35`, class-agnostic NMS IoU threshold `0.5`.
- **Detections**: Generated **1,290 draft boxes** across 595 images in 22.9 minutes.
- **Purpose**: Kept as an immutable historical record of raw zero-shot model proposals prior to domain-specific filtering.

### 2. `v2_cleaned_labels` (Rule-Cleaned Version)
Post-processed using metadata heuristics from image naming conventions (`_A_` = isolated component, `_B_` = on bike):

- **Type A (Isolated parts, 298 images)**:
  - **Auto-cleaned (219 images)**: Only the single highest-scoring box was retained, and its class ID was aligned to the source folder's class (`spark_plug` $\to$ 0, `carburetor` $\to$ 1, `air_filter` $\to$ 2). Exactly **108 boxes** were relabelled to match the folder class.
  - **Manual check (79 images)**: If another distinct box with $\text{score} \ge 0.5$ had $\text{IoU} < 0.3$ with the primary box, the image was flagged as ambiguous (potential multiple parts or false positives). Draft labels were preserved untouched for human inspection (`action = manual_check`).
- **Type B (On-bike parts, 297 images)**:
  - All original draft boxes were preserved unchanged and marked for human verification (`action = manual_review`), as on-bike scenes can legitimately contain multiple visible components.
- **Total Boxes After Cleanup**: **1,146 boxes** (144 redundant overlapping or secondary boxes removed from isolated part photos).

---

## Roboflow Upload Guide

- **Target Folder to Upload**: Use **`v2_cleaned_labels/`** (`v2_cleaned_labels/images/` and `v2_cleaned_labels/labels/`).
- **Frozen Class Order (8 Classes, `nc: 8`)**:
  ```yaml
  names:
    0: spark_plug
    1: carburetor
    2: air_filter
    3: exhaust
    4: clutch
    5: drive_chain
    6: cdi_unit
    7: battery
  ```
- **Note on Classes 3–7**:
  Classes 3 through 7 (`exhaust`, `clutch`, `drive_chain`, `cdi_unit`, `battery`) currently have **zero draft boxes** because the open-vocabulary detector queries were restricted to the three classes present in staging. They will be populated during subsequent collection and annotation phases.
- **Human Verification Workflow**:
  Use `v2_cleaned_labels/review_priority.csv` to guide annotation review:
  1. Inspect the **79 `manual_check`** images first (flagged isolated photos with competing high-confidence boxes).
  2. Inspect the **297 `manual_review`** images (on-bike photos requiring multi-part verification).
  3. Spot-check the **219 `auto_cleaned`** single-box isolated images.

