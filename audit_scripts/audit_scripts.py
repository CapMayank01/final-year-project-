import os
import re
import json

ROOT = r"E:\desktop1\ml\AuraMachina"
PYTHON_EXE = r"C:\aura_train\venv\Scripts\python.exe"

# Script locations to examine
TARGET_DIRS = [
    ROOT,
    os.path.join(ROOT, "scripts"),
    os.path.join(ROOT, "model_prep"),
    os.path.join(ROOT, "llm_rag"),
    os.path.join(ROOT, "dataset"),
]

PROTECTED = {
    "dataset/team_review",
    "dataset/team_review.zip",
    "dataset/yolo_full",
    "dataset/yolo_draft",
    "dataset/prelabel",
    "dataset/staging_synth",
    "dataset/raw",
    "dataset/excluded",
    "dataset/models",
    "dataset/manifest.csv",
    "dataset/RUNLOG.md",
    "dataset/MODEL_CARD.md",
    "dataset/pipeline/class_names.json",
    "dataset/pipeline/aura_pipeline.py",
    "dataset/make_split.py",
    "dataset/stage_and_manifest.py",
    "dataset/team_review/merge_team_review.py",
    "dataset/team_review/review_tool.html",
    "dataset/review_pack/test_triage.csv",
}

def normalize_rel(path):
    rel = os.path.relpath(path, ROOT).replace("\\", "/")
    return rel

# Find all script files (.py, .bat, .sh, .ps1)
scripts = []
for d in TARGET_DIRS:
    if not os.path.exists(d):
        continue
    for item in os.listdir(d):
        full_path = os.path.join(d, item)
        if os.path.isfile(full_path):
            ext = os.path.splitext(item)[1].lower()
            if ext in [".py", ".bat", ".sh", ".ps1"]:
                rel = normalize_rel(full_path)
                # don't include audit_scripts themselves
                if rel.startswith("audit_scripts/"):
                    continue
                scripts.append((rel, full_path, ext))

# Also search subdirectories in model_prep and llm_rag
for sub in ["model_prep", "llm_rag", "scripts"]:
    full_sub = os.path.join(ROOT, sub)
    if os.path.exists(full_sub):
        for root_dir, dirs, files in os.walk(full_sub):
            for f in files:
                ext = os.path.splitext(f)[1].lower()
                if ext in [".py", ".bat", ".sh", ".ps1"]:
                    full_p = os.path.join(root_dir, f)
                    rel = normalize_rel(full_p)
                    if (rel, full_p, ext) not in scripts and not rel.startswith("audit_scripts/"):
                        scripts.append((rel, full_p, ext))

print(f"Total scripts found: {len(scripts)}")

# All files in project to grep for references
# Load project_inventory.json
with open(os.path.join(ROOT, "audit_scripts", "project_inventory.json"), "r", encoding="utf-8") as f:
    inv_data = json.load(f)
inventory = inv_data["project_files"]

# Collect text files in inventory to search in
text_files = []
for item in inventory:
    rel = item["path"].replace("\\", "/")
    ext = os.path.splitext(rel)[1].lower()
    if ext in [".py", ".kt", ".kts", ".xml", ".md", ".json", ".txt", ".bat", ".sh", ".csv", ".yaml", ".yml", ".gradle"]:
        text_files.append((rel, os.path.join(ROOT, rel.replace("/", os.sep))))

print(f"Total project text files to search in: {len(text_files)}")

# Read all text files content into memory
contents = {}
for rel, full_path in text_files:
    try:
        with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
            contents[rel] = f.read()
    except Exception as e:
        pass

results = []

for rel, full_path, ext in sorted(scripts):
    basename = os.path.basename(rel)
    stem = os.path.splitext(basename)[0]
    
    # 1. Summary line (first docstring or first comments)
    summary = ""
    lines_count = 0
    size_bytes = os.path.getsize(full_path)
    try:
        with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
            raw_lines = f.readlines()
            lines_count = len(raw_lines)
            for line in raw_lines[:20]:
                s = line.strip()
                if s.startswith("#") or s.startswith("::") or s.startswith('"""') or s.startswith("'''"):
                    clean = s.strip("#:\"' ")
                    if len(clean) > 5 and not summary:
                        summary = clean
                if not summary and s and not s.startswith("import") and not s.startswith("from"):
                    if '"""' in s:
                        summary = s.split('"""')[1].strip()
    except Exception as e:
        summary = str(e)

    # 2. Grep references across repo
    # Search for basename and stem
    refs = []
    for doc_rel, doc_text in contents.items():
        if doc_rel == rel:
            continue
        # Check if basename appears
        if basename in doc_text:
            refs.append(doc_rel)
        elif stem in doc_text and len(stem) > 4:
            # Check whole word match
            if re.search(r'\b' + re.escape(stem) + r'\b', doc_text):
                refs.append(doc_rel)

    is_protected = rel in PROTECTED
    
    # Determine classification
    classification = "UNKNOWN"
    reason = ""

    if is_protected:
        classification = "KEEP (PROTECTED)"
        reason = "Explicitly protected by prompt rules"
    elif "test" in basename.lower() and len(refs) == 0:
        classification = "DELETE-CANDIDATE"
        reason = "Test/scratch script with no references"
    elif len(refs) == 0:
        if "train" in basename.lower() or "export" in basename.lower() or "synth" in basename.lower() or "prep" in basename.lower():
            classification = "REPRODUCTION RECORD"
            reason = "Training/preparation script with no live callers; preserves model/data pipeline history"
        else:
            classification = "ARCHIVE"
            reason = "Standalone script with 0 references in project code/docs"
    else:
        # Check where it's referenced
        doc_refs = [r for r in refs if r.endswith(".md") or "RUNLOG" in r]
        code_refs = [r for r in refs if not (r.endswith(".md") or "RUNLOG" in r)]
        if code_refs:
            classification = "KEEP"
            reason = f"Referenced in active code: {', '.join(code_refs[:3])}"
        elif doc_refs:
            if "train" in basename.lower() or "eval" in basename.lower():
                classification = "REPRODUCTION RECORD"
                reason = f"Referenced in documentation/logs: {', '.join(doc_refs[:3])}"
            else:
                classification = "ARCHIVE"
                reason = f"Only referenced in logs/docs: {', '.join(doc_refs[:3])}"

    results.append({
        "rel_path": rel,
        "basename": basename,
        "size_bytes": size_bytes,
        "lines": lines_count,
        "summary": summary[:120],
        "references_count": len(refs),
        "references": refs,
        "classification": classification,
        "reason": reason,
        "is_protected": is_protected
    })

# Write output
out_json = os.path.join(ROOT, "audit_scripts", "scripts_audit.json")
with open(out_json, "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2)

out_log = os.path.join(ROOT, "audit_scripts", "scripts_audit.log")
with open(out_log, "w", encoding="utf-8") as f:
    f.write(f"Audited {len(results)} scripts:\n")
    for r in results:
        f.write(f"[{r['classification']}] {r['rel_path']} ({r['lines']} lines, {r['size_bytes']} bytes) - {r['reason']}\n")
        f.write(f"   Summary: {r['summary']}\n")
        f.write(f"   Refs ({r['references_count']}): {', '.join(r['references'][:5])}\n\n")

print(f"Analysis written to {out_json} and {out_log}")
