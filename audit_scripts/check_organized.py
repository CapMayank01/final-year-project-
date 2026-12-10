import os
import hashlib
from pathlib import Path

ROOT = Path(r"E:\desktop1\ml\AuraMachina")
ORG_DIR = ROOT / "dataset" / "organized"
STAGING_DIR = ROOT / "dataset" / "staging"
RAW_DIR = ROOT / "dataset" / "raw"

def get_dir_stats(d):
    if not d.exists():
        return 0, 0, {}
    files_map = {}
    total_size = 0
    for root, dirs, files in os.walk(d):
        for f in files:
            fp = os.path.join(root, f)
            size = os.path.getsize(fp)
            total_size += size
            # md5
            h = hashlib.md5()
            with open(fp, "rb") as cf:
                while chunk := cf.read(65536):
                    h.update(chunk)
            rel = os.path.relpath(fp, d).replace("\\", "/")
            files_map[rel] = (h.hexdigest(), size)
    return len(files_map), total_size, files_map

print(f"Checking dataset/organized/...")
org_count, org_size, org_map = get_dir_stats(ORG_DIR)
print(f"dataset/organized/: {org_count} files, {org_size / 1024 / 1024:.2f} MB ({org_size} bytes)")

print(f"Checking dataset/staging/...")
stg_count, stg_size, stg_map = get_dir_stats(STAGING_DIR)
print(f"dataset/staging/: {stg_count} files, {stg_size / 1024 / 1024:.2f} MB ({stg_size} bytes)")

print(f"Checking dataset/raw/...")
raw_count, raw_size, raw_map = get_dir_stats(RAW_DIR)
print(f"dataset/raw/: {raw_count} files, {raw_size / 1024 / 1024:.2f} MB ({raw_size} bytes)")

# Compare organized with staging and raw
org_hashes = {h for h, s in org_map.values()}
stg_hashes = {h for h, s in stg_map.values()}
raw_hashes = {h for h, s in raw_map.values()}

in_staging = org_hashes.intersection(stg_hashes)
in_raw = org_hashes.intersection(raw_hashes)

print("\n--- Comparison Results ---")
print(f"Organized unique hashes: {len(org_hashes)}")
print(f"Organized hashes matching in staging: {len(in_staging)} / {len(org_hashes)}")
print(f"Organized hashes matching in raw: {len(in_raw)} / {len(org_hashes)}")

# Check exact structure match
is_identical_staging = (org_map == stg_map)
is_identical_raw = (org_map == raw_map)
print(f"Exact identical to dataset/staging: {is_identical_staging}")
print(f"Exact identical to dataset/raw: {is_identical_raw}")

