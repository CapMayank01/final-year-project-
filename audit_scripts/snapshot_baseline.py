"""
Calculates MD5 for all files in the repository to establish the immutability baseline.
Excludes: .git/, audit_scripts/, AUDIT*.md, CLEANUP_PLAN.md, dataset/RUNLOG.md, and temp scratch files.
"""
import os, hashlib, json

ROOT = r"E:\desktop1\ml\AuraMachina"
EXCLUDE_DIRS = {".git", "audit_scripts", ".gradle", "build", "app/build"}
EXCLUDE_FILES = {"AUDIT_PLAN.md", "AUDIT.md", "CLEANUP_PLAN.md", "RUNLOG.md"}

def file_md5(path):
    h = hashlib.md5()
    try:
        with open(path, "rb") as f:
            while chunk := f.read(65536):
                h.update(chunk)
        return h.hexdigest()
    except Exception as e:
        return f"ERR:{e}"

def generate_manifest():
    manifest = {}
    for root, dirs, files in os.walk(ROOT):
        # filter dirs
        rel_root = os.path.relpath(root, ROOT).replace("\\", "/")
        if any(part in EXCLUDE_DIRS for part in rel_root.split("/")):
            continue
        for f in sorted(files):
            if f in EXCLUDE_FILES:
                continue
            full_path = os.path.join(root, f)
            rel_path = os.path.relpath(full_path, ROOT).replace("\\", "/")
            if rel_path.startswith("audit_scripts/") or rel_path in EXCLUDE_FILES:
                continue
            manifest[rel_path] = file_md5(full_path)
    return manifest

if __name__ == "__main__":
    m = generate_manifest()
    out_file = os.path.join(ROOT, "audit_scripts", "initial_manifest.json")
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(m, f, indent=2)
    print(f"Recorded initial manifest: {len(m)} files.")

