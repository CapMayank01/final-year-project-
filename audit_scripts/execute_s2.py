import os
import shutil
import subprocess
import py_compile
from pathlib import Path

ROOT = Path(r"E:\desktop1\ml\AuraMachina")
PYTHON_EXE = r"C:\aura_train\venv\Scripts\python.exe"

reproduction_dir = ROOT / "reproduction"
reproduction_dir.mkdir(parents=True, exist_ok=True)

archive_scripts_dir = ROOT / "_archive" / "2026-11-17" / "scripts"
archive_scripts_dir.mkdir(parents=True, exist_ok=True)

import json
with open(ROOT / "audit_scripts" / "s2_plan.json", "r", encoding="utf-8") as f:
    plan = json.load(f)

applied_moves = []
compile_results = []
help_outputs = []
rel_reports = []

for item in plan:
    s = item["script"]
    src = ROOT / "scripts" / s
    dest_folder = ROOT / item["dest_folder"]
    dest = dest_folder / s
    
    # Move file
    shutil.move(str(src), str(dest))
    applied_moves.append({
        "script": s,
        "src": f"scripts/{s}",
        "dest": f"{item['dest_folder']}/{s}",
        "reverse": f'Move-Item -Path "{item["dest_folder"]}/{s}" -Destination "scripts/{s}"'
    })
    
    # py_compile
    try:
        py_compile.compile(str(dest), doraise=True)
        compile_results.append((s, "PASS"))
    except Exception as e:
        compile_results.append((s, f"FAIL: {e}"))
        
    # --help
    try:
        proc = subprocess.run([PYTHON_EXE, str(dest), "--help"], capture_output=True, text=True, timeout=5)
        help_out = proc.stdout.strip() or proc.stderr.strip()
        help_outputs.append((s, proc.returncode, help_out[:200] if help_out else "NO_OUTPUT"))
    except Exception as e:
        help_outputs.append((s, -1, f"ERROR: {e}"))
        
    # rel assumptions
    rel_reports.append((s, item["dest_folder"], item["rel_assumptions"]))

# Write scripts/README.md (exactly 10 lines)
readme_lines = [
    "# Scripts Directory",
    "",
    "The 21 historical one-off and model/data reproduction scripts have been relocated:",
    "- 14 reproduction records were moved to `/reproduction/` (e.g., training, dataset staging).",
    "- 7 ad-hoc triage, verification, and evaluation scripts moved to `/_archive/2026-11-17/scripts/`.",
    "",
    "Active operational ML workflows are maintained under `dataset/pipeline/` and `dataset/team_review/`.",
    "Model preparation and runtime asset generation tools reside under `model_prep/scripts/`.",
    "See `CLEANUP_APPLIED.md` for the exact manifest of relocated files and reverse commands.",
    ""
]
(ROOT / "scripts" / "README.md").write_text("\n".join(readme_lines), encoding="utf-8")

# Record in CLEANUP_APPLIED.md
cleanup_applied_text = "\n### S2. Relocated Scripts (21 files)\n"
cleanup_applied_text += f"- **Moved to reproduction/** ({sum(1 for m in applied_moves if 'reproduction' in m['dest'])} files):\n"
for m in applied_moves:
    if "reproduction" in m["dest"]:
        cleanup_applied_text += f"  - `{m['src']}` -> `{m['dest']}`\n"
cleanup_applied_text += f"- **Moved to _archive/2026-11-17/scripts/** ({sum(1 for m in applied_moves if '_archive' in m['dest'])} files):\n"
for m in applied_moves:
    if "_archive" in m["dest"]:
        cleanup_applied_text += f"  - `{m['src']}` -> `{m['dest']}`\n"
cleanup_applied_text += "\n- **Reverse Commands**:\n```powershell\n"
for m in applied_moves:
    cleanup_applied_text += f"{m['reverse']}\n"
cleanup_applied_text += "```\n"

with open(ROOT / "CLEANUP_APPLIED.md", "a", encoding="utf-8") as f:
    f.write(cleanup_applied_text)

# Save audit report
out_report = {
    "compile_results": compile_results,
    "help_outputs": help_outputs,
    "rel_reports": rel_reports
}
with open(ROOT / "audit_scripts" / "s2_execution_report.json", "w", encoding="utf-8") as f:
    json.dump(out_report, f, indent=2)

print("S2 executed successfully.")

