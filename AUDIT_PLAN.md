# Aura Machina — Audit Plan (Gate 1: Read-Only Audit)

## 1. Goal
Conduct a thorough, evidence-based read-only audit of the mixed Android (Kotlin) and Python ML codebase ("Aura Machina") to identify dead code, unused dependencies, boilerplate, excess code, duplicates, one-off scripts, reproduction records, generated artifacts, and placeholders without modifying, moving, deleting, or renaming any existing project file.

## 2. Numbered Steps
1. **Baseline Assessment**: Record the exact baseline build status of the Android project (`gradlew assembleDebug`) and every Python module self-test (`make_split.py --self-test`, `stage_and_manifest.py --test-p2-mock`, `merge_team_review.py --self-test`, `aura_pipeline.py --self-test`).
2. **Repository Inventory**: Catalog all non-image repository files with path, size, modification timestamp, kind, identify files > 5MB, and compute MD5 hashes to detect identical files.
3. **One-Off & Tooling Script Analysis**: Inspect root-level, `dataset/`, `scripts/`, `model_prep/`, `llm_rag/`, and other Python scripts; grep for references; verify whether they are reproduction records or disposable single-investigation scripts.
4. **Android Codebase Audit**: Analyze Kotlin source code, resources (`res/`), build configuration (`build.gradle.kts`), and manifest for dead classes/functions/imports, unused resources/dependencies, placeholders, TODOs/FIXMEs, commented blocks, and duplicated model constants, verifying against Hilt DI, reflection, layouts, navigation, and tests.
5. **Python Code Quality Audit**: Inspect kept production scripts for duplicate helper functions, fragmented class definitions, hardcoded absolute paths, syntax/linting issues via `pyflakes`/`compileall`, and unused variables/imports.
6. **Git Hygiene & Large Object Inspection**: Compare `.gitignore` coverage against untracked files, find the top 10 largest historical git objects, and identify committed artifacts that should be ignored.
7. **Consolidate AUDIT.md**: Assemble comprehensive findings table with hypothesis, evidence, counter-evidence check, decision, confidence, risk, undo mechanism, and saved line/byte estimates.
8. **Draft CLEANUP_PLAN.md**: Detail staged, independently reversible cleanup steps ordered by risk (lowest risk first), with verification and exact undo instructions.
9. **Verification of Immutability**: Compare repository MD5 manifest before and after Gate 1 to prove 0 existing project files were altered.

## 3. Step Execution, Proof Criteria, and Fallbacks
| Step | Command / Search | Proof of Finding | Fallback if Proof Missing / Command Fails |
|---|---|---|---|
| 1. Baseline | `gradlew.bat assembleDebug`, `python <script> <test-flag>` | Process exit code + raw stdout/stderr (first 30 lines on error) | Record raw output as baseline error; do not attempt fixes |
| 2. Inventory | Python script `audit_scripts/inventory.py` | Full file manifest table, MD5 collision report, >5MB list | If OS path limits fail, use relative pathlib walks |
| 3. Scripts | `git grep` / ripgrep for script names & symbols | Exact grep match output or verified 0 matches across repo | If grep fails, scan via Python file reader across all text files |
| 4. Android | Grep for R.* references, class usages, DI annotations | Grep output showing 0 usages across code, XML, build, manifests | Mark CONFIDENCE: MEDIUM or LOW and DECISION: KEEP |
| 5. Python | `pyflakes`, `compileall`, ast parsing | Compiler diagnostics & AST call-graph search | If `pyflakes` not installed in venv, use Python stdlib `ast` + `compileall` |
| 6. Git | `git status`, `git verify-pack` / rev-list | Exact command outputs for untracked & pack objects | Use native git porcelain commands |
| 9. Verification | Python MD5 comparison script | "0 files changed" exact diff output | Revert any accidental timestamp/file modification immediately |

## 4. Foreseen Risks
- **Android Gradle Build Failure**: The local environment may lack Android SDK/NDK or specific CMake versions, causing `gradlew assembleDebug` to fail at baseline. Mitigation: Record raw exit code and error output faithfully without altering Gradle scripts.
- **Hidden Reflection / Dynamic Loading**: TFLite modules, MediaPipe, or PaddleOCR might load assets or classes dynamically by string name. Mitigation: Counter-evidence check must search strings across `.kt`, `.xml`, `.json`, `.txt`, and build files before marking anything DEAD.
- **Reproduction Script Misclassification**: Scripts used to generate evaluation benchmarks or figures in `MODEL_CARD.md` / `RUNLOG.md` might look like one-off scripts. Mitigation: Explicit cross-referencing with `MODEL_CARD.md` and `RUNLOG.md`.
- **Accidental Workspace Mutation**: Running tools could emit `.pyc` files or cache directories. Mitigation: All audit scripts placed exclusively in `audit_scripts/`, run without touching existing folders.

## 5. Protected Scope (Will NOT Touch or Recommend for Deletion)
- `dataset/team_review/` and `team_review.zip`
- `dataset/team_review/returned/`
- `dataset/yolo_*/` (all splits and cleaned sets)
- `dataset/prelabel/`
- `dataset/staging*/`
- `dataset/raw/`
- `dataset/excluded/`
- `dataset/models/`
- `dataset/manifest.csv`
- `dataset/RUNLOG.md`
- `dataset/MODEL_CARD.md`
- `dataset/pipeline/class_names.json`
- `dataset/pipeline/aura_pipeline.py`
- `dataset/make_split.py`
- `dataset/stage_and_manifest.py`
- `dataset/team_review/merge_team_review.py`
- `dataset/team_review/review_tool.html`
- `review_pack/test_triage.csv`
- Any data folder actively in use by team workflows.

