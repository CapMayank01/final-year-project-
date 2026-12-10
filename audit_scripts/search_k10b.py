from pathlib import Path

ROOT = Path(r"E:\desktop1\ml\AuraMachina")
TARGET = "k10b"

matches = []
for p in ROOT.rglob("*"):
    parts = p.parts
    if any(x in parts for x in [".git", ".gradle", "build", ".cxx", ".venv", "venv", "_archive"]):
        continue
    if p.is_file():
        try:
            content = p.read_text(encoding="utf-8", errors="ignore")
            if TARGET.lower() in content.lower():
                matches.append(str(p.relative_to(ROOT)))
        except Exception:
            pass

print(f"Target: {TARGET}")
print(f"Matches count: {len(matches)}")
for m in matches:
    print(f"  {m}")

