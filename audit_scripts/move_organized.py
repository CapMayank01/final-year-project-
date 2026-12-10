import os
import hashlib
import csv
import shutil
from pathlib import Path

ROOT = Path(r"E:\desktop1\ml\AuraMachina")
ORG_DIR = ROOT / "dataset" / "organized"
BACKUP_DIR = Path(r"C:\aura_backup\organized_2026-11-17")

# 1. Compute SHA-256 manifest
files = sorted([f for f in ORG_DIR.rglob("*") if f.is_file()])
print(f"Hashing {len(files)} files in dataset/organized/...")

manifest_rows = []
for idx, f in enumerate(files):
    h = hashlib.sha256()
    with open(f, "rb") as fp:
        while chunk := fp.read(65536):
            h.update(chunk)
    rel = str(f.relative_to(ORG_DIR)).replace("\\", "/")
    size = f.stat().st_size
    manifest_rows.append({"rel_path": rel, "size_bytes": size, "sha256": h.hexdigest()})

manifest_out = ROOT / "dataset" / "organized_manifest.csv"
with open(manifest_out, "w", newline="", encoding="utf-8") as fp:
    writer = csv.DictWriter(fp, fieldnames=["rel_path", "size_bytes", "sha256"])
    writer.writeheader()
    writer.writerows(manifest_rows)

print(f"Wrote SHA-256 manifest to {manifest_out} ({len(manifest_rows)} entries).")

# 2. Move dataset/organized to C:\aura_backup\organized_2026-11-17\
BACKUP_DIR.parent.mkdir(parents=True, exist_ok=True)
if BACKUP_DIR.exists():
    raise RuntimeError(f"Destination {BACKUP_DIR} already exists!")

shutil.move(str(ORG_DIR), str(BACKUP_DIR))
print(f"Moved dataset/organized to {BACKUP_DIR}")

# 3. Update CLEANUP_APPLIED.md
text = f"""
### Relocation of dataset/organized/
- SHA-256 manifest of all {len(manifest_rows)} files written to `dataset/organized_manifest.csv`.
- Folder moved to `{BACKUP_DIR}`.
- **Reverse Command**:
```powershell
Move-Item -Path "{BACKUP_DIR}" -Destination "dataset/organized"
```
"""
with open(ROOT / "CLEANUP_APPLIED.md", "a", encoding="utf-8") as f:
    f.write(text)

print("Updated CLEANUP_APPLIED.md with reverse command.")

