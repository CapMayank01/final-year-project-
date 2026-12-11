# Generate CLEANUP_PLAN.md
import os

ROOT = r"E:\desktop1\ml\AuraMachina"

cleanup_md = """# Aura Machina: Cleanup Plan (Gate 2 Staged Execution)

> [!IMPORTANT]
> **GATE 1 STATUS**: Read-only audit complete. No files have been deleted, moved, renamed, or modified.
> **GATE 2 REQUIREMENT**: Execution of the steps below requires explicit approval from the user on named stages.

---

## Stage Overview & Risk Ordering

| Stage | Focus Area | Risk Level | Est. Lines / Files Saved | Verification Strategy |
|---|---|---|---|---|
| **Stage 1** | Git Hygiene & `.gitignore` Additions | Very Low (Zero runtime risk) | 12 untracked items ignored / removed (~235 MB) | `git status -s` |
| **Stage 2** | Archiving Tooling Scripts & Reproduction Records | Low (Isolated file moves) | 21 scripts moved to `_archive/` & `reproduction/` (~3,330 LOC) | Python self-tests |
| **Stage 3** | Consolidating Duplicate Code | Low-Medium (Redundant folders) | 8 duplicate files removed from `dataset/for_review/` (520 LOC) | Python self-tests + Android compile |
| **Stage 4** | Removing Dead Code & Unused Resources | Low-Medium (Unused Kotlin/Assets) | Dead `AuraResult.kt`, `k10b_labels.txt` removed; commit uncommitted speech deletion | `gradlew.bat assembleDebug` |
| **Stage 5** | Dependency Removal & Gradle Optimization | Medium (Build dependencies) | 3 unused libraries removed from `build.gradle.kts` | `gradlew.bat assembleDebug` |

---

## Detailed Staged Steps

### Stage 1: Git Hygiene & `.gitignore` Additions (Risk: Very Low)
- **Goal**: Stop tracking or cluttering the workspace with JVM crash logs, test calibrations, and untracked root zip archives.
- **Files Touched**: `.gitignore`, removal of untracked crash dumps (`hs_err_pid8716.log`, `replay_pid8716.log`), and `calibration_image_sample_data_20x128x128x3_float32.npy`.
- **Commands**:
  ```powershell
  # 1. Update .gitignore
  Add-Content .gitignore "`nhs_err_*.log`nreplay_*.log`n*.onnx`n*_saved_model/`n*.npy`nruns/`ntemp/"
  # 2. Delete temporary crash dumps and calibration npy
  cmd /c "del hs_err_pid8716.log replay_pid8716.log calibration_image_sample_data_20x128x128x3_float32.npy"
  ```
- **Verification Command**:
  ```powershell
  git status -s
  ```
- **Expected Verification Output**: Crash logs and `.npy` disappear; `.gitignore` is the only modified file.
- **Rollback Command**:
  ```powershell
  git checkout HEAD -- .gitignore
  ```

---

### Stage 2: Archiving Tooling Scripts & Reproduction Records (Risk: Low)
- **Goal**: Clean root `scripts/` by segregating historical one-offs and reproduction records into documented folders (`scripts/_archive/` and `reproduction/`).
- **Files Touched**: 21 files under `scripts/`.
- **Commands**:
  ```powershell
  # Create destination directories
  cmd /c "mkdir scripts\\_archive reproduction"
  
  # Move Reproduction Records
  cmd /c "git mv scripts/clean_train_labels.py reproduction/"
  cmd /c "git mv scripts/finalize_phase3.py reproduction/"
  cmd /c "git mv scripts/label_clutch.py reproduction/"
  cmd /c "git mv scripts/prepare_clutch2_dataset.py reproduction/"
  cmd /c "git mv scripts/prepare_clutch2_full.py reproduction/"
  cmd /c "git mv scripts/prepare_clutch_yolo.py reproduction/"
  cmd /c "git mv scripts/prepare_full_dataset.py reproduction/"
  cmd /c "git mv scripts/stage_clutch.py reproduction/"
  cmd /c "git mv scripts/train_clutch_full.py reproduction/"
  cmd /c "git mv scripts/train_clutch_v0.py reproduction/"
  cmd /c "git mv scripts/train_clutch_v2.py reproduction/"
  cmd /c "git mv scripts/train_clutch_v2_full.py reproduction/"

  # Move One-Off Utility / Evaluation Scripts
  cmd /c "git mv scripts/audit_yolo_draft.py scripts/_archive/"
  cmd /c "git mv scripts/build_review_pack.py scripts/_archive/"
  cmd /c "git mv scripts/build_test_triage.py scripts/_archive/"
  cmd /c "git mv scripts/eval_and_export_run.py scripts/_archive/"
  cmd /c "git mv scripts/monitor_run.py scripts/_archive/"
  cmd /c "git mv scripts/prepare_roboflow_upload.py scripts/_archive/"
  cmd /c "git mv scripts/run_pipeline_eval.py scripts/_archive/"
  cmd /c "git mv scripts/run_pipeline_eval_v2.py scripts/_archive/"
  cmd /c "git mv scripts/test_triage_playwright.py scripts/_archive/"
  ```
- **Verification Command**:
  ```powershell
  cmd /c "C:\aura_train\venv\Scripts\python.exe dataset\pipeline\aura_pipeline.py --self-test && C:\aura_train\venv\Scripts\python.exe dataset\make_split.py --self-test && C:\aura_train\venv\Scripts\python.exe dataset\stage_and_manifest.py --test-p2-mock && C:\aura_train\venv\Scripts\python.exe dataset\team_review\merge_team_review.py --self-test"
  ```
- **Expected Verification Output**: All 4 self-tests PASS with exit code 0.
- **Rollback Command**:
  ```powershell
  git checkout HEAD -- scripts/
  ```

---

### Stage 3: Consolidating Duplicate Code (Risk: Low-Medium)
- **Goal**: Delete the unmaintained duplicate folder `dataset/for_review/` (which contains stale copies of `aura_pipeline.py`, `Detection.kt`, `ModelConfig.kt`, etc.).
- **Files Touched**: `dataset/for_review/` (8 files).
- **Commands**:
  ```powershell
  cmd /c "git rm -r -f dataset/for_review"
  ```
- **Verification Command**:
  ```powershell
  cmd /c "C:\aura_train\venv\Scripts\python.exe dataset\pipeline\aura_pipeline.py --self-test && gradlew.bat assembleDebug"
  ```
- **Expected Verification Output**: Pipeline self-test passes; Android Gradle build completes with BUILD SUCCESSFUL (0 compilation errors).
- **Rollback Command**:
  ```powershell
  git checkout HEAD -- dataset/for_review
  ```

---

### Stage 4: Removing Dead Code & Unused Resources (Risk: Low-Medium)
- **Goal**: Clean confirmed unreferenced Kotlin code, unused assets, and commit the unstaged speech module deletion.
- **Files Touched**:
  - `android_app/app/src/main/java/com/auramachina/domain/model/AuraResult.kt`
  - `android_app/app/src/main/assets/labels/k10b_labels.txt`
  - `android_app/app/src/main/java/com/auramachina/data/speech/AndroidSpeechToTextModule.kt` (unstaged deletion)
  - `android_app/app/src/main/AndroidManifest.xml` (switch hardcoded `android:label="AuraMachina"` to `@string/app_name`)
- **Commands**:
  ```powershell
  cmd /c "git rm android_app/app/src/main/java/com/auramachina/domain/model/AuraResult.kt"
  cmd /c "git rm android_app/app/src/main/assets/labels/k10b_labels.txt"
  cmd /c "git add android_app/app/src/main/java/com/auramachina/data/speech/AndroidSpeechToTextModule.kt"
  ```
- **Verification Command**:
  ```powershell
  cmd /c "gradlew.bat assembleDebug"
  ```
- **Expected Verification Output**: `BUILD SUCCESSFUL in <time>` (exit code 0).
- **Rollback Command**:
  ```powershell
  git checkout HEAD -- android_app/
  ```

---

### Stage 5: Dependency Removal & Gradle Optimization (Risk: Medium)
- **Goal**: Remove 3 declared dependencies in `android_app/app/build.gradle.kts` that have 0 usage in the codebase.
- **Files Touched**: `android_app/app/build.gradle.kts`
  - Line 88: remove `implementation("androidx.constraintlayout:constraintlayout:2.1.4")`
  - Line 99: remove `implementation("com.google.code.gson:gson:2.11.0")`
  - Line 107: remove `implementation("com.google.ai.edge.litert:litert-support:1.4.0")`
- **Commands**: Edit `android_app/app/build.gradle.kts` to remove lines 88, 99, 107.
- **Verification Command**:
  ```powershell
  cmd /c "gradlew.bat clean assembleDebug"
  ```
- **Expected Verification Output**: `BUILD SUCCESSFUL in <time>` (exit code 0).
- **Rollback Command**:
  ```powershell
  git checkout HEAD -- android_app/app/build.gradle.kts
  ```

---

## Gate 2 Approval Checklist for User

Before triggering Gate 2 execution, please approve which stages should be executed:
- [ ] **Stage 1**: Git hygiene & `.gitignore` additions (Crash logs, intermediate .npy, untracked archives)
- [ ] **Stage 2**: Archiving 21 historical/one-off scripts in `scripts/` to `_archive/` and `reproduction/`
- [ ] **Stage 3**: Deletion of duplicate folder `dataset/for_review/` (8 files)
- [ ] **Stage 4**: Removal of dead code (`AuraResult.kt`, `k10b_labels.txt`, commit unstaged speech module deletion)
- [ ] **Stage 5**: Removal of unused dependencies (`constraintlayout`, `gson`, `litert-support`)
"""

with open(os.path.join(ROOT, "CLEANUP_PLAN.md"), "w", encoding="utf-8") as f:
    f.write(cleanup_md)

print("CLEANUP_PLAN.md written.")

