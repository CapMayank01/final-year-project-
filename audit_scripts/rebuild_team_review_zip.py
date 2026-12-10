# audit_scripts/rebuild_team_review_zip.py
import zipfile
import os
from pathlib import Path

BASE_DIR = Path(r"E:\desktop1\ml\AuraMachina")
ZIP_PATH = BASE_DIR / "dataset" / "team_review.zip"
TEAM_REVIEW_DIR = BASE_DIR / "dataset" / "team_review"

if ZIP_PATH.exists():
    with zipfile.ZipFile(ZIP_PATH, 'r') as zf:
        namelist = zf.namelist()
        print(f"Existing zip has {len(namelist)} items. First 5: {namelist[:5]}")
        prefix = "team_review/" if namelist[0].startswith("team_review/") else ""
else:
    prefix = "team_review/"

# Rebuild zip with updated review_tool.html and merge_team_review.py
temp_zip = BASE_DIR / "dataset" / "team_review_new.zip"

excluded_dirs = {"returned", "__pycache__"}
file_count = 0

with zipfile.ZipFile(temp_zip, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
    for root, dirs, files in os.walk(TEAM_REVIEW_DIR):
        # Exclude returned directory
        dirs[:] = [d for d in dirs if d not in excluded_dirs]
        for f in files:
            full_path = Path(root) / f
            rel_path = full_path.relative_to(TEAM_REVIEW_DIR.parent)
            zf.write(full_path, arcname=str(rel_path).replace("\\", "/"))
            file_count += 1

if ZIP_PATH.exists():
    ZIP_PATH.unlink()
temp_zip.rename(ZIP_PATH)

size_bytes = ZIP_PATH.stat().st_size
print(f"Rebuilt {ZIP_PATH} with {file_count} files. Size: {size_bytes} bytes ({size_bytes / (1024*1024):.2f} MB)")
