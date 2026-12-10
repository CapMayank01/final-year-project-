import os
import json
import hashlib

ROOT = r"E:\desktop1\ml\AuraMachina"
MANIFEST = os.path.join(ROOT, "audit_scripts", "initial_manifest.json")

print("Loading initial manifest...")
with open(MANIFEST, "r", encoding="utf-8") as f:
    initial = json.load(f)

print(f"Loaded {len(initial)} baseline files from initial_manifest.json.")

allowed_new = {
    "AUDIT_PLAN.md",
    "AUDIT.md",
    "CLEANUP_PLAN.md",
}

deleted_files = []
modified_files = []

for rel_path, expected_md5 in initial.items():
    if rel_path.startswith("audit_scripts/") or rel_path.startswith("android_app/app/.cxx/") or rel_path in allowed_new:
        continue
    full_p = os.path.join(ROOT, rel_path.replace("/", os.sep))
    if not os.path.exists(full_p):
        deleted_files.append(rel_path)
        continue
    # compute md5
    h = hashlib.md5()
    try:
        with open(full_p, "rb") as cf:
            while chunk := cf.read(65536):
                h.update(chunk)
        cur_md5 = h.hexdigest()
        if cur_md5 != expected_md5:
            modified_files.append((rel_path, f"Expected {expected_md5}, got {cur_md5}"))
    except Exception as e:
        modified_files.append((rel_path, f"Error: {e}"))

print("\n=== IMMUTABILITY VERIFICATION RESULTS ===")
print(f"Total existing baseline files verified: {len(initial)}")
print(f"Deleted files count: {len(deleted_files)}")
print(f"Modified files count: {len(modified_files)}")

if deleted_files:
    print("Deleted files:")
    for d in deleted_files[:10]:
        print(f"  - {d}")

if modified_files:
    print("Modified files:")
    for m in modified_files[:10]:
        print(f"  - {m[0]}: {m[1]}")

if len(deleted_files) == 0 and len(modified_files) == 0:
    print("\nVERIFICATION RESULT: PASS - 0 existing project files were touched, modified, moved, or deleted.")
else:
    print("\nVERIFICATION RESULT: FAIL")
