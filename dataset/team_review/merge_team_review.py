#!/usr/bin/env python3
"""
merge_team_review.py
Merges multi-reviewer CSVs from dataset/team_review/returned/ into a verified YOLO dataset.

Features:
- Conflict detection (differing verdicts or boxes between reviewers -> conflicts.csv, keep neither)
- Strict validation (class IDs 0..6, 0<=coords<=1, w,h>0, OK/FIX boxes check, exclude reason check)
- Writes dataset/yolo_reviewed/ with 6-class and clutch splits and data.yaml files
- Enforces: Never put an excluded or unreviewed image in test
- Flags any class with < 10 test images
- --self-test mode with synthetic reviewers, conflict, excluded, and malformed boxes
"""

import os
import sys
import csv
import shutil
import argparse
import tempfile
from collections import defaultdict

CLASS_NAMES_6 = ['spark_plug', 'carburetor', 'air_filter', 'exhaust', 'drive_chain', 'battery']
CLASS_NAMES_7 = ['spark_plug', 'carburetor', 'air_filter', 'exhaust', 'drive_chain', 'battery', 'clutch']

def parse_args():
    parser = argparse.ArgumentParser(description="Merge team reviews into verified YOLO dataset.")
    parser.add_argument("--team-dir", type=str, default=r"E:\desktop1\ml\AuraMachina\dataset\team_review",
                        help="Path to team_review directory.")
    parser.add_argument("--returned-dir", type=str, default=None,
                        help="Path to returned reviews folder (defaults to <team-dir>/returned).")
    parser.add_argument("--out-dir", type=str, default=r"E:\desktop1\ml\AuraMachina\dataset\yolo_reviewed",
                        help="Path to output verified dataset.")
    parser.add_argument("--self-test", action="store_true", help="Run self-test on a mock review set.")
    return parser.parse_args()

def run_merge(team_dir, returned_dir, out_dir):
    print("=" * 65)
    print("AURA MACHINA - TEAM REVIEW MERGE PIPELINE")
    print("=" * 65)
    print(f"Team Package Dir : {team_dir}")
    print(f"Returned CSVs Dir: {returned_dir}")
    print(f"Output Dataset   : {out_dir}\n")

    index_path = os.path.join(team_dir, "index.csv")
    images_dir = os.path.join(team_dir, "images")
    labels_dir = os.path.join(team_dir, "labels")

    if not os.path.exists(index_path):
        raise FileNotFoundError(f"Missing index.csv in {team_dir}")

    # 1. Load Master Index
    master_index = {}
    with open(index_path, newline='', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            master_index[row['name']] = row
    total_master = len(master_index)
    print(f"Loaded master index: {total_master} images.")

    # 2. Find returned CSVs
    if not os.path.exists(returned_dir):
        os.makedirs(returned_dir, exist_ok=True)

    verdict_files = [f for f in os.listdir(returned_dir) if f.startswith("verdicts_") and f.endswith(".csv")]
    box_files = [f for f in os.listdir(returned_dir) if f.startswith("boxes_") and f.endswith(".csv")]

    print(f"Found {len(verdict_files)} verdict files and {len(box_files)} box files in returned/.")

    # Parse verdicts
    # Map: image_name -> list of {reviewer, split, verdict, reason, note, boxes_before, boxes_after, ...}
    image_verdicts = defaultdict(list)
    reviewer_counts = defaultdict(int)

    suspicious_reviews = []
    suspicious_counts_by_rev = defaultdict(int)

    for vf in verdict_files:
        vp = os.path.join(returned_dir, vf)
        with open(vp, newline='', encoding='utf-8') as f:
            for row in csv.DictReader(f):
                rev = row.get('reviewer', vf)
                row['_source_file'] = vf

                # Check draft label boxes
                stem = os.path.splitext(row['name'])[0]
                draft_path = os.path.join(labels_dir, stem + ".txt")
                draft_box_count = 0
                if os.path.exists(draft_path):
                    with open(draft_path, "r", encoding="utf-8") as dlf:
                        for dline in dlf:
                            if len(dline.strip().split()) == 5:
                                draft_box_count += 1

                boxes_before_reported = int(row.get('boxes_before', 0))
                if boxes_before_reported != draft_box_count:
                    suspicious_reviews.append({
                        'reviewer': rev,
                        'image': row['name'],
                        'boxes_before_reported': boxes_before_reported,
                        'boxes_in_draft': draft_box_count
                    })
                    suspicious_counts_by_rev[rev] += 1
                    row['_is_suspicious'] = True
                else:
                    row['_is_suspicious'] = False

                image_verdicts[row['name']].append(row)
                reviewer_counts[rev] += 1

    # Write suspicious_reviews.csv
    suspicious_csv_path = os.path.join(returned_dir, "suspicious_reviews.csv")
    with open(suspicious_csv_path, "w", newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['reviewer', 'image', 'boxes_before_reported', 'boxes_in_draft'])
        w.writeheader()
        w.writerows(suspicious_reviews)

    if suspicious_reviews:
        print(f"\n--- SUSPICIOUS REVIEWS DETECTED ({len(suspicious_reviews)}) ---")
        for srev, scnt in suspicious_counts_by_rev.items():
            print(f"  Reviewer '{srev}': {scnt} suspicious entries (boxes_before mismatch)")
        print(f"  Logged to: {suspicious_csv_path}")

    # Parse boxes
    # Map: (image_name, reviewer) -> list of {class_id, cx, cy, w, h}
    image_boxes = defaultdict(list)
    validation_errors = []

    for bf in box_files:
        bp = os.path.join(returned_dir, bf)
        # Determine reviewer from filename boxes_<reviewer>.csv
        rev_name = bf[len("boxes_"):-len(".csv")]
        with open(bp, newline='', encoding='utf-8') as f:
            for lno, row in enumerate(csv.DictReader(f), 2):
                name = row['name']
                try:
                    cid = int(row['class_id'])
                    cx = float(row['cx'])
                    cy = float(row['cy'])
                    w = float(row['w'])
                    h = float(row['h'])
                except (ValueError, KeyError) as e:
                    validation_errors.append(f"{bf}:{lno}: Malformed box values for {name}: {e}")
                    continue

                # Validate
                if not (0 <= cid <= 6):
                    validation_errors.append(f"{bf}:{lno}: Invalid class_id {cid} for {name}")
                if not (0.0 <= cx <= 1.0 and 0.0 <= cy <= 1.0 and 0.0 <= w <= 1.0 and 0.0 <= h <= 1.0):
                    validation_errors.append(f"{bf}:{lno}: Coordinates out of 0..1 bounds for {name}: {cx},{cy},{w},{h}")
                if w <= 0.0 or h <= 0.0:
                    validation_errors.append(f"{bf}:{lno}: Non-positive dimension for {name}: w={w}, h={h}")

                image_boxes[(name, rev_name)].append({
                    'class_id': cid, 'cx': cx, 'cy': cy, 'w': w, 'h': h
                })

    # Report Reviewer Stats
    print("\n--- REVIEWER ACTIVITY ---")
    if not reviewer_counts:
        print("  No returned reviews found.")
    for rev, cnt in reviewer_counts.items():
        print(f"  Reviewer '{rev}': {cnt} images reviewed")

    # 3. Conflict Detection & Resolution
    conflicts = []
    resolved_reviews = {}  # name -> {verdict, reason, note, boxes, reviewer(s), provenance}
    
    # Track per-split stats
    split_verdict_counts = defaultdict(lambda: defaultdict(int))

    for name, vlist in image_verdicts.items():
        if len(vlist) == 1:
            # Single review
            r = vlist[0]
            rev = r.get('reviewer', '')
            v = r['verdict'].upper()
            boxes = image_boxes.get((name, rev), [])
            
            # Validation: excluded must have reason
            if v == 'EXCLUDE' and not r.get('reason'):
                validation_errors.append(f"Excluded image {name} by {rev} missing exclusion reason.")

            if v == 'OK' and r.get('_is_suspicious'):
                # Omit auto-applying suspicious OK verdict
                resolved_reviews[name] = {
                    'verdict': 'UNVERIFIED',
                    'reason': 'suspicious_boxes_before_mismatch',
                    'note': r.get('note', ''),
                    'boxes': [],
                    'reviewers': [rev],
                    'boxes_before': int(r.get('boxes_before', 0)),
                    'boxes_after': 0,
                    'provenance': 'unverified'
                }
            else:
                resolved_reviews[name] = {
                    'verdict': v,
                    'reason': r.get('reason', ''),
                    'note': r.get('note', ''),
                    'boxes': boxes,
                    'reviewers': [rev],
                    'boxes_before': int(r.get('boxes_before', len(boxes))),
                    'boxes_after': int(r.get('boxes_after', len(boxes)))
                }
        else:
            # Multiple reviews: check for conflict
            verdicts = {r['verdict'].upper() for r in vlist}
            is_conflict = False
            conflict_reason = ""

            if len(verdicts) > 1:
                is_conflict = True
                conflict_reason = f"Differing verdicts: {verdicts}"
            else:
                # Same verdict; compare boxes if OK/FIX
                v_common = next(iter(verdicts))
                if v_common in ('OK', 'FIX'):
                    first_rev = vlist[0].get('reviewer', '')
                    first_boxes = sorted(image_boxes.get((name, first_rev), []),
                                         key=lambda b: (b['class_id'], b['cx'], b['cy']))
                    for other in vlist[1:]:
                        o_rev = other.get('reviewer', '')
                        o_boxes = sorted(image_boxes.get((name, o_rev), []),
                                         key=lambda b: (b['class_id'], b['cx'], b['cy']))
                        if len(first_boxes) != len(o_boxes):
                            is_conflict = True
                            conflict_reason = f"Differing box count between {first_rev} ({len(first_boxes)}) and {o_rev} ({len(o_boxes)})"
                            break
                        for b1, b2 in zip(first_boxes, o_boxes):
                            if b1['class_id'] != b2['class_id'] or \
                               abs(b1['cx'] - b2['cx']) > 0.005 or \
                               abs(b1['cy'] - b2['cy']) > 0.005 or \
                               abs(b1['w'] - b2['w']) > 0.005 or \
                               abs(b1['h'] - b2['h']) > 0.005:
                                is_conflict = True
                                conflict_reason = f"Box coordinate/class difference between {first_rev} and {o_rev}"
                                break
                        if is_conflict:
                            break

            if is_conflict:
                conflicts.append({
                    'name': name,
                    'reviewers': ";".join(r.get('reviewer', '') for r in vlist),
                    'reason': conflict_reason
                })
            else:
                # Unanimous agreement
                r = vlist[0]
                rev = r.get('reviewer', '')
                v = r['verdict'].upper()
                if v == 'OK' and any(x.get('_is_suspicious') for x in vlist):
                    resolved_reviews[name] = {
                        'verdict': 'UNVERIFIED',
                        'reason': 'suspicious_boxes_before_mismatch',
                        'note': r.get('note', ''),
                        'boxes': [],
                        'reviewers': [x.get('reviewer', '') for x in vlist],
                        'boxes_before': int(r.get('boxes_before', 0)),
                        'boxes_after': 0,
                        'provenance': 'unverified'
                    }
                else:
                    resolved_reviews[name] = {
                        'verdict': v,
                        'reason': r.get('reason', ''),
                        'note': r.get('note', ''),
                        'boxes': image_boxes.get((name, rev), []),
                        'reviewers': [x.get('reviewer', '') for x in vlist],
                        'boxes_before': int(r.get('boxes_before', 0)),
                        'boxes_after': int(r.get('boxes_after', 0))
                    }

    # Write conflicts.csv
    conflicts_csv_path = os.path.join(team_dir, "conflicts.csv")
    with open(conflicts_csv_path, "w", newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=['name', 'reviewers', 'reason'])
        writer.writeheader()
        writer.writerows(conflicts)
    print(f"\nConflicts detected: {len(conflicts)} (written to {conflicts_csv_path})")

    # 4. Reconcile against Master Index
    reviewed_count = len(image_verdicts)
    unreviewed_names = [name for name in master_index if name not in image_verdicts]
    print(f"Coverage: {reviewed_count} / {total_master} images reviewed ({len(unreviewed_names)} never reviewed).")

    # 5. Build Final Dataset Structure
    # Output structure:
    # yolo_reviewed/
    #   images/{train, val, test}
    #   labels/{train, val, test}
    #   clutch/images/{train, val}
    #   clutch/labels/{train, val}
    #   data.yaml (6-class)
    #   clutch_data.yaml (1-class)
    #   reviewed_manifest.csv
    
    for sp in ['train', 'val', 'test']:
        os.makedirs(os.path.join(out_dir, "images", sp), exist_ok=True)
        os.makedirs(os.path.join(out_dir, "labels", sp), exist_ok=True)
    for sp in ['train', 'val']:
        os.makedirs(os.path.join(out_dir, "clutch", "images", sp), exist_ok=True)
        os.makedirs(os.path.join(out_dir, "clutch", "labels", sp), exist_ok=True)

    manifest_rows = []
    class_test_counts = defaultdict(int)
    final_split_class_boxes = defaultdict(lambda: defaultdict(int))

    for name, item in master_index.items():
        orig_split = item['split']
        stem = os.path.splitext(name)[0]
        src_img = os.path.join(images_dir, name)
        src_lbl = os.path.join(labels_dir, stem + ".txt")

        # Conflict check: keep neither
        if any(c['name'] == name for c in conflicts):
            manifest_rows.append({
                'name': name,
                'split': orig_split,
                'provenance': 'conflict',
                'verdict': 'CONFLICT',
                'boxes_count': 0,
                'reviewers': 'conflict'
            })
            continue

        # Check if reviewed
        rev_info = resolved_reviews.get(name)

        if rev_info is None or rev_info.get('provenance') == 'unverified':
            # UNREVIEWED DRAFT or UNVERIFIED (suspicious review)
            # Read draft label
            draft_boxes = []
            if os.path.exists(src_lbl):
                with open(src_lbl, "r", encoding="utf-8") as lf:
                    for line in lf:
                        parts = line.strip().split()
                        if len(parts) == 5:
                            draft_boxes.append(line.strip())

            is_unverified = (rev_info is not None and rev_info.get('provenance') == 'unverified')
            prov = 'unverified' if is_unverified else 'unreviewed_draft'
            verd = 'UNVERIFIED' if is_unverified else 'UNREVIEWED'
            rev_str = ";".join(rev_info['reviewers']) if is_unverified else ''

            # RULE: Never put unreviewed or unverified image in test!
            if orig_split == 'test':
                target_split = 'unreviewed_skipped'
            elif orig_split == 'clutch_set':
                target_split = 'clutch_train'
            else:
                target_split = orig_split

            if target_split in ('train', 'val'):
                dst_img = os.path.join(out_dir, "images", target_split, name)
                dst_lbl = os.path.join(out_dir, "labels", target_split, stem + ".txt")
                if os.path.exists(src_img): shutil.copy2(src_img, dst_img)
                with open(dst_lbl, "w", encoding="utf-8") as out_f:
                    if draft_boxes: out_f.write("\n".join(draft_boxes) + "\n")
                for db in draft_boxes:
                    cid = int(db.split()[0])
                    final_split_class_boxes[target_split][cid] += 1

            split_verdict_counts[orig_split][prov] += 1
            manifest_rows.append({
                'name': name,
                'split': orig_split,
                'provenance': prov,
                'verdict': verd,
                'boxes_count': len(draft_boxes),
                'reviewers': rev_str
            })
            continue

        # REVIEWED IMAGE
        v = rev_info['verdict']
        split_verdict_counts[orig_split][v] += 1
        reviewers_str = ";".join(rev_info['reviewers'])

        if v == 'EXCLUDE':
            # RULE: Never put excluded image in dataset!
            manifest_rows.append({
                'name': name,
                'split': orig_split,
                'provenance': 'excluded',
                'verdict': 'EXCLUDE',
                'boxes_count': 0,
                'reviewers': reviewers_str
            })
            continue

        # OK or FIX
        boxes = rev_info['boxes']
        if v == 'OK' and rev_info['boxes_before'] == len(boxes):
            provenance = 'ok_unchanged'
        else:
            provenance = 'fixed'

        # Determine target split
        if orig_split == 'clutch_set':
            # Clutch set: partition into train/val (e.g. collage2/contact -> train, gallery1 -> val)
            is_val = 'gallery1' in name
            c_sp = 'val' if is_val else 'train'
            dst_img = os.path.join(out_dir, "clutch", "images", c_sp, name)
            dst_lbl = os.path.join(out_dir, "clutch", "labels", c_sp, stem + ".txt")
            if os.path.exists(src_img): shutil.copy2(src_img, dst_img)
            with open(dst_lbl, "w", encoding="utf-8") as out_f:
                for b in boxes:
                    # clutch is class 0 in 1-class detector
                    out_f.write(f"0 {b['cx']:.6f} {b['cy']:.6f} {b['w']:.6f} {b['h']:.6f}\n")
                    final_split_class_boxes[f"clutch_{c_sp}"][6] += 1
        else:
            dst_img = os.path.join(out_dir, "images", orig_split, name)
            dst_lbl = os.path.join(out_dir, "labels", orig_split, stem + ".txt")
            if os.path.exists(src_img): shutil.copy2(src_img, dst_img)
            with open(dst_lbl, "w", encoding="utf-8") as out_f:
                for b in boxes:
                    out_f.write(f"{b['class_id']} {b['cx']:.6f} {b['cy']:.6f} {b['w']:.6f} {b['h']:.6f}\n")
                    final_split_class_boxes[orig_split][b['class_id']] += 1
                    if orig_split == 'test':
                        class_test_counts[b['class_id']] += 1

        manifest_rows.append({
            'name': name,
            'split': orig_split,
            'provenance': provenance,
            'verdict': v,
            'boxes_count': len(boxes),
            'reviewers': reviewers_str
        })

    # Write reviewed_manifest.csv
    manifest_csv_path = os.path.join(out_dir, "reviewed_manifest.csv")
    with open(manifest_csv_path, "w", newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=['name', 'split', 'provenance', 'verdict', 'boxes_count', 'reviewers'])
        writer.writeheader()
        writer.writerows(manifest_rows)
    print(f"Wrote {manifest_csv_path} with {len(manifest_rows)} entries.")

    # Write 6-class data.yaml
    yaml_6_path = os.path.join(out_dir, "data.yaml")
    yaml_6_content = f"""path: {out_dir.replace(os.sep, '/')}
train: images/train
val: images/val
test: images/test
nc: 6
names: {CLASS_NAMES_6}
"""
    with open(yaml_6_path, "w", encoding="utf-8") as f:
        f.write(yaml_6_content)
    print(f"Wrote 6-class {yaml_6_path}")

    # Write 1-class clutch data.yaml
    yaml_clutch_path = os.path.join(out_dir, "clutch_data.yaml")
    yaml_clutch_content = f"""path: {os.path.join(out_dir, 'clutch').replace(os.sep, '/')}
train: images/train
val: images/val
nc: 1
names: ['clutch']
"""
    with open(yaml_clutch_path, "w", encoding="utf-8") as f:
        f.write(yaml_clutch_content)
    print(f"Wrote clutch {yaml_clutch_path}")

    # Print Summary Reports
    print("\n--- PER-SPLIT VERDICT BREAKDOWN ---")
    for sp in sorted(split_verdict_counts.keys()):
        vd = split_verdict_counts[sp]
        print(f"  Split {sp:<12}: OK={vd['OK']}, FIX={vd['FIX']}, EXCLUDE={vd['EXCLUDE']}, UNREVIEWED={vd['unreviewed']}")

    print("\n--- FINAL TEST SET PER-CLASS BOX COUNTS ---")
    flagged_classes = []
    for cid in range(6):
        cname = CLASS_NAMES_6[cid]
        cnt = class_test_counts[cid]
        flag = " [WARNING: < 10 boxes!]" if cnt < 10 else ""
        if cnt < 10:
            flagged_classes.append((cid, cname, cnt))
        print(f"  Class {cid} ({cname:<12}): {cnt} boxes in test{flag}")

    if flagged_classes:
        print("\n  ALERT: The following classes have fewer than 10 test boxes:")
        for cid, cname, cnt in flagged_classes:
            print(f"    - {cname} (ID {cid}): {cnt} boxes")
    else:
        print("\n  All 6 classes have >= 10 test boxes.")

    if validation_errors:
        print("\n--- VALIDATION ERRORS ---")
        for err in validation_errors[:10]:
            print(f"  ERROR: {err}")
        if len(validation_errors) > 10:
            print(f"  ... and {len(validation_errors) - 10} more.")

    print("\nMERGE COMPLETE.")
    print("=" * 65)
    return len(conflicts), len(validation_errors)

def run_self_test():
    print("=" * 65)
    print("RUNNING merge_team_review.py --self-test")
    print("=" * 65)

    with tempfile.TemporaryDirectory() as temp_root:
        mock_team = os.path.join(temp_root, "team_review")
        mock_returned = os.path.join(mock_team, "returned")
        mock_out = os.path.join(temp_root, "yolo_reviewed")

        os.makedirs(os.path.join(mock_team, "images"), exist_ok=True)
        os.makedirs(os.path.join(mock_team, "labels"), exist_ok=True)
        os.makedirs(mock_returned, exist_ok=True)

        # 4 test images in mock index:
        # img1: conflict between rev1 (OK) and rev2 (FIX)
        # img2: excluded by rev1 (cap_only)
        # img3: valid OK by rev1
        # img4: invalid box by rev2 (class_id=99)
        images = [
            {'name': 'img1_conflict.jpg', 'split': 'test'},
            {'name': 'img2_exclude.jpg', 'split': 'test'},
            {'name': 'img3_ok.jpg', 'split': 'test'},
            {'name': 'img4_invalid.jpg', 'split': 'train'},
            {'name': 'img5_corrupt.jpg', 'split': 'train'}
        ]

        # Write index.csv
        with open(os.path.join(mock_team, "index.csv"), "w", newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=['name', 'split', 'tier'])
            writer.writeheader()
            for img in images:
                writer.writerow({'name': img['name'], 'split': img['split'], 'tier': 'manual_check'})
                # dummy image & label
                open(os.path.join(mock_team, "images", img['name']), "wb").close()
                lbl_p = os.path.join(mock_team, "labels", img['name'].replace('.jpg', '.txt'))
                if img['name'] == 'img5_corrupt.jpg':
                    # Draft has 2 boxes!
                    with open(lbl_p, "w", encoding="utf-8") as f_lbl:
                        f_lbl.write("0 0.200000 0.200000 0.100000 0.100000\n1 0.500000 0.500000 0.200000 0.200000\n")
                else:
                    # Valid draft with 1 box
                    with open(lbl_p, "w", encoding="utf-8") as f_lbl:
                        f_lbl.write("0 0.500000 0.500000 0.200000 0.200000\n")

        # Write Reviewer 1 (Alice)
        # img1: OK (1 box)
        # img2: EXCLUDE (reason: cap_only)
        # img3: OK (1 box)
        with open(os.path.join(mock_returned, "verdicts_alice.csv"), "w", newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['name', 'split', 'verdict', 'reason', 'note', 'reviewer', 'boxes_before', 'boxes_after', 'boxes_deleted', 'boxes_added', 'class_changes', 'reviewed_at'])
            w.writerow(['img1_conflict.jpg', 'test', 'OK', '', '', 'alice', '1', '1', '0', '0', '0', '2026-11-09T11:00:00Z'])
            w.writerow(['img2_exclude.jpg', 'test', 'EXCLUDE', 'cap_only', 'boot only', 'alice', '1', '0', '1', '0', '0', '2026-11-09T11:00:00Z'])
            w.writerow(['img3_ok.jpg', 'test', 'OK', '', '', 'alice', '1', '1', '0', '0', '0', '2026-11-09T11:00:00Z'])

        with open(os.path.join(mock_returned, "boxes_alice.csv"), "w", newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['name', 'class_id', 'cx', 'cy', 'w', 'h'])
            w.writerow(['img1_conflict.jpg', '0', '0.500000', '0.500000', '0.200000', '0.200000'])
            w.writerow(['img3_ok.jpg', '1', '0.400000', '0.400000', '0.300000', '0.300000'])

        # Write Reviewer 2 (Bob)
        # img1: FIX (different verdict and box!)
        # img4: OK but invalid class_id 99!
        with open(os.path.join(mock_returned, "verdicts_bob.csv"), "w", newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['name', 'split', 'verdict', 'reason', 'note', 'reviewer', 'boxes_before', 'boxes_after', 'boxes_deleted', 'boxes_added', 'class_changes', 'reviewed_at'])
            w.writerow(['img1_conflict.jpg', 'test', 'FIX', '', 'changed box', 'bob', '1', '2', '0', '1', '0', '2026-11-09T11:00:00Z'])
            w.writerow(['img4_invalid.jpg', 'train', 'OK', '', '', 'bob', '1', '1', '0', '0', '0', '2026-11-09T11:00:00Z'])

        with open(os.path.join(mock_returned, "boxes_bob.csv"), "w", newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['name', 'class_id', 'cx', 'cy', 'w', 'h'])
            w.writerow(['img1_conflict.jpg', '0', '0.600000', '0.600000', '0.250000', '0.250000'])
            w.writerow(['img4_invalid.jpg', '99', '0.500000', '0.500000', '0.200000', '0.200000'])  # Invalid class_id!

        # Write Reviewer 3 (Corrupt Reviewer)
        # img5_corrupt.jpg has 2 draft boxes, but reviewer reports boxes_before = 0!
        with open(os.path.join(mock_returned, "verdicts_corrupt.csv"), "w", newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['name', 'split', 'verdict', 'reason', 'note', 'reviewer', 'boxes_before', 'boxes_after', 'boxes_deleted', 'boxes_added', 'class_changes', 'reviewed_at'])
            w.writerow(['img5_corrupt.jpg', 'train', 'OK', '', '', 'corrupt_rev', '0', '0', '0', '0', '0', '2026-11-09T11:00:00Z'])

        with open(os.path.join(mock_returned, "boxes_corrupt.csv"), "w", newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['name', 'class_id', 'cx', 'cy', 'w', 'h'])

        # Run merge
        n_conflicts, n_errors = run_merge(mock_team, mock_returned, mock_out)

        # Asserts
        assert n_conflicts == 1, f"Expected 1 conflict for img1, got {n_conflicts}"
        print("PASS (Self-Test 1): Exactly 1 conflict caught and logged.")

        assert n_errors >= 1, f"Expected at least 1 validation error for class_id 99, got {n_errors}"
        print("PASS (Self-Test 2): Malformed box (class_id 99) caught and reported.")

        # Check conflicts.csv contents
        with open(os.path.join(mock_team, "conflicts.csv"), newline='', encoding='utf-8') as f:
            c_rows = list(csv.DictReader(f))
        assert len(c_rows) == 1 and c_rows[0]['name'] == 'img1_conflict.jpg'
        print("PASS (Self-Test 3): conflicts.csv correctly lists img1_conflict.jpg.")

        # Check reviewed_manifest.csv
        with open(os.path.join(mock_out, "reviewed_manifest.csv"), newline='', encoding='utf-8') as f:
            m_rows = {r['name']: r for r in csv.DictReader(f)}
        assert m_rows['img2_exclude.jpg']['provenance'] == 'excluded'
        assert m_rows['img1_conflict.jpg']['provenance'] == 'conflict'
        assert m_rows['img3_ok.jpg']['provenance'] == 'ok_unchanged'
        print("PASS (Self-Test 4): reviewed_manifest.csv correctly tracks provenance (excluded, conflict, ok_unchanged).")

        # Verify img2_exclude.jpg and img1_conflict.jpg NEVER placed in test images
        test_images_out = os.listdir(os.path.join(mock_out, "images", "test"))
        assert 'img2_exclude.jpg' not in test_images_out
        assert 'img1_conflict.jpg' not in test_images_out
        assert 'img3_ok.jpg' in test_images_out
        print("PASS (Self-Test 5): Neither excluded nor conflicted images placed in final test split.")

        # Check suspicious_reviews.csv
        susp_csv = os.path.join(mock_returned, "suspicious_reviews.csv")
        assert os.path.exists(susp_csv), f"Missing {susp_csv}"
        with open(susp_csv, newline='', encoding='utf-8') as f:
            s_rows = list(csv.DictReader(f))
        assert len(s_rows) >= 1, "Expected at least 1 suspicious review"
        corrupt_entry = next((r for r in s_rows if r['image'] == 'img5_corrupt.jpg'), None)
        assert corrupt_entry is not None, "img5_corrupt.jpg not found in suspicious_reviews.csv"
        assert corrupt_entry['reviewer'] == 'corrupt_rev'
        assert corrupt_entry['boxes_before_reported'] == '0'
        assert corrupt_entry['boxes_in_draft'] == '2'
        print("PASS (Self-Test 6): suspicious_reviews.csv generated and contains img5_corrupt.jpg with 0 reported vs 2 in draft.")

        # Check reviewed_manifest.csv
        assert m_rows['img5_corrupt.jpg']['provenance'] == 'unverified', f"Expected unverified, got {m_rows['img5_corrupt.jpg']['provenance']}"
        print("PASS (Self-Test 7): img5_corrupt.jpg flagged as unverified in reviewed_manifest.csv.")

        # Verify draft label with 2 boxes retained
        corrupt_lbl_out = os.path.join(mock_out, "labels", "train", "img5_corrupt.txt")
        assert os.path.exists(corrupt_lbl_out), "Missing retained label in train"
        with open(corrupt_lbl_out, "r", encoding="utf-8") as f:
            retained_boxes = [l.strip() for l in f if l.strip()]
        assert len(retained_boxes) == 2, f"Expected 2 draft boxes retained, got {len(retained_boxes)}"
        print("PASS (Self-Test 8): Draft label with 2 boxes retained for img5_corrupt.jpg.")

    print("\nALL SELF-TEST CHECKS PASSED.")
    print("=" * 65)

if __name__ == "__main__":
    args = parse_args()
    if args.self_test:
        run_self_test()
    else:
        ret_dir = args.returned_dir or os.path.join(args.team_dir, "returned")
        run_merge(args.team_dir, ret_dir, args.out_dir)

