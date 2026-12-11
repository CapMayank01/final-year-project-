import os
from pathlib import Path

ROOT = Path(r"E:\desktop1\ml\AuraMachina")
search_dirs = [ROOT / "android_app", ROOT / "model_prep", ROOT / "dataset" / "pipeline", ROOT / "docs"]

matches = []
for d in search_dirs:
    for p in d.rglob("*"):
        if any(x in p.parts for x in [".gradle", "build", ".cxx"]):
            continue
        if p.is_file() and p.suffix in [".kt", ".kts", ".xml", ".json", ".md", ".txt", ".py"]:
            try:
                content = p.read_text(encoding="utf-8", errors="ignore")
                if "k10b" in content.lower():
                    matches.append(str(p.relative_to(ROOT)))
            except Exception:
                pass

print(f"Matches for 'k10b': {len(matches)}")
for m in matches:
    print(f"  {m}")

