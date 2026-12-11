import os
import re
from pathlib import Path

ROOT = Path(r"E:\desktop1\ml\AuraMachina")

moved_scripts = {
    # reproduction (14)
    "clean_train_labels.py": ROOT / "reproduction" / "clean_train_labels.py",
    "finalize_phase3.py": ROOT / "reproduction" / "finalize_phase3.py",
    "label_clutch.py": ROOT / "reproduction" / "label_clutch.py",
    "prepare_clutch2_dataset.py": ROOT / "reproduction" / "prepare_clutch2_dataset.py",
    "prepare_clutch2_full.py": ROOT / "reproduction" / "prepare_clutch2_full.py",
    "prepare_clutch_yolo.py": ROOT / "reproduction" / "prepare_clutch_yolo.py",
    "prepare_full_dataset.py": ROOT / "reproduction" / "prepare_full_dataset.py",
    "prepare_roboflow_upload.py": ROOT / "reproduction" / "prepare_roboflow_upload.py",
    "run_pipeline_eval_v2.py": ROOT / "reproduction" / "run_pipeline_eval_v2.py",
    "stage_clutch.py": ROOT / "reproduction" / "stage_clutch.py",
    "train_clutch_full.py": ROOT / "reproduction" / "train_clutch_full.py",
    "train_clutch_v0.py": ROOT / "reproduction" / "train_clutch_v0.py",
    "train_clutch_v2.py": ROOT / "reproduction" / "train_clutch_v2.py",
    "train_clutch_v2_full.py": ROOT / "reproduction" / "train_clutch_v2_full.py",
    # _archive (7)
    "audit_yolo_draft.py": ROOT / "_archive" / "2026-11-17" / "scripts" / "audit_yolo_draft.py",
    "build_review_pack.py": ROOT / "_archive" / "2026-11-17" / "scripts" / "build_review_pack.py",
    "build_test_triage.py": ROOT / "_archive" / "2026-11-17" / "scripts" / "build_test_triage.py",
    "eval_and_export_run.py": ROOT / "_archive" / "2026-11-17" / "scripts" / "eval_and_export_run.py",
    "monitor_run.py": ROOT / "_archive" / "2026-11-17" / "scripts" / "monitor_run.py",
    "run_pipeline_eval.py": ROOT / "_archive" / "2026-11-17" / "scripts" / "run_pipeline_eval.py",
    "test_triage_playwright.py": ROOT / "_archive" / "2026-11-17" / "scripts" / "test_triage_playwright.py",
}

report = []

for name, p in sorted(moved_scripts.items()):
    content = p.read_text(encoding="utf-8", errors="ignore")
    lines = content.splitlines()
    loc = "reproduction/" if "reproduction" in str(p) else "_archive/2026-11-17/scripts/"
    
    # check indicators of relative location to scripts/
    uses_file = any("__file__" in l for l in lines)
    uses_sys_path = any("sys.path" in l for l in lines)
    uses_dotdot = any(".." in l for l in lines)
    
    issues = []
    for idx, l in enumerate(lines):
        if "__file__" in l:
            issues.append(f"L{idx+1}: {l.strip()}")
        elif "sys.path" in l:
            issues.append(f"L{idx+1}: {l.strip()}")
        elif ".." in l and ("os.path" in l or "Path(" in l or "open(" in l or "/" in l or "\\" in l):
            issues.append(f"L{idx+1}: {l.strip()}")

    # Determine if it breaks when run from new location
    # Note: scripts run from repo root vs run as cd folder/
    # If a script uses `os.path.dirname(__file__) + '/../dataset'`, then:
    # From scripts/: __file__/.. was repo root.
    # From reproduction/: __file__/.. is ALSO repo root! (reproduction is at same depth as scripts!)
    # From _archive/2026-11-17/scripts/: __file__/.. is _archive/2026-11-17/ (NOT repo root!)
    
    status = "WORKS (CWD-dependent or same depth in reproduction/)"
    if "_archive" in loc:
        if uses_file and uses_dotdot:
            status = "BREAKS from _archive (expects __file__/.. to be repo root, but is 3 levels deep)"
    
    report.append({
        "name": name,
        "location": loc,
        "uses_rel_to_self": (len(issues) > 0),
        "issues": issues,
        "status": status
    })

print(f"{'Script':<28} | {'Loc':<16} | {'Uses Relative Self':<18} | {'Status'}")
print("-" * 100)
for r in report:
    print(f"{r['name']:<28} | {r['location'][:15]:<16} | {str(r['uses_rel_to_self']):<18} | {r['status']}")
    if r['issues']:
        for iss in r['issues']:
            print(f"    {iss}")

import json
(ROOT / "audit_scripts" / "s2_rel_audit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

