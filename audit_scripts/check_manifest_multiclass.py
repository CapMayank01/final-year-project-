import csv
from pathlib import Path
from collections import defaultdict

ROOT = Path(r"E:\desktop1\ml\AuraMachina")

manifest_csv = ROOT / "dataset" / "manifest.csv"
index_csv = ROOT / "dataset" / "team_review" / "index.csv"

with open(manifest_csv, "r", encoding="utf-8") as f:
    manifest_rows = list(csv.DictReader(f))

with open(index_csv, "r", encoding="utf-8") as f:
    index_rows = list(csv.DictReader(f))

# In manifest.csv:
# 1. group_id under more than one class
# 2. md5 under more than one class
# 3. row with flag 'multi_class'
# Let's check 'class' column
gid_to_classes = defaultdict(set)
gid_to_rows = defaultdict(list)
md5_to_classes = defaultdict(set)
md5_to_rows = defaultdict(list)
flag_multiclass_rows = []

for r in manifest_rows:
    c = r["class"]
    gid = r["group_id"]
    m = r["md5"]
    flags = r["flags"]
    name = r["new_name"]
    
    if gid:
        gid_to_classes[gid].add(c)
        gid_to_rows[gid].append((name, c))
    if m:
        md5_to_classes[m].add(c)
        md5_to_rows[m].append((name, c))
    if "multi_class" in flags:
        flag_multiclass_rows.append((name, c, flags))

cross_class_gids = {gid: classes for gid, classes in gid_to_classes.items() if len(classes) > 1}
cross_class_md5s = {m: classes for m, classes in md5_to_classes.items() if len(classes) > 1}

print("=== MANIFEST.CSV ANALYSIS ===")
print(f"Total rows: {len(manifest_rows)}")
print(f"group_ids appearing under >1 class: {len(cross_class_gids)}")
for gid, classes in sorted(cross_class_gids.items()):
    items = gid_to_rows[gid]
    print(f"  group_id {gid} (classes: {', '.join(sorted(classes))}):")
    for name, c in items:
        print(f"    - {name} ({c})")

print(f"\nmd5 appearing under >1 class: {len(cross_class_md5s)}")
for m, classes in sorted(cross_class_md5s.items()):
    items = md5_to_rows[m]
    print(f"  md5 {m[:8]} (classes: {', '.join(sorted(classes))}):")
    for name, c in items:
        print(f"    - {name} ({c})")

print(f"\nRows with flag 'multi_class': {len(flag_multiclass_rows)}")
for name, c, fl in flag_multiclass_rows:
    print(f"  - {name} (class: {c}, flags: {fl})")

# Collect all filenames from cross-class group_id / md5 in manifest:
manifest_cross_class_files = set()
for gid, classes in cross_class_gids.items():
    for name, c in gid_to_rows[gid]:
        manifest_cross_class_files.add(name)
for m, classes in cross_class_md5s.items():
    for name, c in md5_to_rows[m]:
        manifest_cross_class_files.add(name)

manifest_flag_files = {name for name, c, fl in flag_multiclass_rows}

print(f"\nManifest files with cross-class group_id/md5: {len(manifest_cross_class_files)}")
print(f"Manifest files with flag 'multi_class': {len(manifest_flag_files)}")
print(f"Are cross-class group_id/md5 files and multi_class flag files identical? {manifest_cross_class_files == manifest_flag_files}")

# Now index.csv:
# index.csv has name, split, class_folder...
# Let's map name to manifest row
name_to_manifest = {r["new_name"]: r for r in manifest_rows}

# In index.csv, check class_folder for images sharing md5 or group_id
index_names = {r["name"] for r in index_rows}
index_gid_classes = defaultdict(set)
index_gid_rows = defaultdict(list)
index_md5_classes = defaultdict(set)
index_md5_rows = defaultdict(list)

for r in index_rows:
    name = r["name"]
    cf = r["class_folder"]
    mr = name_to_manifest.get(name)
    if mr:
        gid = mr["group_id"]
        m = mr["md5"]
        if gid:
            index_gid_classes[gid].add(cf)
            index_gid_rows[gid].append((name, cf))
        if m:
            index_md5_classes[m].add(cf)
            index_md5_rows[m].append((name, cf))

idx_cross_gid = {gid: c for gid, c in index_gid_classes.items() if len(c) > 1}
idx_cross_md5 = {m: c for m, c in index_md5_classes.items() if len(c) > 1}

print("\n=== INDEX.CSV ANALYSIS ===")
print(f"Total rows in index.csv: {len(index_rows)}")
print(f"index.csv group_ids under >1 class_folder: {len(idx_cross_gid)}")
for gid, classes in sorted(idx_cross_gid.items()):
    items = index_gid_rows[gid]
    print(f"  group_id {gid} (classes: {', '.join(sorted(classes))}):")
    for name, c in items:
        print(f"    - {name} ({c})")

print(f"index.csv md5 under >1 class_folder: {len(idx_cross_md5)}")
for m, classes in sorted(idx_cross_md5.items()):
    items = index_md5_rows[m]
    print(f"  md5 {m[:8]} (classes: {', '.join(sorted(classes))}):")
    for name, c in items:
        print(f"    - {name} ({c})")

index_cross_files = set()
for gid in idx_cross_gid:
    for name, c in index_gid_rows[gid]:
        index_cross_files.add(name)
for m in idx_cross_md5:
    for name, c in index_md5_rows[m]:
        index_cross_files.add(name)

print(f"\nIndex files with cross-class group_id/md5: {len(index_cross_files)}")