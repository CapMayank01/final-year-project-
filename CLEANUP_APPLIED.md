# Gate 2 Cleanup Applied Actions

This document tracks all operations performed during Gate 2 and records the exact rollback/reverse command for each file.

Date of Archive: 2026-11-17
Archive Directory: `_archive/2026-11-17/`

## Baseline Verification
- `verify_all.py` result: `ALL_PASS` (7/7 checks passed: 4 Python self-tests, Gradle assembleDebug, compileDebugUnitTestKotlin, compileDebugAndroidTestKotlin).

---

## Applied Steps and Reverse Commands

### S1. .gitignore and Root Artifacts Archive
- **Files Archived**:
  - `calibration_image_sample_data_20x128x128x3_float32.npy` -> `_archive/2026-11-17/calibration_image_sample_data_20x128x128x3_float32.npy`
  - `hs_err_pid8716.log` -> `_archive/2026-11-17/hs_err_pid8716.log`
  - `replay_pid8716.log` -> `_archive/2026-11-17/replay_pid8716.log`
- **.gitignore updated**: Added `/hs_err_*.log`, `/replay_*.log`, `/*.npy`, `/*.onnx`, `/*_saved_model/`, `/*.zip`, `runs/`, `temp/`.
- **Status Line Count**: 51 before -> 40 after.
- **Reverse Commands**:
  ```powershell
  Copy-Item -Path "audit_scripts/gitignore.bak" -Destination ".gitignore"
  Move-Item -Path "_archive/2026-11-17/calibration_image_sample_data_20x128x128x3_float32.npy" -Destination "calibration_image_sample_data_20x128x128x3_float32.npy"
  Move-Item -Path "_archive/2026-11-17/hs_err_pid8716.log" -Destination "hs_err_pid8716.log"
  Move-Item -Path "_archive/2026-11-17/replay_pid8716.log" -Destination "replay_pid8716.log"
  ```

### S2. Relocated Scripts (21 files)
- **Moved to reproduction/** (14 files):
  - `scripts/clean_train_labels.py` -> `reproduction/clean_train_labels.py`
  - `scripts/finalize_phase3.py` -> `reproduction/finalize_phase3.py`
  - `scripts/label_clutch.py` -> `reproduction/label_clutch.py`
  - `scripts/prepare_clutch2_dataset.py` -> `reproduction/prepare_clutch2_dataset.py`
  - `scripts/prepare_clutch2_full.py` -> `reproduction/prepare_clutch2_full.py`
  - `scripts/prepare_clutch_yolo.py` -> `reproduction/prepare_clutch_yolo.py`
  - `scripts/prepare_full_dataset.py` -> `reproduction/prepare_full_dataset.py`
  - `scripts/prepare_roboflow_upload.py` -> `reproduction/prepare_roboflow_upload.py`
  - `scripts/run_pipeline_eval_v2.py` -> `reproduction/run_pipeline_eval_v2.py`
  - `scripts/stage_clutch.py` -> `reproduction/stage_clutch.py`
  - `scripts/train_clutch_full.py` -> `reproduction/train_clutch_full.py`
  - `scripts/train_clutch_v0.py` -> `reproduction/train_clutch_v0.py`
  - `scripts/train_clutch_v2.py` -> `reproduction/train_clutch_v2.py`
  - `scripts/train_clutch_v2_full.py` -> `reproduction/train_clutch_v2_full.py`
- **Moved to _archive/2026-11-17/scripts/** (7 files):
  - `scripts/audit_yolo_draft.py` -> `_archive/2026-11-17/scripts/audit_yolo_draft.py`
  - `scripts/build_review_pack.py` -> `_archive/2026-11-17/scripts/build_review_pack.py`
  - `scripts/build_test_triage.py` -> `_archive/2026-11-17/scripts/build_test_triage.py`
  - `scripts/eval_and_export_run.py` -> `_archive/2026-11-17/scripts/eval_and_export_run.py`
  - `scripts/monitor_run.py` -> `_archive/2026-11-17/scripts/monitor_run.py`
  - `scripts/run_pipeline_eval.py` -> `_archive/2026-11-17/scripts/run_pipeline_eval.py`
  - `scripts/test_triage_playwright.py` -> `_archive/2026-11-17/scripts/test_triage_playwright.py`

- **Reverse Commands**:
```powershell
Move-Item -Path "_archive/2026-11-17/scripts/audit_yolo_draft.py" -Destination "scripts/audit_yolo_draft.py"
Move-Item -Path "_archive/2026-11-17/scripts/build_review_pack.py" -Destination "scripts/build_review_pack.py"
Move-Item -Path "_archive/2026-11-17/scripts/build_test_triage.py" -Destination "scripts/build_test_triage.py"
Move-Item -Path "reproduction/clean_train_labels.py" -Destination "scripts/clean_train_labels.py"
Move-Item -Path "_archive/2026-11-17/scripts/eval_and_export_run.py" -Destination "scripts/eval_and_export_run.py"
Move-Item -Path "reproduction/finalize_phase3.py" -Destination "scripts/finalize_phase3.py"
Move-Item -Path "reproduction/label_clutch.py" -Destination "scripts/label_clutch.py"
Move-Item -Path "_archive/2026-11-17/scripts/monitor_run.py" -Destination "scripts/monitor_run.py"
Move-Item -Path "reproduction/prepare_clutch2_dataset.py" -Destination "scripts/prepare_clutch2_dataset.py"
Move-Item -Path "reproduction/prepare_clutch2_full.py" -Destination "scripts/prepare_clutch2_full.py"
Move-Item -Path "reproduction/prepare_clutch_yolo.py" -Destination "scripts/prepare_clutch_yolo.py"
Move-Item -Path "reproduction/prepare_full_dataset.py" -Destination "scripts/prepare_full_dataset.py"
Move-Item -Path "reproduction/prepare_roboflow_upload.py" -Destination "scripts/prepare_roboflow_upload.py"
Move-Item -Path "_archive/2026-11-17/scripts/run_pipeline_eval.py" -Destination "scripts/run_pipeline_eval.py"
Move-Item -Path "reproduction/run_pipeline_eval_v2.py" -Destination "scripts/run_pipeline_eval_v2.py"
Move-Item -Path "reproduction/stage_clutch.py" -Destination "scripts/stage_clutch.py"
Move-Item -Path "_archive/2026-11-17/scripts/test_triage_playwright.py" -Destination "scripts/test_triage_playwright.py"
Move-Item -Path "reproduction/train_clutch_full.py" -Destination "scripts/train_clutch_full.py"
Move-Item -Path "reproduction/train_clutch_v0.py" -Destination "scripts/train_clutch_v0.py"
Move-Item -Path "reproduction/train_clutch_v2.py" -Destination "scripts/train_clutch_v2.py"
Move-Item -Path "reproduction/train_clutch_v2_full.py" -Destination "scripts/train_clutch_v2_full.py"
```

### S3. dataset/for_review/ Consolidation
| Review File | Canonical File | Match | MD5 Review | MD5 Canon | Action |
|---|---|---|---|---|---|
| `dataset/for_review/aura_pipeline.py` | `dataset/pipeline/aura_pipeline.py` | True | `49a58678a112d41773851f483119c354` | `49a58678a112d41773851f483119c354` | ARCHIVED (Identical MD5) |
| `dataset/for_review/class_names.json` | `dataset/pipeline/class_names.json` | True | `7f2fdf05def27c6e2a255bc9b77dc611` | `7f2fdf05def27c6e2a255bc9b77dc611` | ARCHIVED (Identical MD5) |
| `dataset/for_review/prepare_yolo_tflite.py` | `model_prep/scripts/prepare_yolo_tflite.py` | True | `068d71764c8d324c45191f14ddfeccc7` | `068d71764c8d324c45191f14ddfeccc7` | ARCHIVED (Identical MD5) |
| `dataset/for_review/train_yolo.py` | `model_prep/scripts/train_yolo.py` | True | `0df33c483778e484f6832baa18ba8b60` | `0df33c483778e484f6832baa18ba8b60` | ARCHIVED (Identical MD5) |
| `dataset/for_review/Detection.kt` | `android_app/app/src/main/java/com/auramachina/domain/model/Detection.kt` | True | `4125a155ba9d527c65cd93451e9c9cb5` | `4125a155ba9d527c65cd93451e9c9cb5` | ARCHIVED (Identical MD5) |
| `dataset/for_review/ModelConfig.kt` | `android_app/app/src/main/java/com/auramachina/data/config/ModelConfig.kt` | True | `8f3537e37182649458b30b29db8165e7` | `8f3537e37182649458b30b29db8165e7` | ARCHIVED (Identical MD5) |
| `dataset/for_review/TfliteVisionModule.kt` | `android_app/app/src/main/java/com/auramachina/data/vision/TfliteVisionModule.kt` | True | `039a76bf78ec069a86874bca83704d69` | `039a76bf78ec069a86874bca83704d69` | ARCHIVED (Identical MD5) |
| `dataset/for_review/coco_labels.txt` | `android_app/app/src/main/assets/labels/coco_labels.txt` | True | `0c544af3ab6618ea53c15e72fa43c3dd` | `0c544af3ab6618ea53c15e72fa43c3dd` | ARCHIVED (Identical MD5) |

- **Reverse Commands**:
```powershell
Move-Item -Path "_archive/2026-11-17/dataset/for_review/aura_pipeline.py" -Destination "dataset/for_review/aura_pipeline.py"
Move-Item -Path "_archive/2026-11-17/dataset/for_review/class_names.json" -Destination "dataset/for_review/class_names.json"
Move-Item -Path "_archive/2026-11-17/dataset/for_review/prepare_yolo_tflite.py" -Destination "dataset/for_review/prepare_yolo_tflite.py"
Move-Item -Path "_archive/2026-11-17/dataset/for_review/train_yolo.py" -Destination "dataset/for_review/train_yolo.py"
Move-Item -Path "_archive/2026-11-17/dataset/for_review/Detection.kt" -Destination "dataset/for_review/Detection.kt"
Move-Item -Path "_archive/2026-11-17/dataset/for_review/ModelConfig.kt" -Destination "dataset/for_review/ModelConfig.kt"
Move-Item -Path "_archive/2026-11-17/dataset/for_review/TfliteVisionModule.kt" -Destination "dataset/for_review/TfliteVisionModule.kt"
Move-Item -Path "_archive/2026-11-17/dataset/for_review/coco_labels.txt" -Destination "dataset/for_review/coco_labels.txt"
```

### S4. Dead Code Removal
- `android_app/app/src/main/java/com/auramachina/domain/model/AuraResult.kt` -> `_archive/2026-11-17/android_app/app/src/main/java/com/auramachina/domain/model/AuraResult.kt` (via git mv)
- `android_app/app/src/main/assets/labels/k10b_labels.txt` -> `_archive/2026-11-17/android_app/app/src/main/assets/labels/k10b_labels.txt` (via Move-Item)
- `AndroidSpeechToTextModule.kt`: confirmed 0 references, git status left intact.
- `AndroidManifest.xml` / `strings.xml`: change skipped as requested.

- **Reverse Commands**:
```powershell
git mv "_archive/2026-11-17/android_app/app/src/main/java/com/auramachina/domain/model/AuraResult.kt" "android_app/app/src/main/java/com/auramachina/domain/model/AuraResult.kt"
Move-Item -Path "_archive/2026-11-17/android_app/app/src/main/assets/labels/k10b_labels.txt" -Destination "android_app/app/src/main/assets/labels/k10b_labels.txt"
```

### Relocation of run_pipeline_eval.py to reproduction/
- `run_pipeline_eval.py` cited in RUNLOG.md (2026-11-09T10:25:35 Phase 4 smoke test & cross-checks).
- Moved from `_archive/2026-11-17/scripts/run_pipeline_eval.py` to `reproduction/run_pipeline_eval.py`.
- **Reverse Command**:
```powershell
Move-Item -Path "reproduction/run_pipeline_eval.py" -Destination "scripts/run_pipeline_eval.py"
```

### Relocation of dataset/organized/
- SHA-256 manifest of all 711 files written to `dataset/organized_manifest.csv`.
- Folder moved to `C:\aura_backup\organized_2026-11-17`.
- **Reverse Command**:
```powershell
Move-Item -Path "C:\aura_backup\organized_2026-11-17" -Destination "dataset/organized"
```
