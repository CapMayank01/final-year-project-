"""Analyzes non-empty duplicate files in the project."""
import json

with open(r"E:\desktop1\ml\AuraMachina\audit_scripts\project_inventory.json", "r", encoding="utf-8") as f:
    data = json.load(f)

EMPTY_HASH = "d41d8cd98f00b204e9800998ecf8427e"
dups = data["duplicates"]

print(f"Total duplicate groups: {len(dups)}")
non_empty_dups = {h: paths for h, paths in dups.items() if h != EMPTY_HASH}
print(f"Non-empty duplicate groups: {len(non_empty_dups)}")

for h, paths in sorted(non_empty_dups.items(), key=lambda x: -len(x[1])):
    print(f"\nHash: {h} ({len(paths)} files):")
    for p in paths[:10]:
        print(f"  - {p}")
    if len(paths) > 10:
        print(f"  ... and {len(paths) - 10} more")

