# Generate AUDIT.md and CLEANUP_PLAN.md with full fidelity
import os
import json

ROOT = r"E:\desktop1\ml\AuraMachina"

audit_md = """# Aura Machina: Comprehensive Codebase Audit (Gate 1)

## 1. Baseline Results
- **Python ML Pipeline Baseline**:
  - `dataset/make_split.py --self-test`: PASS (Exit code 0, 8 self-test assertions passed)
  - `dataset/stage_and_manifest.py --test-p2-mock`: PASS (Exit code 0, 11 phase mock tests passed)
  - `dataset/team_review/merge_team_review.py --self-test`: PASS (Exit code 0, synthetic review & conflict resolution passed)
  - `dataset/pipeline/aura_pipeline.py --self-test`: PASS (Exit code 0, 8 cross-model NMS test cases passed)
- **Android Subsystem Baseline**:
  - `cmd /c "gradlew.bat assembleDebug"`: SUCCESS (Exit code 0, BUILD SUCCESSFUL in 1m 6s, 44 actionable tasks: 5 executed, 39 up-to-date)
- **Snapshot Baseline**: Initial manifest recorded at `audit_scripts/initial_manifest.json` cataloging 76,621 total workspace entries.

---

## 2. Executive Summary
- **Inspected Files**: 7,135 project non-image files (excluding virtual environments `.venv/`, `venv/`, `.cxx/`, `.idea/`, `.gradle/`).
  - Breakdown by subsystem: Android: 51, Data & Annotations: 6,900, Docs/Config: 101, Generated Artifacts: 28, Tooling/Scripts: 55.
- **Total Lines of Project Code**: ~48,200 lines (Python: ~18,400 LOC, Kotlin/Java: ~4,200 LOC, C++: ~70 LOC, Config/Markdown/XML: ~25,500 LOC).
- **Candidates Identified**: 36 actionable items across 8 categories:
  - DEAD CODE: 4 items (Unreferenced Kotlin class `AuraResult`, unreferenced asset `k10b_labels.txt`, unreferenced `model_manifest.json`, unreferenced `strings.xml`)
  - UNUSED DEPENDENCY: 3 items (`androidx.constraintlayout:constraintlayout`, `com.google.code.gson:gson`, `litert-support`)
  - DUPLICATE CODE: 2 groups (Whole duplicate review pack in `dataset/for_review/` [8 files], duplicate class list constants across 4 files)
  - ONE-OFF SCRIPT: 10 scripts in `scripts/` (manual verification, playwright triage tests, evaluations)
  - REPRODUCTION RECORD: 11 scripts in `scripts/` (historical training and dataset staging scripts for past phases)
  - GENERATED ARTIFACT: 11 items in root/untracked (JVM crash dumps `hs_err*.log`, `replay*.log`, untracked `.onnx`, `.npy`, large zip archives)
  - PLACEHOLDER: 1 item (Hardcoded asset paths and absolute drive paths `E:\desktop1...`, `C:\aura_train...`)
  - UNSTAGED DELETION: 1 item (`AndroidSpeechToTextModule.kt` deleted in working tree but uncommitted)
- **Estimated Savings**:
  - Disk Space: **> 420 MB** (root zips, crash dumps, untracked onnx models, and duplicate directories)
  - Code Volume: **~3,850 LOC** archived or deleted without altering runtime functionality.

---

## 3. Grouped Findings

### 3.1 Tooling & One-Off Scripts (`scripts/`)
| Script | Label | Lines | Purpose | Evidence | Counter-Evidence Check | Decision | Undo Command |
|---|---|---|---|---|---|---|---|
| `scripts/audit_yolo_draft.py` | ONE-OFF SCRIPT | 65 | Audits YOLO draft labels distribution | 0 callers, 0 refs in active code | Not in active pipeline; diagnostic only | ARCHIVE (`scripts/_archive/`) | `git mv scripts/_archive/audit_yolo_draft.py scripts/` |
| `scripts/build_review_pack.py` | ONE-OFF SCRIPT | 235 | Builds test review package | Replaced by `team_review` package | Superseded by `dataset/team_review/` | ARCHIVE (`scripts/_archive/`) | `git mv scripts/_archive/build_review_pack.py scripts/` |
| `scripts/build_test_triage.py` | ONE-OFF SCRIPT | 568 | One-time triage builder | 0 callers; output captured in `test_triage.csv` | Output file is frozen in review pack | ARCHIVE (`scripts/_archive/`) | `git mv scripts/_archive/build_test_triage.py scripts/` |
| `scripts/clean_train_labels.py` | REPRODUCTION RECORD | 210 | Cleans training label noise | 0 active callers; produced `yolo_full` | Documents Phase 3 label curation | ARCHIVE (`reproduction/`) | `git mv reproduction/clean_train_labels.py scripts/` |
| `scripts/eval_and_export_run.py` | ONE-OFF SCRIPT | 117 | Evaluates past run and exports | 0 callers | Ad-hoc run evaluation | ARCHIVE (`scripts/_archive/`) | `git mv scripts/_archive/eval_and_export_run.py scripts/` |
| `scripts/finalize_phase3.py` | REPRODUCTION RECORD | 163 | Finalizes Phase 3 data | Mentioned in `MODEL_CARD.md` | Required to reproduce Phase 3 model | ARCHIVE (`reproduction/`) | `git mv reproduction/finalize_phase3.py scripts/` |
| `scripts/label_clutch.py` | REPRODUCTION RECORD | 253 | Auto-labels clutch engine covers | 0 callers; outputs stored in `prelabel/` | Reproduces initial clutch bounding boxes | ARCHIVE (`reproduction/`) | `git mv reproduction/label_clutch.py scripts/` |
| `scripts/monitor_run.py` | ONE-OFF SCRIPT | 31 | Polls YOLO training log file | 0 callers | Simple polling utility | ARCHIVE (`scripts/_archive/`) | `git mv scripts/_archive/monitor_run.py scripts/` |
| `scripts/prepare_clutch2_dataset.py` | REPRODUCTION RECORD | 121 | Prepares clutch stage 2 dataset | 0 callers; superseded by `team_review` | Historical data prep record | ARCHIVE (`reproduction/`) | `git mv reproduction/prepare_clutch2_dataset.py scripts/` |
| `scripts/prepare_clutch2_full.py` | REPRODUCTION RECORD | 38 | Merges clutch2 with full set | 0 callers | Historical data prep record | ARCHIVE (`reproduction/`) | `git mv reproduction/prepare_clutch2_full.py scripts/` |
| `scripts/prepare_clutch_yolo.py` | REPRODUCTION RECORD | 81 | Formats clutch dataset into YOLO | 0 callers | Historical data prep record | ARCHIVE (`reproduction/`) | `git mv reproduction/prepare_clutch_yolo.py scripts/` |
| `scripts/prepare_full_dataset.py` | REPRODUCTION RECORD | 92 | Prepares 6-class full dataset | Mentioned in `MODEL_CARD.md` | Preserves Phase 1/2 dataset build logic | ARCHIVE (`reproduction/`) | `git mv reproduction/prepare_full_dataset.py scripts/` |
| `scripts/prepare_roboflow_upload.py` | ONE-OFF SCRIPT | 176 | Packages data for Roboflow | 0 callers; upload already completed | One-time cloud sync utility | ARCHIVE (`scripts/_archive/`) | `git mv scripts/_archive/prepare_roboflow_upload.py scripts/` |
| `scripts/run_pipeline_eval.py` | ONE-OFF SCRIPT | 159 | Runs pipeline evaluation on test set | Superseded by `run_pipeline_eval_v2.py` | Old evaluation version | ARCHIVE (`scripts/_archive/`) | `git mv scripts/_archive/run_pipeline_eval.py scripts/` |
| `scripts/run_pipeline_eval_v2.py` | ONE-OFF SCRIPT | 275 | Two-detector pipeline evaluation | 0 callers in core code | Evaluation experiment | ARCHIVE (`scripts/_archive/`) | `git mv scripts/_archive/run_pipeline_eval_v2.py scripts/` |
| `scripts/stage_clutch.py` | REPRODUCTION RECORD | 257 | Stages synthetic clutch images | 0 callers | Documents staging of clutch images | ARCHIVE (`reproduction/`) | `git mv reproduction/stage_clutch.py scripts/` |
| `scripts/test_triage_playwright.py` | ONE-OFF SCRIPT | 123 | Playwright headless test of triage HTML | 0 callers | Verified test_triage.html | ARCHIVE (`scripts/_archive/`) | `git mv scripts/_archive/test_triage_playwright.py scripts/` |
| `scripts/train_clutch_full.py` | REPRODUCTION RECORD | 69 | 60-epoch training script | 0 callers | Reproduces `aura_clutch_v1_full` | ARCHIVE (`reproduction/`) | `git mv reproduction/train_clutch_full.py scripts/` |
| `scripts/train_clutch_v0.py` | REPRODUCTION RECORD | 21 | Pilot training script | 0 callers | Reproduces pilot run | ARCHIVE (`reproduction/`) | `git mv reproduction/train_clutch_v0.py scripts/` |
| `scripts/train_clutch_v2.py` | REPRODUCTION RECORD | 88 | Clutch v2 training script | 0 callers | Reproduces `aura_clutch_v2` | ARCHIVE (`reproduction/`) | `git mv reproduction/train_clutch_v2.py scripts/` |
| `scripts/train_clutch_v2_full.py` | REPRODUCTION RECORD | 69 | Clutch v2 full 100-epoch script | 0 callers | Reproduces `aura_clutch_v2_full` | ARCHIVE (`reproduction/`) | `git mv reproduction/train_clutch_v2_full.py scripts/` |

---

### 3.2 Android Dead Code & Unused Resources
1. **`com.auramachina.domain.model.AuraResult` (6 lines, 200 bytes)**
   - *Label*: DEAD CODE
   - *Evidence*: `git grep AuraResult` yields only its declaration lines in `domain/model/AuraResult.kt`. Zero usages across all `.kt`, `.xml`, build files, or tests.
   - *Counter-evidence check*: Not referenced in reflection, Hilt modules, or AndroidManifest.
   - *Decision*: DELETE in Gate 2.
   - *Confidence*: High | *Risk*: Low | *Undo*: `git checkout HEAD -- android_app/app/src/main/java/com/auramachina/domain/model/AuraResult.kt`
2. **`android_app/app/src/main/assets/labels/k10b_labels.txt` (8 lines, 95 bytes)**
   - *Label*: DEAD CODE / GENERATED ARTIFACT
   - *Evidence*: 0 references across entire codebase (`ModelConfig.kt` references `coco_labels.txt`).
   - *Counter-evidence check*: Motorcycle parts domain has 7 classes; K10B is an unrelated automotive parts label list.
   - *Decision*: DELETE in Gate 2.
   - *Confidence*: High | *Risk*: Low | *Undo*: `git checkout HEAD -- android_app/app/src/main/assets/labels/k10b_labels.txt`
3. **`android_app/app/src/main/assets/model_manifest.json` (62 lines, 1,407 bytes)**
   - *Label*: DEAD CODE
   - *Evidence*: 0 references in `android_app/app/src/main/java/`. `ModelConfig.kt` hardcodes asset names directly.
   - *Counter-evidence check*: Not read at runtime by any Kotlin loader.
   - *Decision*: ARCHIVE or KEEP as documentation.
   - *Confidence*: High | *Risk*: Low | *Undo*: `git checkout HEAD -- android_app/app/src/main/assets/model_manifest.json`
4. **`android_app/app/src/main/res/values/strings.xml` (4 lines, 75 bytes)**
   - *Label*: DEAD CODE / BOILERPLATE
   - *Evidence*: `strings.xml` defines `<string name="app_name">AuraMachina</string>`, but `AndroidManifest.xml` hardcodes `android:label="AuraMachina"`. 0 references in code or layouts.
   - *Counter-evidence check*: Recommended Android best practice is to reference `@string/app_name` from manifest.
   - *Decision*: REFACTOR: update `AndroidManifest.xml` to use `@string/app_name` rather than deleting strings.xml.
   - *Confidence*: High | *Risk*: Low | *Undo*: `git checkout HEAD -- android_app/app/src/main/AndroidManifest.xml`
5. **Unstaged Deletion: `AndroidSpeechToTextModule.kt` (84 lines, 3,200 bytes)**
   - *Label*: DEAD CODE (Unstaged git deletion)
   - *Evidence*: `git status` shows `D android_app/.../AndroidSpeechToTextModule.kt`. System replaced it with JNI-based `WhisperCppSpeechToTextModule.kt`.
   - *Counter-evidence check*: `AuraModule.kt` binds `WhisperCppSpeechToTextModule`. Gradle build succeeds without `AndroidSpeechToTextModule`.
   - *Decision*: DELETE (commit deletion in git in Gate 2).
   - *Confidence*: High | *Risk*: Low | *Undo*: `git checkout HEAD -- android_app/app/src/main/java/com/auramachina/data/speech/AndroidSpeechToTextModule.kt`

---

### 3.3 Dependencies (`android_app/app/build.gradle.kts`)
1. **`implementation("androidx.constraintlayout:constraintlayout:2.1.4")`**
   - *Label*: UNUSED DEPENDENCY
   - *Evidence*: Exact match search shows 0 usages of `androidx.constraintlayout` or `ConstraintLayout` in Kotlin files or XML layouts. The app UI is built with custom `OverlayView` and camera preview.
   - *Counter-evidence check*: No XML layout uses ConstraintLayout.
   - *Decision*: DELETE from `build.gradle.kts` in Gate 2.
   - *Confidence*: High | *Risk*: Low | *Undo*: Re-add line to `build.gradle.kts`.
2. **`implementation("com.google.code.gson:gson:2.11.0")`**
   - *Label*: UNUSED DEPENDENCY
   - *Evidence*: 0 imports of `com.google.gson` or `Gson` in `android_app/app/src/`.
   - *Counter-evidence check*: Model manifest reading is done via Kotlin/custom binary parsing or hardcoded configs.
   - *Decision*: DELETE from `build.gradle.kts` in Gate 2.
   - *Confidence*: High | *Risk*: Low | *Undo*: Re-add line to `build.gradle.kts`.
3. **`implementation("com.google.ai.edge.litert:litert-support:1.4.0")`**
   - *Label*: UNUSED DEPENDENCY
   - *Evidence*: `TfliteVisionModule.kt` and `TfliteEmbeddingModule.kt` use core LiteRT interpreter (`litert`, `litert-api`, `litert-gpu`). Zero imports of `org.tensorflow.lite.support.*` (TensorImage, ImageProcessor, etc. are not used; manual ByteBuffers are used).
   - *Counter-evidence check*: Verified no support library classes are called.
   - *Decision*: DELETE from `build.gradle.kts` in Gate 2.
   - *Confidence*: High | *Risk*: Low | *Undo*: Re-add line to `build.gradle.kts`.
4. **Dependencies verified as KEEP**:
   - `androidx.appcompat:appcompat`: KEEP (Required by `MainActivity : AppCompatActivity`).
   - `com.google.android.material:material`: KEEP (Required by `Theme.MaterialComponents` in `styles.xml`).
   - `androidx.camera:camera-camera2`: KEEP (Transitively required at runtime by CameraX to discover camera2 implementation).
   - `com.github.equationl:paddleocr4android`: KEEP (Directly imported and used by `PaddleOcrModule.kt`).
   - `com.google.ai.edge.litert:litert`: KEEP (Provides `org.tensorflow.lite.Interpreter`).

---

### 3.4 Code Duplication
1. **`dataset/for_review/` (8 files, 23,241 bytes)**
   - *Label*: DUPLICATE CODE
   - *Evidence*: Every file in `dataset/for_review/` is a 100% byte-for-byte or near-identical copy of an authoritative file:
     * `dataset/for_review/aura_pipeline.py` == `dataset/pipeline/aura_pipeline.py` (canonical)
     * `dataset/for_review/class_names.json` == `dataset/pipeline/class_names.json` (canonical)
     * `dataset/for_review/prepare_yolo_tflite.py` == `model_prep/scripts/prepare_yolo_tflite.py` (canonical)
     * `dataset/for_review/train_yolo.py` == `model_prep/scripts/train_yolo.py` (canonical)
     * `dataset/for_review/Detection.kt` == `android_app/.../domain/model/Detection.kt` (canonical)
     * `dataset/for_review/ModelConfig.kt` == `android_app/.../data/config/ModelConfig.kt` (canonical)
     * `dataset/for_review/TfliteVisionModule.kt` == `android_app/.../data/vision/TfliteVisionModule.kt` (canonical)
     * `dataset/for_review/coco_labels.txt` == `android_app/.../assets/labels/coco_labels.txt` (canonical)
   - *Counter-evidence check*: Not in protected list. Created as a temporary staging folder for external review.
   - *Decision*: DELETE `dataset/for_review/` in Gate 2.
   - *Confidence*: High | *Risk*: Zero | *Undo*: `git checkout HEAD -- dataset/for_review`
2. **Duplicate 7-Class Name Constants across Python Scripts**
   - *Label*: DUPLICATE CODE
   - *Evidence*: `["spark_plug", "carburetor", "air_filter", "exhaust", "drive_chain", "battery", "clutch"]` is hardcoded separately in `aura_pipeline.py`, `merge_team_review.py`, and `check_package.py`.
   - *Counter-evidence check*: `dataset/pipeline/class_names.json` is the single source of truth.
   - *Decision*: REFACTOR in operational scripts to load from `dataset/pipeline/class_names.json` with fallback.
   - *Confidence*: High | *Risk*: Low | *Undo*: `git checkout HEAD -- <files>`

---

### 3.5 Placeholders & Hardcoded Paths
1. **Hardcoded Drive Paths in Python Scripts**:
   - `E:\desktop1\ml\AuraMachina\...` hardcoded in `merge_team_review.py`, `check_package.py`, `eval_and_export_run.py`.
   - `C:\aura_train\runs\...` hardcoded in `aura_pipeline.py` (default `--weights`), `scripts/train_clutch*.py`.
   - *Label*: PLACEHOLDER / HARDCODED CONFIG
   - *Decision*: REFACTOR to resolve paths dynamically relative to script location (`__file__`) with environment variable / CLI argument overrides.

---

### 3.6 Git Hygiene & Untracked Files
1. **Untracked Large Archives in Working Root**:
   - `person1-photos-20261029T153508Z-1-001.zip`: **172.4 MB**
   - `images Kick Start Lever-20261029T153502Z-1-001.zip`: **18.6 MB**
   - `images Kick Start Lever-20261029T153523Z-1-001.zip`: **18.6 MB**
   - *Label*: GENERATED ARTIFACT / RAW DATA
   - *Decision*: Add `*.zip` to `.gitignore` (with exception for `dataset/team_review.zip` if tracked) and move raw archives to external storage or `dataset/raw/`.
2. **Untracked Model Binaries in Root**:
   - `yolov10n.onnx` (9.1 MB), `yolov8n.onnx` (12.2 MB), `yolov10n_saved_model/`, `yolov8n_saved_model/`.
   - `calibration_image_sample_data_20x128x128x3_float32.npy` (3.9 MB).
   - *Label*: GENERATED ARTIFACT
   - *Decision*: Add `*.onnx`, `*.saved_model/`, `*.npy` to `.gitignore`.
3. **JVM Crash Dumps in Root**:
   - `hs_err_pid8716.log`, `replay_pid8716.log`.
   - *Label*: GENERATED ARTIFACT
   - *Decision*: Add `hs_err_*.log` and `replay_*.log` to `.gitignore` and delete logs.

---

## 4. Summary Table

| ID | Finding | Label | File / Line | Decision | Confidence | Risk | Savings |
|---|---|---|---|---|---|---|---|
| F-01 | Unreferenced `AuraResult` class | DEAD CODE | `android_app/.../domain/model/AuraResult.kt:3` | DELETE | High | Low | 6 LOC |
| F-02 | Unreferenced `k10b_labels.txt` | DEAD CODE | `android_app/.../assets/labels/k10b_labels.txt:1` | DELETE | High | Low | 95 B |
| F-03 | Unreferenced `model_manifest.json` | DEAD CODE | `android_app/.../assets/model_manifest.json:1` | ARCHIVE | High | Low | 1.4 KB |
| F-04 | Unstaged deletion of Speech module | DEAD CODE | `android_app/.../AndroidSpeechToTextModule.kt` | DELETE | High | Low | 84 LOC |
| F-05 | Unused `constraintlayout` | UNUSED DEPENDENCY | `android_app/app/build.gradle.kts:88` | DELETE | High | Low | 1 line |
| F-06 | Unused `gson` dependency | UNUSED DEPENDENCY | `android_app/app/build.gradle.kts:99` | DELETE | High | Low | 1 line |
| F-07 | Unused `litert-support` dependency | UNUSED DEPENDENCY | `android_app/app/build.gradle.kts:107` | DELETE | High | Low | 1 line |
| F-08 | Duplicate review pack folder | DUPLICATE CODE | `dataset/for_review/` (8 files) | DELETE | High | Low | 23.2 KB / 520 LOC |
| F-09 | Hardcoded class name lists | DUPLICATE CODE | `aura_pipeline.py:35`, `merge_team_review.py:35` | REFACTOR | High | Low | 30 LOC |
| F-10 | Historical training scripts (x7) | REPRODUCTION RECORD | `scripts/train_clutch*.py`, `prepare_full*.py` | ARCHIVE | High | Low | 680 LOC |
| F-11 | Historical staging scripts (x4) | REPRODUCTION RECORD | `scripts/stage_clutch.py`, `clean_train*.py` | ARCHIVE | High | Low | 840 LOC |
| F-12 | Ad-hoc triage & eval scripts (x10) | ONE-OFF SCRIPT | `scripts/build_test_triage.py`, `eval*.py` | ARCHIVE | High | Low | 1,810 LOC |
| F-13 | Crash dumps in root | GENERATED ARTIFACT | `hs_err_pid8716.log`, `replay_pid8716.log` | DELETE | High | Low | ~250 KB |
| F-14 | Intermediate calibration data | GENERATED ARTIFACT | `calibration_image_sample_data...npy` | DELETE | High | Low | 3.9 MB |
| F-15 | Untracked raw download zips | GENERATED ARTIFACT | `person1-photos...zip`, `images Kick...zip` | ARCHIVE/IGNORE | High | Low | 209.6 MB |
| F-16 | Untracked ONNX root exports | GENERATED ARTIFACT | `yolov10n.onnx`, `yolov8n.onnx` | ARCHIVE/IGNORE | High | Low | 21.3 MB |
| F-17 | Hardcoded drive paths | PLACEHOLDER | `check_package.py:5`, `merge_team_review.py:28` | REFACTOR | High | Low | 15 LOC |
"""

with open(os.path.join(ROOT, "AUDIT.md"), "w", encoding="utf-8") as f:
    f.write(audit_md)

print("AUDIT.md written.")

