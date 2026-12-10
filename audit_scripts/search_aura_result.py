from pathlib import Path

ROOT = Path(r"E:\desktop1\ml\AuraMachina")
TARGET = "AuraResult"
EXTS = {".kt", ".java", ".xml", ".kts", ".pro"}

matches = []
for p in ROOT.rglob("*"):
    parts = p.parts
    if any(x in parts for x in [".git", ".gradle", "build", ".cxx", ".venv", "venv", "_archive", "audit_scripts"]):
        continue
    if p.is_file() and p.suffix.lower() in EXTS:
        try:
            lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
            for idx, line in enumerate(lines):
                if TARGET in line:
                    matches.append((str(p.relative_to(ROOT)), idx + 1, line.strip()))
        except Exception:
            pass

print(f"Target: {TARGET}")
print(f"Matches count: {len(matches)}")
for m in matches:
    print(f"  {m[0]}:{m[1]} -> {m[2]}")

