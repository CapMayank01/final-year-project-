import os
from pathlib import Path

ROOT = Path(r"E:\desktop1\ml\AuraMachina")
ORG_DIR = ROOT / "dataset" / "organized"

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".gif", ".tiff"}

non_images = []
for p in ORG_DIR.rglob("*"):
    if p.is_file() and p.suffix.lower() not in IMAGE_EXTS:
        rel = str(p.relative_to(ROOT)).replace("\\", "/")
        size = p.stat().st_size
        # read first 3 lines
        try:
            content = p.read_text(encoding="utf-8", errors="ignore")
            first3 = content.splitlines()[:3]
        except Exception as e:
            first3 = [f"Error reading: {e}"]
        non_images.append((rel, size, first3))

print(f"Total non-image files in dataset/organized/: {len(non_images)}")
for rel, size, lines in sorted(non_images):
    print(f"\nPath: {rel} ({size} bytes)")
    for idx, l in enumerate(lines):
        print(f"  Line {idx+1}: {l[:100]}")

