# Model Card: Aura Machina Detector (aura_v1_full)

## Model Overview
- **Model Name**: `aura_v1_full`
- **Architecture**: YOLOv10n (anchor-free decoupled head)
- **Target Platform**: Samsung Galaxy Tab A9 (4 GB RAM, MediaTek Helio G99), offline edge deployment
- **Input Resolution**: 640x640 (RGB, normalized 0.0 - 1.0, BCHW)
- **Output Tensor**: `[1, 10, 8400]` (Raw anchor grid: 4 bounding box coordinates + 6 class probabilities across 8,400 anchors)
- **Weights Available**:
  - `dataset/models/aura_v1_full_20261101_best.pt`
  - `dataset/models/aura_v1_full_20261101_best.onnx`
  - `dataset/models/aura_v1_full_20261101_last.pt`

---

## Classes & Target Part Scope
Fixed 6-class order:
0. `spark_plug`
1. `carburetor`
2. `air_filter`
3. `exhaust`
4. `drive_chain`
5. `battery`

*(Note: `clutch`, `cdi_unit`, and `kick_start_lever` currently have 0 usable training samples and are out of scope).*

---

## Dataset & Label Provenance
- **Total Training Images**: 775 images (all staged images included in full training).
- **Label Provenance**: Model-drafted via zero-shot Grounding DINO-tiny and cleaned with automated heuristic filters (aspect ratio pruning, out-of-frame clipping, duplicate suppression). **Labels are model-assisted and unreviewed by humans.**
- **Hardware & Environment**: Trained on NVIDIA GeForce RTX 2050 (4 GB VRAM) on Windows with PyTorch CUDA and FP16 AMP enabled (`batch=8`, `workers=2`, `imgsz=640`).

---

## Evaluation & Experiment Comparison
During Phase 2 exploration, models were evaluated strictly on the 155-image validation split (test split was never trained on and never evaluated):

| Model Run | Architecture | Dataset Split | Val mAP50 | Val mAP50-95 | Val Precision | Val Recall |
|---|---|---|---|---|---|---|
| **B0 (`aura_v0_draft`)** | **YOLOv10n** | **`yolo_draft`** | **0.3996** | **0.3248** | **0.5549** | **0.3833** |
| E3 (`aura_e3_11n`) | YOLO11n | `yolo_draft` | 0.3988 | 0.3175 | 0.4445 | 0.4416 |
| E1 (`aura_e1_clean`) | YOLOv10n | `yolo_clean` | 0.3758 | 0.3109 | 0.4852 | 0.3618 |
| E2 (`aura_e2_v8n`) | YOLOv8n | `yolo_draft` | 0.3849 | 0.3069 | 0.4565 | 0.3890 |

**Winner**: YOLOv10n trained on `yolo_draft` achieved the highest validation mAP50-95 (0.3248). Full training was executed for 81 epochs (`round(74 * 1.1)`).

---

## Known Weaknesses & Limitations
1. **Low-Resolution Parts**: Exhaust and battery images from Person 2 were forwarded via WhatsApp and heavily downsampled/recompressed (shorter side <= 320 px). The model may struggle on high-resolution camera feeds without appropriate preprocessing.
2. **Carburetor vs Air Filter Ambiguity**: Due to close mechanical proximity on motorcycles, background engine textures and hoses occasionally trigger false positives between carburetor and air filter.
3. **Model-Drafted Training Noise**: Labels contain residual noise and slight box shifts from the automated zero-shot draft process.
4. **Test Evaluation Status**: Test evaluation was SKIPPED per hard protocol guidelines because ground truth labels have not yet undergone human review.

---

## Intended Use
- Intended strictly as a development prototype / edge detector for Android app development and UI integration.
- Not certified for safety-critical diagnostics or automated mechanical servicing without human verification.

---

## Android ONNX Runtime Integration & Decoding

The ONNX model outputs tensor `output0` of shape `[1, 10, 8400]`:
- Dimension 0: Batch size (1)
- Dimension 1: 10 attributes per anchor:
  - Channels `[0:4]`: `cx, cy, w, h` (box center coordinates and dimensions normalized to `[0, 1]` relative to 640x640)
  - Channels `[4:10]`: Class scores / probabilities for the 6 classes (`spark_plug`, `carburetor`, `air_filter`, `exhaust`, `drive_chain`, `battery`)
- Dimension 2: 8,400 anchor candidate locations across 3 feature pyramid scales (80x80, 40x40, 20x20).

### Decoding Pseudocode for Android (Kotlin / Java)
```kotlin
fun postprocess(outputTensor: FloatArray, confThreshold: Float = 0.25f, iouThreshold: Float = 0.45f): List<Detection> {
    val numAnchors = 8400
    val numChannels = 10
    val numClasses = 6
    val candidates = mutableListOf<Detection>()

    for (i in 0 until numAnchors) {
        // Extract class scores: channels 4 to 9
        var maxScore = -1f
        var maxClass = -1
        for (c in 0 until numClasses) {
            val score = outputTensor[(4 + c) * numAnchors + i]
            if (score > maxScore) {
                maxScore = score
                maxClass = c
            }
        }

        if (maxScore >= confThreshold) {
            val cx = outputTensor[0 * numAnchors + i]
            val cy = outputTensor[1 * numAnchors + i]
            val w  = outputTensor[2 * numAnchors + i]
            val h  = outputTensor[3 * numAnchors + i]

            val left   = cx - w / 2f
            val top    = cy - h / 2f
            val right  = cx + w / 2f
            val bottom = cy + h / 2f

            candidates.add(Detection(RectF(left, top, right, bottom), maxClass, maxScore))
        }
    }

    // Apply Non-Maximum Suppression (NMS)
    return applyNMS(candidates, iouThreshold)
}
```

---

## Reproduction Commands
```bash
# 1. Environment: Python 3.13 in C:\aura_train\venv (PyTorch + CUDA)
# 2. Build full dataset:
python scripts/prepare_full_dataset.py --winner-source draft

# 3. Train final model:
python C:\aura_train\train_full.py

# 4. Finalize deliverables (ONNX export, benchmark, copy weights, preview sheet):
python scripts/finalize_phase3.py
```

---

## Two-model pipeline

The system integrates a two-model inference pipeline (`dataset/pipeline/aura_pipeline.py`) running Detector A and Detector B2 concurrently.

### 1. Classes & Order
Unified 7-class indexing defined in `dataset/pipeline/class_names.json`:
- `0`: `spark_plug` (Detector A)
- `1`: `carburetor` (Detector A)
- `2`: `air_filter` (Detector A)
- `3`: `exhaust` (Detector A)
- `4`: `drive_chain` (Detector A)
- `5`: `battery` (Detector A)
- `6`: `clutch` (Detector B2, engine side cover)

### 2. Model Deliverables & Files
- **Detector A (6-class, unchanged)**:
  - `dataset/models/aura_v1_full_20261101_last.pt`
  - `dataset/models/aura_v1_full_20261101_full.onnx` (raw output shape `[1, 10, 8400]`)
- **Detector B2 (single-class clutch, negative-trained)**:
  - `dataset/models/aura_clutch_v2_full_20261109_last.pt`
  - `dataset/models/aura_clutch_v2_full_20261109_clutch_v2_full.onnx` (raw output shape `[1, 5, 8400]`)
- **Pipeline & Config**:
  - `dataset/pipeline/aura_pipeline.py`
  - `dataset/pipeline/class_names.json`
  - `dataset/pipeline/README.md`

### 3. Cross-Model Merge Rule
- Independent confidence thresholds (default: `conf=0.25`).
- Internal NMS is preserved within each detector.
- Detector B2's output ID 0 is remapped to 6 (`clutch`).
- **Two-stage Cross-Model NMS**:
  1. *Stage 1 (Engine Cover Override)*: Any Detector B2 box with confidence $\ge t_B$ (default: `0.5`, configurable) suppresses any Detector A box of class `carburetor` or `air_filter` having an $\text{IoU} \ge 0.5$ against it (Detector A was never trained on engine covers and misidentifies them as carburetor/air_filter).
  2. *Stage 2 (Standard Cross-Model NMS)*: For all other overlapping pairs between Detector A and Detector B2 where $\text{IoU} \ge 0.6$, the box with higher confidence score is retained and the lower-confidence box is suppressed. Equal-confidence ties default to Detector A.

### 4. Data Provenance & Limitations of Detector B / B2
- Source cover data provenance: 193 grid crops cut from 3 collage sheets (`collage2`, `contact_sheet`, `gallery1`), suspected synthetic, not original photographs.
- Labels were generated via zero-shot Grounding DINO-tiny and automated coverage filtering; no human verification was performed.
- B2 training incorporated isolated part photographs (Type A) from `yolo_draft` as background negative samples (empty label files: 143 in train, 66 in val; total 209 negatives in final fit).
- **B has no accuracy figure on real photographs**; suspected synthetic cover images; no real-photo accuracy figure for B. In validation testing against negative isolated real part photos (Type A), B2 achieved 0.0% false positives at `conf >= 0.25`.



