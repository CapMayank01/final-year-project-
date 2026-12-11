# Aura Machina Dual-Model Inference Pipeline

This pipeline executes Detector A (6-class motorcycle component detector) and Detector B2 (single-class motorcycle engine cover detector, trained with negative samples) side-by-side with two-stage cross-model Non-Maximum Suppression (NMS).

## Classes (Fixed Order 0..6)
Defined in `dataset/pipeline/class_names.json`:
- `0`: `spark_plug` (Detector A)
- `1`: `carburetor` (Detector A)
- `2`: `air_filter` (Detector A)
- `3`: `exhaust` (Detector A)
- `4`: `drive_chain` (Detector A)
- `5`: `battery` (Detector A)
- `6`: `clutch` (Detector B2, engine side cover)

## Model Weights
- **Detector A**: `dataset/models/aura_v1_full_20261101_last.pt` (or `.onnx` output shape `[1, 10, 8400]`)
- **Detector B2**: `dataset/models/aura_clutch_v2_full_20261109_last.pt` (or `.onnx` output shape `[1, 5, 8400]`)

## Cross-Model Merge Rule
1. Detections from Detector A and Detector B2 are collected with independent confidence thresholds (default: `conf=0.25`).
2. Detector B2's class ID 0 is remapped to class ID 6 (`clutch`).
3. **Stage 1 - Engine Cover Override Rule**:
   - A Detector B2 box with confidence $\ge t_B$ (default: `0.5`, configurable via `--tb`) suppresses any Detector A box of class `carburetor` or `air_filter` that has an $\text{IoU} \ge 0.5$ against it (Detector A was never trained on engine covers and misidentifies them as carburetor/air_filter).
4. **Stage 2 - Standard Cross-Model NMS Rule (otherwise)**:
   - For all other overlapping pairs between Detector A and Detector B2 where $\text{IoU} \ge 0.6$:
     - The bounding box with higher confidence score is retained.
     - The lower confidence box is suppressed.
     - If confidences are identical, Detector A is preferred.

## Usage Commands

### 1. Run Pipeline Self-Test
Validates the cross-model NMS merge logic (all 8 checks, including Rule (i) override) without loading model weights:
```bash
python dataset/pipeline/aura_pipeline.py --self-test
```

### 2. Run Inference on a Single Image
Generates an annotated image and JSON predictions:
```bash
python dataset/pipeline/aura_pipeline.py --image path/to/image.jpg --out path/to/output.jpg --json path/to/output.json
```

### 3. Run Inference on a Folder of Images
```bash
python dataset/pipeline/aura_pipeline.py --folder path/to/image_dir/
```

### 4. Custom Confidence Thresholds & Override Threshold
```bash
python dataset/pipeline/aura_pipeline.py --image path/to/image.jpg --conf-a 0.25 --conf-b 0.25 --tb 0.50 --out output.jpg
```
