# Team Review Package v3 Upgrade Plan

## 1. Goal
Fix `dataset/team_review/review_tool.html` to eliminate silent label-loading failures, prevent data corruption where images with missing draft boxes are exported as empty annotations, add transparent startup diagnostics, and introduce a merge safety net in `dataset/team_review/merge_team_review.py`.

---

## 2. Steps Overview

### Step 0: Reproduction & Root Cause Analysis
- Quote the exact functions in current `review_tool.html` responsible for mapping label files to images and parsing labels.
- Set up test harness using Playwright against the 12-image mock package (`temp/mock_team_review/`) for 7 scenarios:
  - **(a) correct folder**: picking `temp/mock_team_review/`.
  - **(b) parent folder**: picking `temp/` which contains `mock_team_review/`.
  - **(c) nested folder**: picking `temp/mock_nested/` where package is inside `mock_team_review/mock_team_review/`.
  - **(d) CRLF line endings**: label files formatted with Windows `\r\n`.
  - **(e) uppercase extensions**: images as `.JPG` and labels as `.TXT`.
  - **(f) missing labels folder**: package with `images/` and `index.csv` but no `labels/`.
  - **(g) stale localStorage**: pre-populating localStorage with old review data containing empty boxes.
- Measure boxes loaded vs expected for each scenario and document why failures occur.

### Step 1: Implementation of Tool Fixes (`dataset/team_review/review_tool.html`)
- **Indexing by Normalized Stem**:
  - Strip extension, normalize backslashes to `/`, lower-case stem.
  - Traverse all picked files regardless of directory nesting depth.
  - Priority rule: if duplicate stems exist, prefer `.txt` files under a directory path matching `/\blabels\b/i` and images under `/\bimages\b/i`. Support extensions `.jpg`, `.jpeg`, `.png`, `.webp` (case-insensitive).
- **Tolerant Label Parser**:
  - Split using `/\r?\n/`, trim lines, ignore empty lines.
  - Accept variable whitespace (spaces or tabs).
  - Validate 5 numeric fields per line (`class_id cx cy w h`), ensure `class_id` is an integer between 0 and 6, and coordinates are floats between 0.0 and 1.0.
  - Track count of invalid/malformed lines for startup reporting.
- **Startup Diagnostics Modal**:
  - Shows automatically upon folder selection (dismissible via button or clicking outside).
  - Displays: Total images found, label files found, images with matching label, images with >= 1 box, images with empty label, first 5 unmatched images, first 5 unmatched labels, `index.csv` present (yes/no), `classes.txt` present (yes/no), browser user-agent / name / version.
- **Loud Failure & Export Lock**:
  - If 0 label files are found OR matching rate < 90%:
    - Show persistent red banner: `"Labels not loaded. Pick the folder that contains images/, labels/ and index.csv"`.
    - Disable Export button unless reviewer explicitly checks an override checkbox: `"I know the draft boxes are missing"`.
- **Automatic Root Path Resolution**:
  - Automatically detect when the picked folder is the parent or nested copy by locating the directory containing `images/`, `labels/`, and `index.csv`.
- **Decouple Draft Boxes from LocalStorage & Package Fingerprinting**:
  - Never allow `boxesBefore` to be overwritten by localStorage; `boxesBefore` is strictly computed from the parsed label file.
  - Include package fingerprint in stored progress: `{ imageCount: N, firstImage: '...', lastImage: '...' }`.
  - On loading, if stored fingerprint does not match the active package, warn the user and ignore the stale progress.
- **Export Guard**:
  - When Export is clicked, check for images marked `OK` where `boxesBefore === 0` but either the label file had >= 1 box or no label file was matched.
  - If found, prompt with a modal warning detailing the count and first 5 affected images before proceeding.
- **Browser Compatibility Message & Versioning**:
  - If `webkitdirectory` is unsupported, display a clear notice recommending Chrome or Edge desktop.
  - Add footer version indicator: `"v3"`.

### Step 2: Merge Safety Net (`dataset/team_review/merge_team_review.py`)
- Add validation in `merge_team_review.py`:
  - When parsing `verdicts_<reviewer>.csv`, compare reported `boxes_before` with the count of boxes in the baseline label file from `dataset/team_review/labels/<stem>.txt`.
  - If `boxes_before` mismatches (e.g., reported 0 when draft has boxes):
    - Do NOT auto-apply that reviewer's `OK` verdict (preserve draft label, flag image as unverified in `reviewed_manifest.csv`).
    - Record mismatch in `dataset/team_review/returned/suspicious_reviews.csv` with columns: `reviewer,image,boxes_before_reported,boxes_in_draft`.
  - Print per-reviewer count of suspicious entries.
  - Add test case in `--self-test` simulating a corrupted reviewer export (reported `boxes_before = 0` for draft with 2 boxes) and verify detection and isolation.

### Step 3: Verification & Packaging
- Re-run scenarios (a)-(g) in Playwright with the updated tool:
  - Verify (a)-(e) load 100% of expected boxes.
  - Verify (f) displays red blocking banner and disables Export.
  - Verify (g) detects fingerprint mismatch, displays warning, and ignores stale progress.
- Attempt execution in Playwright Firefox if installed (record NOT RUN if browser not present).
- Run `merge_team_review.py --self-test` and `check_package.py`.
- Verify export CSV columns remain identical (`verdicts_<name>.csv` has 12 columns, `boxes_<name>.csv` has 6 columns).
- Rebuild `dataset/team_review.zip` and quote exact byte size.
- Log execution in `dataset/RUNLOG.md`.

---

## 3. Files Touched
- `dataset/team_review_PLAN_v3.md` (this plan)
- `dataset/team_review/review_tool.html`
- `dataset/team_review/merge_team_review.py`
- `dataset/team_review.zip`
- `dataset/RUNLOG.md`
- Scratch verification scripts in `audit_scripts/`

---

## 4. Foreseen Risks & Fallback Strategy
- **Risk**: Stems matching across different subdirectories if user selects parent directory with duplicates.
  - *Mitigation*: Specific priority rule favoring `labels/` for `.txt` and `images/` for images, plus root package detection.
- **Risk**: Playwright directory upload in headless Chromium.
  - *Mitigation*: Leverage file input `setInputFiles` with relative paths simulating directory picker, as verified in v1/v2 plans.
