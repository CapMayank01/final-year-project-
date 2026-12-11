# audit_scripts/patch_merge.py
from pathlib import Path

merge_py = Path(r"dataset/team_review/merge_team_review.py")
content = merge_py.read_text(encoding="utf-8")

# 1. Update verdict reading to check draft labels and record suspicious reviews
old_verdict_block = """    for vf in verdict_files:
        vp = os.path.join(returned_dir, vf)
        with open(vp, newline='', encoding='utf-8') as f:
            for row in csv.DictReader(f):
                rev = row.get('reviewer', vf)
                row['_source_file'] = vf
                image_verdicts[row['name']].append(row)
                reviewer_counts[rev] += 1"""

new_verdict_block = """    suspicious_reviews = []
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
        print(f"\\n--- SUSPICIOUS REVIEWS DETECTED ({len(suspicious_reviews)}) ---")
        for srev, scnt in suspicious_counts_by_rev.items():
            print(f"  Reviewer '{srev}': {scnt} suspicious entries (boxes_before mismatch)")
        print(f"  Logged to: {suspicious_csv_path}")"""

assert old_verdict_block in content, "old_verdict_block not found in merge_team_review.py"
content = content.replace(old_verdict_block, new_verdict_block, 1)

# 2. Update conflict/resolution loop to omit auto-applying OK if suspicious
old_resolution_block = """            resolved_reviews[name] = {
                'verdict': v,
                'reason': r.get('reason', ''),
                'note': r.get('note', ''),
                'boxes': boxes,
                'reviewers': [rev],
                'boxes_before': int(r.get('boxes_before', len(boxes))),
                'boxes_after': int(r.get('boxes_after', len(boxes)))
            }"""

new_resolution_block = """            if v == 'OK' and r.get('_is_suspicious'):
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
                }"""

assert old_resolution_block in content, "old_resolution_block not found"
content = content.replace(old_resolution_block, new_resolution_block, 1)

# 3. Update multi-review resolution for suspicious OK
old_multi_block = """            else:
                # Unanimous agreement
                r = vlist[0]
                rev = r.get('reviewer', '')
                v = r['verdict'].upper()
                resolved_reviews[name] = {
                    'verdict': v,
                    'reason': r.get('reason', ''),
                    'note': r.get('note', ''),
                    'boxes': image_boxes.get((name, rev), []),
                    'reviewers': [r.get('reviewer', '') for r in vlist],
                    'boxes_before': int(r.get('boxes_before', 0)),
                    'boxes_after': int(r.get('boxes_after', 0))
                }"""

new_multi_block = """            else:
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
                    }"""

assert old_multi_block in content, "old_multi_block not found"
content = content.replace(old_multi_block, new_multi_block, 1)

# 4. Update dataset build step to handle unverified (suspicious) images
old_dataset_build_block = """        # Check if reviewed
        rev_info = resolved_reviews.get(name)

        if rev_info is None:
            # UNREVIEWED DRAFT
            # Read draft label
            draft_boxes = []
            if os.path.exists(src_lbl):
                with open(src_lbl, "r", encoding="utf-8") as lf:
                    for line in lf:
                        parts = line.strip().split()
                        if len(parts) == 5:
                            draft_boxes.append(line.strip())

            # RULE: Never put unreviewed image in test!
            if orig_split == 'test':
                # Skip from test split, record in manifest as unreviewed_draft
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
                    if draft_boxes: out_f.write("\\n".join(draft_boxes) + "\\n")
                for db in draft_boxes:
                    cid = int(db.split()[0])
                    final_split_class_boxes[target_split][cid] += 1

            split_verdict_counts[orig_split]['unreviewed'] += 1
            manifest_rows.append({
                'name': name,
                'split': orig_split,
                'provenance': 'unreviewed_draft',
                'verdict': 'UNREVIEWED',
                'boxes_count': len(draft_boxes),
                'reviewers': ''
            })
            continue"""

new_dataset_build_block = """        # Check if reviewed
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
                    if draft_boxes: out_f.write("\\n".join(draft_boxes) + "\\n")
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
            continue"""

assert old_dataset_build_block in content, "old_dataset_build_block not found"
content = content.replace(old_dataset_build_block, new_dataset_build_block, 1)

# 5. Update run_self_test to test suspicious reviewer
old_selftest_images = """        images = [
            {'name': 'img1_conflict.jpg', 'split': 'test'},
            {'name': 'img2_exclude.jpg', 'split': 'test'},
            {'name': 'img3_ok.jpg', 'split': 'test'},
            {'name': 'img4_invalid.jpg', 'split': 'train'}
        ]"""

new_selftest_images = """        images = [
            {'name': 'img1_conflict.jpg', 'split': 'test'},
            {'name': 'img2_exclude.jpg', 'split': 'test'},
            {'name': 'img3_ok.jpg', 'split': 'test'},
            {'name': 'img4_invalid.jpg', 'split': 'train'},
            {'name': 'img5_corrupt.jpg', 'split': 'train'}
        ]"""

assert old_selftest_images in content, "old_selftest_images not found"
content = content.replace(old_selftest_images, new_selftest_images, 1)

old_selftest_labels = """                open(os.path.join(mock_team, "labels", img['name'].replace('.jpg', '.txt')), "w").close()"""
new_selftest_labels = """                lbl_p = os.path.join(mock_team, "labels", img['name'].replace('.jpg', '.txt'))
                if img['name'] == 'img5_corrupt.jpg':
                    # Draft has 2 boxes!
                    with open(lbl_p, "w", encoding="utf-8") as f_lbl:
                        f_lbl.write("0 0.200000 0.200000 0.100000 0.100000\\n1 0.500000 0.500000 0.200000 0.200000\\n")
                else:
                    open(lbl_p, "w").close()"""

assert old_selftest_labels in content, "old_selftest_labels not found"
content = content.replace(old_selftest_labels, new_selftest_labels, 1)

old_bob_block = """        with open(os.path.join(mock_returned, "boxes_bob.csv"), "w", newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['name', 'class_id', 'cx', 'cy', 'w', 'h'])
            w.writerow(['img1_conflict.jpg', '0', '0.600000', '0.600000', '0.250000', '0.250000'])
            w.writerow(['img4_invalid.jpg', '99', '0.500000', '0.500000', '0.200000', '0.200000'])  # Invalid class_id!"""

new_bob_block = """        with open(os.path.join(mock_returned, "boxes_bob.csv"), "w", newline='', encoding='utf-8') as f:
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
            w.writerow(['name', 'class_id', 'cx', 'cy', 'w', 'h'])"""

assert old_bob_block in content, "old_bob_block not found"
content = content.replace(old_bob_block, new_bob_block, 1)

old_assert_end = """        print("PASS (Self-Test 5): Neither excluded nor conflicted images placed in final test split.")"""

new_assert_end = """        print("PASS (Self-Test 5): Neither excluded nor conflicted images placed in final test split.")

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
        print("PASS (Self-Test 8): Draft label with 2 boxes retained for img5_corrupt.jpg.")"""

assert old_assert_end in content, "old_assert_end not found"
content = content.replace(old_assert_end, new_assert_end, 1)

merge_py.write_text(content, encoding="utf-8")
print(f"Patched {merge_py} successfully. Total length: {len(content)}")
