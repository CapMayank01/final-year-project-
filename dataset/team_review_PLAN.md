# Team Review Package & Merge Pipeline - Execution Plan

## 1. Objectives & Scope
Build a complete team review package for annotating / verifying all 958 training images across the project:
- 775 6-class images (spark_plug, carburetor, air_filter, exhaust, drive_chain, battery)
- 183 synthetic engine cover images (clutch)
The output package contains data, instructions, a zero-dependency standalone HTML review & edit tool (`review_tool.html`), and a merge script (`merge_team_review.py`) to reconcile multi-reviewer feedback into a verified YOLO dataset (`dataset/yolo_reviewed/`).

---

## 2. Numbered Implementation Steps

### Step 1: Package Assembly (`dataset/team_review/` and `dataset/team_review.zip`)
- **Action**: Create standalone review directory `dataset/team_review/` with:
  - `images/`: 958 unique image files (775 from `yolo_full/images/train` + 183 from `staging_synth/clutch`).
  - `labels/`: 958 YOLO format `.txt` label files (IDs 0..6):
    - 775 6-class files copied from `yolo_full/labels/train` (IDs 0..5).
    - 183 clutch files from `prelabel/v4_clutch_labels/labels`, remapping ID 0 to ID 6 (`clutch`). Images without detected boxes get an empty `.txt` file.
  - `classes.txt`: Exactly 7 lines (0: spark_plug, 1: carburetor, 2: air_filter, 3: exhaust, 4: drive_chain, 5: battery, 6: clutch).
  - `index.csv`: Columns: `name`, `split` (train/val/test from `yolo_draft`, or `clutch_set`), `class_folder`, `source_type` (A/B/U from `manifest.csv`), `tier` (manual_check/manual_review/auto_cleaned from `review_priority.csv` or `review_flags.csv`), `low_res` (boolean), `synthetic_suspected` (boolean), `prefill_verdict` (OK or FIX for the 78 test images from `test_triage.csv`; blank for others).
  - `rules.txt`: Exact labeling specification guidelines.
  - `README_TEAM.txt`: Clear 6-step instruction guide for teammates.
  - Create archive `dataset/team_review.zip`.
- **Files Created**:
  - `dataset/team_review/images/*` (958 files)
  - `dataset/team_review/labels/*` (958 files)
  - `dataset/team_review/classes.txt`
  - `dataset/team_review/index.csv`
  - `dataset/team_review/rules.txt`
  - `dataset/team_review/README_TEAM.txt`
  - `dataset/team_review.zip`
  - `dataset/check_package.py`
- **Verification**: Run `C:\aura_train\venv\Scripts\python.exe dataset/check_package.py`:
  - Asserts `len(images) == len(labels) == 958`
  - Asserts all image names are unique
  - Asserts all label IDs are within 0..6
  - Asserts `index.csv` contains exactly 958 rows matching images
  - Prints counts per split and per class.

---

### Step 2: Standalone HTML Review & Edit Tool (`review_tool.html`)
- **Action**: Build `dataset/team_review/review_tool.html` in modular stages:
  - **Part 2a (Skeleton & Local Directory Loading)**: Input with `webkitdirectory` to select `team_review` folder. Read files locally using FileReader / Object URLs (no network, runs from `file://`).
  - **Part 2b (Sharding & Viewer)**:
    - Reviewer name and work partition (`I am reviewer k of N`). Shows images where `sorted_index % N == k - 1`.
    - Sorting order: test first (`manual_check`, `manual_review`, `auto_cleaned`, then alphabetical), then val, then train, then clutch_set.
    - Filters for split, class folder, tier, and verdict.
    - Large canvas viewer displaying image and bounding boxes with color coding and class names. Header showing metadata and review count.
  - **Part 2c (Interactive Box Editing)**:
    - Click to select box; Delete key to remove.
    - Keys 1-7 set class of selected box.
    - Click & drag on empty canvas to create new box with active class.
    - Drag edges / corner handles to resize box.
    - Full Undo/Redo history stack (Ctrl+Z / Ctrl+Y).
    - "Reset to draft" button per image.
  - **Part 2d (Verdicts & Persistence)**:
    - Keys: `K` = OK, `F` = FIX (auto-triggered on box edit), `X` = EXCLUDE with dropdown reasons (`cap_only`, `wrong_part`, `not_in_classes`, `blurry`, `duplicate`, `other`) and notes.
    - Prefilled verdicts from `index.csv` display as "prefilled" until confirmed or edited.
    - Autosave to `localStorage` (try/catch wrapped).
    - Save/Load JSON progress file to migrate state across machines.
  - **Part 2e (Export System)**:
    - Exports `verdicts_<reviewer>.csv` and `boxes_<reviewer>.csv` simultaneously.
    - Strict validation: prevents export if unreviewed items remain in the active partition unless "export partial" is checked.
- **Files Created**:
  - `dataset/team_review/review_tool.html`
- **Verification**: Run Playwright test script (`scripts/test_review_tool_playwright.py`) on a 12-image mock package in a temporary directory:
  - Tests directory load via webkitdirectory / mock data injection.
  - Confirms sharding: `k=2 of N=3` yields exactly 4 images in correct order.
  - Confirms verdict keys (K, F, X) and exclusion reason recording.
  - Confirms box drawing, deletion, class reassignment, and metric updates (`boxes_before`, `boxes_after`, `boxes_deleted`, `boxes_added`, `class_changes`).
  - Confirms JSON progress file export & restore.
  - Confirms CSV export outputs both files with exact required columns and row counts.

---

### Step 3: Multi-Reviewer Merge Tool (`merge_team_review.py`)
- **Action**: Implement `dataset/team_review/merge_team_review.py`:
  - Scans `dataset/team_review/returned/` for pairs of `verdicts_*.csv` and `boxes_*.csv`.
  - Reconciles verdicts and annotations across reviewers:
    - Detects conflicts (same image reviewed with different verdicts or differing box coordinates). Flags conflicts to `conflicts.csv` and retains neither automatically.
    - Validates box coordinates ($0 \le cx, cy, w, h \le 1$, $w, h > 0$) and class IDs ($0..6$).
  - Assembles verified dataset in `dataset/yolo_reviewed/`:
    - `images/` and `labels/` partitioned into `train`, `val`, `test` splits.
    - Generates 6-class `data.yaml` and 1-class clutch `data.yaml`.
    - Generates `reviewed_manifest.csv` with provenance (`ok_unchanged`, `fixed`, `excluded`, `unreviewed_draft`).
    - Enforces safety rule: never place an excluded or unreviewed image in the `test` split.
  - Includes `--self-test` CLI option that creates a synthetic package with 2 reviewers, 1 conflict, 1 exclusion, and 1 malformed box, verifying all are caught and reported.
- **Files Created**:
  - `dataset/team_review/merge_team_review.py`
- **Verification**:
  - Execute `C:\aura_train\venv\Scripts\python.exe dataset/team_review/merge_team_review.py --self-test` and assert code 0 with expected diagnostic output.

---

### Step 4: Final Validation, Integrity Check, and Reporting
- **Action**:
  - Re-verify `check_package.py` and `merge_team_review.py --self-test` from a clean shell.
  - Verify dataset immutability: assert file counts and timestamps of `dataset/yolo_draft`, `dataset/yolo_full`, `dataset/prelabel`, `dataset/staging`, and `dataset/review_pack` remain completely unmodified.
  - Generate comprehensive execution summary under 30 lines.

---

## 3. Risks & Mitigations
1. **Risk: `test_triage.csv` location**: `dataset/review_pack/test_triage.csv` was missing in `dataset/review_pack`, but present in user Downloads.
   - *Mitigation*: Fallback reader looks in `C:\Users\mayan\Downloads\test_triage.csv` without modifying `dataset/review_pack`.
2. **Risk: Browser directory picker restrictions**: `webkitdirectory` behaves differently across browser versions and automation harnesses.
   - *Mitigation*: Design `review_tool.html` with robust file parsing, graceful feedback, and automated test hooks for file ingestion.
3. **Risk: Large zip archive size**: 958 images could be slow to zip or exceed memory if zipped inefficiently.
   - *Mitigation*: Stream zip creation with `zipfile.ZIP_DEFLATED` in Python.
4. **Risk: Coordinate normalization & rounding**: Sub-pixel canvas coordinates can cause drift.
   - *Mitigation*: All exported coordinates strictly normalized $0..1$ rounded to 6 decimal places ($cx, cy, w, h$).

