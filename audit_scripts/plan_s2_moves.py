import os
import re
import subprocess
from pathlib import Path

ROOT = Path(r"E:\desktop1\ml\AuraMachina")
SCRIPTS_DIR = ROOT / "scripts"

files_to_check = [
    ROOT / "dataset" / "MODEL_CARD.md",
    ROOT / "dataset" / "RUNLOG.md",
    ROOT / "dataset" / "pipeline" / "README.md",
]

file_contents = {}
for f in files_to_check:
    if f.exists():
        file_contents[f.name] = f.read_text(encoding="utf-8", errors="ignore")
    else:
        file_contents[f.name] = ""

scripts = sorted([f for f in os.listdir(SCRIPTS_DIR) if f.endswith(".py")])

plan = []

for s in scripts:
    fp = SCRIPTS_DIR / s
    code = fp.read_text(encoding="utf-8", errors="ignore")
    stem = fp.stem
    
    # Check if name or stem appears in MODEL_CARD.md, RUNLOG.md, or dataset/pipeline/README.md
    quoted_in = []
    for fname, content in file_contents.items():
        if s in content or stem in content:
            quoted_in.append(fname)
            
    # Also check specific outputs from the script
    # E.g., for run_pipeline_eval_v2: "pipeline evaluation", "eval_v2", mAP, precision, etc.
    if s == "run_pipeline_eval_v2.py" or "MODEL_CARD.md" in quoted_in or "RUNLOG.md" in quoted_in or "README.md" in quoted_in:
        is_reproduction = True
    elif "train" in s or "stage" in s or "clean" in s or "prepare" in s or "label" in s:
        is_reproduction = True
    else:
        is_reproduction = False
        
    dest_folder = "reproduction" if is_reproduction else "_archive/2026-11-17/scripts"
    
    # Check git tracking
    res = subprocess.run(["git", "ls-files", "--error-unmatch", f"scripts/{s}"], cwd=str(ROOT), capture_output=True)
    is_tracked = (res.returncode == 0)
    
    # Check relative path assumptions
    rel_assumptions = []
    for idx, line in enumerate(code.splitlines()):
        if "sys.path" in line:
            rel_assumptions.append(f"L{idx+1}: sys.path edit: {line.strip()}")
        if "__file__" in line:
            rel_assumptions.append(f"L{idx+1}: __file__ ref: {line.strip()}")
        if re.search(r'open\s*\(\s*["\'](?!/|[A-Za-z]:)', line):
            rel_assumptions.append(f"L{idx+1}: relative open: {line.strip()}")
        if 'os.path.join("dataset"' in line or "os.path.join('dataset'" in line or 'os.path.exists("dataset"' in line:
            rel_assumptions.append(f"L{idx+1}: assumed cwd dataset: {line.strip()}")

    plan.append({
        "script": s,
        "quoted_in": quoted_in,
        "is_reproduction": is_reproduction,
        "dest_folder": dest_folder,
        "is_tracked": is_tracked,
        "rel_assumptions": rel_assumptions
    })

print(f"{'Script':<30} | {'Tracked':<7} | {'Dest Folder':<28} | {'Quoted In'}")
print("-" * 90)
for p in plan:
    print(f"{p['script']:<30} | {str(p['is_tracked']):<7} | {p['dest_folder']:<28} | {', '.join(p['quoted_in'])}")

import json
(ROOT / "audit_scripts" / "s2_plan.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")

