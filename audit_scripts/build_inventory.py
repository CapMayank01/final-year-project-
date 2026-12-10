"""
Step 2: Inventory builder.
Lists every file outside image folders: path, size, last modified, kind.
Flags files over 5 MB.
Computes MD5 and reports identical files.
"""
import os, hashlib, json, time
from datetime import datetime

ROOT = r"E:\desktop1\ml\AuraMachina"
EXCLUDE_DIRS = {".git", ".gradle", "build", "app/build"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".gif", ".ico"}

def classify_kind(rel_path):
    p = rel_path.lower()
    if p.startswith("android_app/") or p.endswith(".kt") or p.endswith(".java") or p.endswith(".xml") or p.endswith(".cpp") or p.endswith(".c") or p.endswith(".h"):
        if "/build/" in p or p.endswith(".apk") or p.endswith(".aab") or p.endswith(".so"):
            return "generated artifact"
        return "Android"
    elif p.startswith("dataset/"):
        if p.endswith(".txt") or p.endswith(".csv") or p.endswith(".json") or p.endswith(".yaml") or p.endswith(".yml"):
            return "data"
        elif p.endswith(".py"):
            return "tooling script"
        elif p.endswith(".zip") or p.endswith(".tar") or p.endswith(".gz") or p.endswith(".pt") or p.endswith(".onnx"):
            return "generated artifact"
        return "data"
    elif p.endswith(".py") or p.endswith(".sh") or p.endswith(".bat") or p.startswith("scripts/") or p.startswith("audit_scripts/"):
        return "tooling script"
    elif p.endswith(".md") or p.endswith(".txt") or p.endswith(".json") or p.endswith(".properties") or p.endswith(".gitignore") or p.endswith(".toml"):
        return "docs-config"
    elif p.endswith(".zip") or p.endswith(".onnx") or p.endswith(".tflite") or p.endswith(".log") or p.endswith(".npy"):
        return "generated artifact"
    return "data"

def file_md5(path):
    h = hashlib.md5()
    try:
        with open(path, "rb") as f:
            while chunk := f.read(65536):
                h.update(chunk)
        return h.hexdigest()
    except Exception as e:
        return None

def run():
    files_list = []
    md5_map = {}
    over_5mb = []

    for root, dirs, files in os.walk(ROOT):
        rel_root = os.path.relpath(root, ROOT).replace("\\", "/")
        if any(part in EXCLUDE_DIRS for part in rel_root.split("/")):
            continue
        
        # Check if this folder is an image folder in dataset or staging
        is_image_dir = False
        parts = rel_root.split("/")
        if "images" in parts or "raw" in parts or "staging" in parts or "staging_synth" in parts:
            is_image_dir = True

        for f in files:
            ext = os.path.splitext(f)[1].lower()
            if is_image_dir and ext in IMAGE_EXTS:
                continue
            if ext in IMAGE_EXTS and any(p in rel_root for p in ["dataset", "temp", "runs"]):
                continue

            full_path = os.path.join(root, f)
            rel_path = os.path.relpath(full_path, ROOT).replace("\\", "/")
            try:
                st = os.stat(full_path)
                size = st.st_size
                mtime = datetime.fromtimestamp(st.st_mtime).isoformat()
            except Exception:
                continue

            kind = classify_kind(rel_path)
            checksum = file_md5(full_path)

            record = {
                "path": rel_path,
                "size_bytes": size,
                "size_mb": round(size / (1024 * 1024), 2),
                "last_modified": mtime,
                "kind": kind,
                "md5": checksum
            }
            files_list.append(record)

            if size > 5 * 1024 * 1024:
                over_5mb.append(record)

            if checksum:
                md5_map.setdefault(checksum, []).append(rel_path)

    duplicates = {h: paths for h, paths in md5_map.items() if len(paths) > 1}

    out_data = {
        "total_files": len(files_list),
        "kinds_count": {},
        "over_5mb": over_5mb,
        "duplicates": duplicates,
        "files": files_list
    }
    for item in files_list:
        out_data["kinds_count"][item["kind"]] = out_data["kinds_count"].get(item["kind"], 0) + 1

    with open(os.path.join(ROOT, "audit_scripts", "inventory.json"), "w", encoding="utf-8") as f:
        json.dump(out_data, f, indent=2)

    print(f"Total non-image files cataloged: {len(files_list)}")
    print(f"Kinds breakdown: {out_data['kinds_count']}")
    print(f"Files > 5 MB: {len(over_5mb)}")
    for o in over_5mb:
        print(f"  - {o['path']}: {o['size_mb']} MB ({o['kind']})")
    print(f"Duplicate hash groups (identical content): {len(duplicates)}")
    for h, paths in list(duplicates.items())[:10]:
        print(f"  Hash {h[:8]}: {len(paths)} copies -> {paths[:3]}")

if __name__ == "__main__":
    run()

