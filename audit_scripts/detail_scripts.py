import os
import re

ROOT = r"E:\desktop1\ml\AuraMachina"
SCRIPTS_DIR = os.path.join(ROOT, "scripts")

scripts = [f for f in os.listdir(SCRIPTS_DIR) if f.endswith(".py")]

with open(os.path.join(ROOT, "dataset", "RUNLOG.md"), "r", encoding="utf-8", errors="ignore") as f:
    runlog_txt = f.read()

with open(os.path.join(ROOT, "dataset", "MODEL_CARD.md"), "r", encoding="utf-8", errors="ignore") as f:
    model_card_txt = f.read()

report = []
for s in sorted(scripts):
    fp = os.path.join(SCRIPTS_DIR, s)
    with open(fp, "r", encoding="utf-8", errors="ignore") as sf:
        lines = sf.readlines()
    
    # Docstring / purpose
    purpose = ""
    for l in lines[:25]:
        st = l.strip()
        if st.startswith('"""') or st.startswith("'''") or st.startswith("#"):
            c = st.strip("#\"' ")
            if len(c) > 5 and not purpose:
                purpose = c
    if not purpose and lines:
        purpose = lines[0].strip()[:80]
        
    in_runlog = s in runlog_txt
    in_model_card = s in model_card_txt
    
    # Check if train script
    if "train" in s:
        kind = "REPRODUCTION RECORD"
        desc = "Training script used in historical model training runs"
        decision = "ARCHIVE (reproduction/)"
    elif "eval" in s or "pipeline_eval" in s:
        kind = "ONE-OFF SCRIPT"
        desc = "Pipeline evaluation experiment"
        decision = "ARCHIVE (scripts/_archive/)"
    elif "prepare" in s or "stage" in s or "clean" in s or "label" in s:
        kind = "REPRODUCTION RECORD"
        desc = "Data transformation / staging step recorded in RUNLOG"
        decision = "ARCHIVE (reproduction/)"
    elif "playwright" in s:
        kind = "ONE-OFF SCRIPT"
        desc = "Headless browser validation script for triage UI"
        decision = "ARCHIVE (scripts/_archive/)"
    elif "monitor" in s:
        kind = "ONE-OFF SCRIPT"
        desc = "Training monitor polling script"
        decision = "ARCHIVE (scripts/_archive/)"
    else:
        kind = "ONE-OFF SCRIPT"
        desc = "Utility/triage script"
        decision = "ARCHIVE (scripts/_archive/)"
        
    report.append({
        "file": s,
        "lines": len(lines),
        "size": os.path.getsize(fp),
        "purpose": purpose,
        "runlog": in_runlog,
        "model_card": in_model_card,
        "kind": kind,
        "decision": decision
    })

print(f"{'File':<30} | {'Lines':>5} | {'Runlog':>6} | {'MCard':>5} | {'Kind':<20} | {'Purpose'}")
print("-" * 110)
for r in report:
    print(f"{r['file']:<30} | {r['lines']:>5} | {str(r['runlog']):>6} | {str(r['model_card']):>5} | {r['kind']:<20} | {r['purpose'][:45]}")

