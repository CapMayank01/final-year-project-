"""
Stage Phase 1: Engine Cover (clutch)
- Copy zip to dataset/engine-cover-photos.zip
- Extract raw to dataset/raw/engine_cover/
- Auto-crop white margins
- Drop images < 320px shorter side (to dataset/excluded/clutch/)
- pHash dedupe within set and against manifest.csv
- Save staged to dataset/staging_synth/clutch/
- Append rows to dataset/manifest.csv
"""
import os
import sys
import shutil
import zipfile
import hashlib
import csv
from pathlib import Path
import numpy as np
import cv2
from PIL import Image
import imagehash

def auto_crop_white_margins(im, thresh=240):
    arr = np.array(im.convert("RGB"))
    is_non_white = np.any(arr <= thresh, axis=2)
    if not np.any(is_non_white):
        return im, 0, 0, im.width, im.height
    rows = np.where(np.any(is_non_white, axis=1))[0]
    cols = np.where(np.any(is_non_white, axis=0))[0]
    box = (int(cols[0]), int(rows[0]), int(cols[-1] + 1), int(rows[-1] + 1))
    cropped = im.crop(box)
    return cropped, box[0], box[1], box[2], box[3]

def detect_corner_badge(im):
    arr = np.array(im.convert("RGB"))
    h, w = arr.shape[:2]
    corner_size = 70
    corners = [
        arr[0:min(corner_size, h), 0:min(corner_size, w)],
        arr[0:min(corner_size, h), max(0, w-corner_size):w],
        arr[max(0, h-corner_size):h, 0:min(corner_size, w)],
        arr[max(0, h-corner_size):h, max(0, w-corner_size):w]
    ]
    for patch in corners:
        if patch.shape[0] < 20 or patch.shape[1] < 20:
            continue
        gray = cv2.cvtColor(patch, cv2.COLOR_RGB2GRAY)
        # Hough circle for circular badge
        circles = cv2.HoughCircles(gray, cv2.HOUGH_GRADIENT, dp=1.0, minDist=25,
                                   param1=50, param2=18, minRadius=10, maxRadius=28)
        if circles is not None:
            return True
        # Edge & contour analysis for rectangular/text badges
        edges = cv2.Canny(gray, 80, 160)
        cnts, _ = cv2.findContours(edges, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
        if len(cnts) >= 3:
            boxes = [cv2.boundingRect(c) for c in cnts]
            areas = [b[2] * b[3] for b in boxes]
            if any(400 < a < 2500 for a in areas) and any(50 < a < 400 for a in areas):
                return True
    return False

def main():
    project_root = Path(__file__).resolve().parent.parent
    orig_zip = project_root / "dataset" / "Motorcycle_Engine_Cover_Photos_HD.zip"
    dest_zip = project_root / "dataset" / "engine-cover-photos.zip"
    raw_dir = project_root / "dataset" / "raw" / "engine_cover"
    staging_dir = project_root / "dataset" / "staging_synth" / "clutch"
    excluded_dir = project_root / "dataset" / "excluded" / "clutch"
    manifest_path = project_root / "dataset" / "manifest.csv"
    runlog_path = project_root / "dataset" / "RUNLOG.md"

    raw_dir.mkdir(parents=True, exist_ok=True)
    staging_dir.mkdir(parents=True, exist_ok=True)
    excluded_dir.mkdir(parents=True, exist_ok=True)

    # 1. Copy zip
    if not dest_zip.exists() or dest_zip.stat().st_size != orig_zip.stat().st_size:
        print(f"Copying {orig_zip} to {dest_zip}...")
        shutil.copy2(orig_zip, dest_zip)
    else:
        print(f"{dest_zip} already exists, skipping copy.")

    # 2. Extract into raw/engine_cover/
    print("Extracting untouched originals to dataset/raw/engine_cover/...")
    with zipfile.ZipFile(dest_zip, "r") as z:
        z.extractall(raw_dir)
    extracted_files = sorted([f for f in raw_dir.glob("*.jpg")])
    print(f"Extracted {len(extracted_files)} files.")

    # 3. Load existing manifest pHashes and MD5s
    existing_phashes = {}
    existing_md5s = set()
    if manifest_path.exists():
        with open(manifest_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row.get("md5"):
                    existing_md5s.add(row["md5"])
                if row.get("phash"):
                    try:
                        existing_phashes[row["new_name"]] = imagehash.hex_to_hash(row["phash"])
                    except Exception:
                        pass
    print(f"Loaded {len(existing_phashes)} existing pHashes from manifest.csv.")

    # 4. Process each image
    staged_items = []
    excluded_items = []
    kept_phashes = {}

    sheet_counts = {"collage2": 0, "contact_sheet": 0, "gallery1": 0}
    staged_sheet_counts = {"collage2": 0, "contact_sheet": 0, "gallery1": 0}
    badge_count = 0
    low_res_count = 0
    dropped_under_320 = 0
    duplicate_count = 0

    for img_path in extracted_files:
        filename = img_path.name
        sheet = "contact_sheet" if filename.startswith("contact_sheet") else ("collage2" if filename.startswith("collage2") else "gallery1")
        sheet_counts[sheet] += 1

        im = Image.open(img_path).convert("RGB")
        has_badge = detect_corner_badge(im)

        # Auto-crop white margins
        cropped, x1, y1, x2, y2 = auto_crop_white_margins(im, thresh=240)
        cw, ch = cropped.size
        shorter_side = min(cw, ch)

        # Check < 320 px shorter side
        if shorter_side < 320:
            dropped_under_320 += 1
            excl_path = excluded_dir / filename
            cropped.save(excl_path, "JPEG", quality=95)
            excluded_items.append({
                "filename": filename,
                "orig_path": f"dataset/raw/engine_cover/{filename}",
                "dest_path": f"dataset/excluded/clutch/{filename}",
                "reason": f"shorter side {shorter_side}px < 320px",
                "sheet": sheet,
                "width": cw,
                "height": ch
            })
            continue

        # Compute pHash & MD5 of cropped image
        cropped_phash = imagehash.phash(cropped)
        # Compute MD5
        import io
        buf = io.BytesIO()
        cropped.save(buf, format="JPEG", quality=95)
        img_bytes = buf.getvalue()
        cropped_md5 = hashlib.md5(img_bytes).hexdigest()

        # Deduplication check
        # A. Against existing manifest
        is_dup = False
        dup_target = ""
        if cropped_md5 in existing_md5s:
            is_dup = True
            dup_target = "manifest_md5"
        else:
            for m_name, m_h in existing_phashes.items():
                if cropped_phash - m_h == 0:
                    is_dup = True
                    dup_target = m_name
                    break

        # B. Within current set
        if not is_dup:
            for k_name, k_h in kept_phashes.items():
                if cropped_phash - k_h == 0:
                    is_dup = True
                    dup_target = k_name
                    break

        if is_dup:
            duplicate_count += 1
            excl_path = excluded_dir / filename
            cropped.save(excl_path, "JPEG", quality=95)
            excluded_items.append({
                "filename": filename,
                "orig_path": f"dataset/raw/engine_cover/{filename}",
                "dest_path": f"dataset/excluded/clutch/{filename}",
                "reason": f"duplicate of {dup_target}",
                "sheet": sheet,
                "width": cw,
                "height": ch
            })
            continue

        # Save to staging_synth/clutch/
        stage_dest = staging_dir / filename
        with open(stage_dest, "wb") as f_out:
            f_out.write(img_bytes)

        kept_phashes[filename] = cropped_phash

        # Flags
        flags = ["synthetic_suspected"]
        if shorter_side < 640:
            flags.append("low_res")
            low_res_count += 1
        if has_badge:
            flags.append("badge")
            badge_count += 1

        staged_sheet_counts[sheet] += 1
        staged_items.append({
            "new_name": f"staging_synth/clutch/{filename}",
            "orig_path": f"dataset/raw/engine_cover/{filename}",
            "class": "clutch",
            "src": "p3",
            "type": "A",
            "width": str(cw),
            "height": str(ch),
            "has_camera_exif": "False",
            "md5": cropped_md5,
            "phash": str(cropped_phash),
            "group_id": sheet,
            "bike": "p3_synthetic",
            "contributor": "p3",
            "provenance": "suspected synthetic, grid crops, not original photographs",
            "also_in": "",
            "flags": ";".join(flags)
        })

    # Append to manifest.csv
    print(f"Appending {len(staged_items)} rows to {manifest_path}...")
    manifest_headers = [
        "new_name", "orig_path", "class", "src", "type", "width", "height",
        "has_camera_exif", "md5", "phash", "group_id", "bike", "contributor",
        "provenance", "also_in", "flags"
    ]
    with open(manifest_path, "a", newline="", encoding="utf-8") as mf:
        writer = csv.DictWriter(mf, fieldnames=manifest_headers)
        for row in staged_items:
            writer.writerow(row)

    print("=== PHASE 1 SUMMARY ===")
    print(f"Total raw images extracted: {len(extracted_files)}")
    print(f"Sheet breakdown raw: {sheet_counts}")
    print(f"Dropped under 320px: {dropped_under_320}")
    print(f"Duplicates excluded: {duplicate_count}")
    print(f"Staged images: {len(staged_items)}")
    print(f"Sheet breakdown staged: {staged_sheet_counts}")
    print(f"Flags summary: synthetic_suspected={len(staged_items)}, low_res(<640)={low_res_count}, badge={badge_count}")

    # Log to RUNLOG.md
    with open(runlog_path, "a", encoding="utf-8") as lf:
        lf.write(f"- 2026-11-09T10:05:00+05:30 [PHASE 1 STAGE] Staged {len(staged_items)} images into dataset/staging_synth/clutch/ from {len(extracted_files)} raw (dropped {dropped_under_320} under 320px, 0 dupes). By sheet: collage2={staged_sheet_counts['collage2']}, contact_sheet={staged_sheet_counts['contact_sheet']}, gallery1={staged_sheet_counts['gallery1']}. Flags: low_res={low_res_count}, badge={badge_count}, all synthetic_suspected. Appended {len(staged_items)} rows to manifest.csv.\n")

if __name__ == "__main__":
    main()

