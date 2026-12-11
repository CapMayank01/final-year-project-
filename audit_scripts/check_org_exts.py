from pathlib import Path
from collections import Counter

ROOT = Path(r"E:\desktop1\ml\AuraMachina")
ORG_DIR = ROOT / "dataset" / "organized"

files = list(ORG_DIR.rglob("*"))
files = [f for f in files if f.is_file()]

exts = Counter(f.suffix.lower() for f in files)
print(f"Total files: {len(files)}")
print(f"Extensions breakdown: {exts}")

# Check the 7 duplicate hash files
import hashlib
md5_map = {}
for f in files:
    h = hashlib.md5(f.read_bytes()).hexdigest()
    md5_map.setdefault(h, []).append(f)

dups = {h: flist for h, flist in md5_map.items() if len(flist) > 1}
print(f"Duplicate hash groups: {len(dups)}")
for h, flist in dups.items():
    print(f"  Hash {h[:8]} ({len(flist)} copies):")
    for fl in flist:
        print(f"    - {fl.relative_to(ROOT)}")

