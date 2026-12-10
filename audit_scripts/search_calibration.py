import os
from pathlib import Path

ROOT = Path(r"E:\desktop1\ml\AuraMachina")
TARGET = "calibration_image_sample_data_20x128x128x3_float32.npy"

matches = []
for p in ROOT.rglob("*"):
    # skip .git, .gradle, build, .venv, venv
    parts = p.parts
    if any(x in parts for x in [".git", ".gradle", "build", ".venv", "venv", ".cxx"]):
        continue
    if p.is_file() and p.suffix in [".py", ".kt", ".kts", ".xml", ".json", ".md", ".txt"]:
        try:
            content = p.read_text(encoding="utf-8", errors="ignore")
            if TARGET in content:
                matches.append(str(p.relative_to(ROOT)))
        except Exception:
            pass

print(f"Target: {TARGET}")
print(f"Matches found: {len(matches)}")
for m in matches:
    print(f"  {m}")

