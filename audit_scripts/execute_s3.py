import os
import hashlib
import shutil
import difflib
import subprocess
from pathlib import Path

ROOT = Path(r"E:\desktop1\ml\AuraMachina")

pairs = [
    ("dataset/for_review/aura_pipeline.py", "dataset/pipeline/aura_pipeline.py"),
    ("dataset/for_review/class_names.json", "dataset/pipeline/class_names.json"),
    ("dataset/for_review/prepare_yolo_tflite.py", "model_prep/scripts/prepare_yolo_tflite.py"),
    ("dataset/for_review/train_yolo.py", "model_prep/scripts/train_yolo.py"),
    ("dataset/for_review/Detection.kt", "android_app/app/src/main/java/com/auramachina/domain/model/Detection.kt"),
    ("dataset/for_review/ModelConfig.kt", "android_app/app/src/main/java/com/auramachina/data/config/ModelConfig.kt"),
    ("dataset/for_review/TfliteVisionModule.kt", "android_app/app/src/main/java/com/auramachina/data/vision/TfliteVisionModule.kt"),
    ("dataset/for_review/coco_labels.txt", "android_app/app/src/main/assets/labels/coco_labels.txt"),
]

def file_md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()

archive_dir = ROOT / "_archive" / "2026-11-17" / "dataset" / "for_review"
archive_dir.mkdir(parents=True, exist_ok=True)

results = []
diff_reports = {}
reverse_cmds = []

for review_rel, canon_rel in pairs:
    review_p = ROOT / review_rel
    canon_p = ROOT / canon_rel
    
    if not review_p.exists():
        results.append((review_rel, canon_rel, "NOT_FOUND", "N/A", "N/A", "SKIPPED"))
        continue
        
    md5_review = file_md5(review_p)
    md5_canon = file_md5(canon_p)
    is_match = (md5_review == md5_canon)
    
    # check git tracked
    res = subprocess.run(["git", "ls-files", "--error-unmatch", review_rel], cwd=str(ROOT), capture_output=True)
    is_tracked = (res.returncode == 0)
    
    if is_match:
        dest_p = archive_dir / review_p.name
        # Archive file
        if is_tracked:
            # git mv
            subprocess.run(["git", "mv", review_rel, f"_archive/2026-11-17/{review_rel}"], cwd=str(ROOT), check=True)
            reverse_cmds.append(f'git mv "_archive/2026-11-17/{review_rel}" "{review_rel}"')
        else:
            shutil.move(str(review_p), str(dest_p))
            reverse_cmds.append(f'Move-Item -Path "_archive/2026-11-17/{review_rel}" -Destination "{review_rel}"')
        action = "ARCHIVED (Identical MD5)"
    else:
        # Diff summary
        r_lines = review_p.read_text(encoding="utf-8", errors="ignore").splitlines()
        c_lines = canon_p.read_text(encoding="utf-8", errors="ignore").splitlines()
        diff = list(difflib.unified_diff(c_lines, r_lines, fromfile=canon_rel, tofile=review_rel))
        diff_reports[review_rel] = diff[:20]
        action = "LEFT_IN_PLACE (Diff detected)"
        
    results.append({
        "review_file": review_rel,
        "canonical_file": canon_rel,
        "md5_review": md5_review,
        "md5_canon": md5_canon,
        "match": is_match,
        "action": action
    })

print(f"{'Review File':<42} | {'Match':<6} | {'MD5 Review':<32} | {'Action'}")
print("-" * 110)
for r in results:
    print(f"{r['review_file']:<42} | {str(r['match']):<6} | {r['md5_review']:<32} | {r['action']}")

# Write to CLEANUP_APPLIED.md
applied_text = "\n### S3. dataset/for_review/ Consolidation\n"
applied_text += "| Review File | Canonical File | Match | MD5 Review | MD5 Canon | Action |\n"
applied_text += "|---|---|---|---|---|---|\n"
for r in results:
    applied_text += f"| `{r['review_file']}` | `{r['canonical_file']}` | {r['match']} | `{r['md5_review']}` | `{r['md5_canon']}` | {r['action']} |\n"

if reverse_cmds:
    applied_text += "\n- **Reverse Commands**:\n```powershell\n"
    for rc in reverse_cmds:
        applied_text += f"{rc}\n"
    applied_text += "```\n"

with open(ROOT / "CLEANUP_APPLIED.md", "a", encoding="utf-8") as f:
    f.write(applied_text)

import json
(ROOT / "audit_scripts" / "s3_results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")

