"""Filters inventory to exclude venv, .venv, .cxx, .idea and reports exact project files."""
import json, os

INVENTORY = r"E:\desktop1\ml\AuraMachina\audit_scripts\inventory.json"
IGNORED_PREFIXES = (".venv/", "venv/", "android_app/app/.cxx/", ".idea/", "build/", ".gradle/")

with open(INVENTORY, "r", encoding="utf-8") as f:
    data = json.load(f)

proj_files = []
over_5mb = []
md5_map = {}

for item in data["files"]:
    p = item["path"].replace("\\", "/")
    if any(p.startswith(ig) for ig in IGNORED_PREFIXES):
        continue
    proj_files.append(item)
    if item["size_bytes"] > 5 * 1024 * 1024:
        over_5mb.append(item)
    if item["md5"]:
        md5_map.setdefault(item["md5"], []).append(p)

duplicates = {h: paths for h, paths in md5_map.items() if len(paths) > 1}

kinds_breakdown = {}
for item in proj_files:
    kinds_breakdown[item["kind"]] = kinds_breakdown.get(item["kind"], 0) + 1

print(f"Project files (excluding local venvs/build caches): {len(proj_files)}")
print("Kinds breakdown:")
for k, c in sorted(kinds_breakdown.items()):
    print(f"  {k}: {c}")

print(f"\nFiles > 5 MB ({len(over_5mb)} files):")
for o in sorted(over_5mb, key=lambda x: -x["size_bytes"]):
    print(f"  {o['size_mb']:>8.2f} MB | {o['kind']:<18} | {o['path']}")

print(f"\nDuplicate content groups ({len(duplicates)} groups):")
for h, paths in sorted(duplicates.items(), key=lambda x: -len(x[1])):
    print(f"  Hash {h[:8]} ({len(paths)} files):")
    for p in paths:
        print(f"    - {p}")

summary = {
    "total_project_files": len(proj_files),
    "kinds_breakdown": kinds_breakdown,
    "over_5mb": over_5mb,
    "duplicates": duplicates,
    "project_files": proj_files
}

with open(r"E:\desktop1\ml\AuraMachina\audit_scripts\project_inventory.json", "w", encoding="utf-8") as f:
    json.dump(summary, f, indent=2)

