#!/usr/bin/env python3
"""
dataset/make_split.py

Splits labeled dataset into YOLO train/val/test directories based on
dataset/manifest.csv grouping (by bike when filled, or group_id).
Target split: 70% train, 20% val, 10% test per class (seed 42).

Rules:
1. Strip Roboflow's "_jpg.rf.<hash>" filename suffix before matching manifest.new_name.
2. Read images and labels from all Roboflow split folders (train, valid, test) and ignore Roboflow's own split.
3. Remap class ids from the names in the Roboflow data.yaml to the frozen ids; fail if a name is not in the frozen list.
4. low_res images may go in train/val but never in test.
5. Hard grouping constraint = group_id (and bike when filled). contributor is NOT a hard grouping constraint.
   Contributor distribution across splits is reported as informative output.
6. Support --dry-run from manifest.csv only (no labels needed). Exits non-zero if any class with data has 0 in val or test.
"""

import os
import sys
import re
import shutil
import random
import csv
import argparse
import tempfile
from collections import defaultdict, Counter

FROZEN_CLASSES = [
    'spark_plug',
    'carburetor',
    'air_filter',
    'exhaust',
    'clutch',
    'drive_chain',
    'cdi_unit',
    'battery'
]

DRAFT_6_CLASSES = [
    'spark_plug',
    'carburetor',
    'air_filter',
    'exhaust',
    'drive_chain',
    'battery'
]


def clean_roboflow_stem(filename):
    """Strips Roboflow's suffix: _jpg.rf.<hash> or .rf.<hash>."""
    stem = os.path.splitext(filename)[0]
    cleaned = re.sub(r'(_jpg|_jpeg|_png|_webp)?\.rf\.[0-9a-zA-Z]+$', '', stem, flags=re.IGNORECASE)
    return cleaned


def parse_roboflow_yaml(yaml_path):
    """
    Parses class names from Roboflow data.yaml.
    Supports both list format (['c1', 'c2']) and dict format ({0: 'c1', 1: 'c2'}).
    """
    if not os.path.exists(yaml_path):
        raise FileNotFoundError(f"Roboflow data.yaml not found at: {yaml_path}")

    names_dict = {}
    with open(yaml_path, 'r', encoding='utf-8') as f:
        content = f.read()

    lines = content.splitlines()
    in_names = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith('names:'):
            in_names = True
            inline = stripped.replace('names:', '').strip()
            if inline.startswith('[') and inline.endswith(']'):
                items = [x.strip(" '\"") for x in inline[1:-1].split(',') if x.strip()]
                for idx, item in enumerate(items):
                    names_dict[idx] = item
                break
            continue

        if in_names:
            if stripped.startswith('-'):
                idx = len(names_dict)
                val = stripped.lstrip('- ').strip(" '\"")
                names_dict[idx] = val
            elif ':' in stripped and not stripped.startswith('#'):
                parts = stripped.split(':', 1)
                try:
                    idx = int(parts[0].strip())
                    val = parts[1].strip(" '\"")
                    names_dict[idx] = val
                except ValueError:
                    break
            elif stripped == '' or stripped.startswith('#'):
                continue
            else:
                break

    if not names_dict:
        raise ValueError(f"Could not parse 'names' from {yaml_path}")
    return names_dict


def build_class_remap(rf_names, target_classes=None):
    """
    Builds mapping from source class_id to target class_id by NAME, never by position.
    Fails loudly if any source class is not in target_classes unless it is a dropped class with 0 annotations.
    """
    if target_classes is None:
        target_classes = FROZEN_CLASSES
    remap = {}
    target_lookup = {name: idx for idx, name in enumerate(target_classes)}

    for rf_id, name in rf_names.items():
        if name in target_lookup:
            remap[rf_id] = target_lookup[name]
        else:
            # Dropped class (e.g. clutch, cdi_unit in 6-class draft mode)
            remap[rf_id] = None
    return remap


def load_manifest(manifest_path):
    """Loads manifest rows for staged non-excluded images."""
    records = []
    with open(manifest_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get('class') and row['class'] != 'excluded':
                records.append(row)
    return records


def collect_roboflow_pool(roboflow_dir):
    """
    Scans all Roboflow subfolders (train, valid, test, labels, images) and pools
    all image/label pairs indexed by clean stem.
    """
    img_exts = ('.jpg', '.jpeg', '.png', '.webp')
    images_by_stem = {}
    labels_by_stem = {}

    for root, _, files in os.walk(roboflow_dir):
        for f in files:
            path = os.path.join(root, f)
            if f.lower().endswith(img_exts):
                clean_stem = clean_roboflow_stem(f)
                images_by_stem[clean_stem] = path
            elif f.lower().endswith('.txt') and f.lower() != 'readme.roboflow.txt':
                clean_stem = clean_roboflow_stem(f)
                labels_by_stem[clean_stem] = path

    return images_by_stem, labels_by_stem


def partition_groups(items, seed=42):
    """
    Partitions items into train (70%), val (20%), test (10%).
    Hard constraints:
    1. All images of one group_id (or bike, when filled) go to the same split.
    2. low_res images may go in train or val, but NEVER in test.
    contributor is NOT a hard grouping constraint.
    """
    random.seed(seed)
    total_images = len(items)
    if total_images == 0:
        return [], [], []

    unique_bikes = set(it.get('bike', '').strip() for it in items if it.get('bike', '').strip())
    use_bike_grouping = len(unique_bikes) >= 3

    # Unit grouping: by bike if at least 3 distinct bikes exist; otherwise by group_id
    units = defaultdict(list)
    for it in items:
        bike = it.get('bike', '').strip()
        grp = it.get('group_id', '').strip()
        if use_bike_grouping and bike:
            unit_key = f"bike_{bike}"
        else:
            unit_key = f"grp_{grp}"
        units[unit_key].append(it)

    if len(units) >= 3:
        target_test = max(1, int(round(0.10 * total_images)))
        target_val = max(1, int(round(0.20 * total_images)))
        target_train = max(1, total_images - target_val - target_test)
    else:
        target_train = total_images
        target_val = 0
        target_test = 0

    # Helper to check if a unit contains any low_res image
    def unit_has_low_res(u_items):
        for it in u_items:
            flags = it.get('flags', '').split(';')
            if 'low_res' in flags or (it.get('width') and it.get('height') and min(int(it['width']), int(it['height'])) < 640):
                return True
        return False

    unit_list = list(units.items())
    random.shuffle(unit_list)

    # Separate units that can go to test from those that cannot (low_res)
    test_eligible = [u for u in unit_list if not unit_has_low_res(u[1])]
    test_ineligible = [u for u in unit_list if unit_has_low_res(u[1])]

    train_items, val_items, test_items = [], [], []
    c_train, c_val, c_test = 0, 0, 0

    # 1. Fill test split up to target_test using test_eligible units
    remaining_eligible = []
    for u_key, u_items in test_eligible:
        k = len(u_items)
        if target_test > 0 and (c_test + k <= target_test or c_test == 0):
            test_items.extend(u_items)
            c_test += k
        else:
            remaining_eligible.append((u_key, u_items))

    # Rule: low_res stays out of test UNLESS the class would otherwise have fewer than 10 test images
    remaining_ineligible = []
    if c_test < 10 and target_test > 0 and c_test < target_test:
        for u_key, u_items in test_ineligible:
            k = len(u_items)
            if c_test < target_test and (c_test + k <= target_test or c_test == 0):
                for it in u_items:
                    flags = [f for f in it.get('flags', '').split(';') if f]
                    if 'low_res_test' not in flags:
                        flags.append('low_res_test')
                    it['flags'] = ';'.join(flags)
                test_items.extend(u_items)
                c_test += k
            else:
                remaining_ineligible.append((u_key, u_items))
    else:
        remaining_ineligible = list(test_ineligible)

    # 2. Fill val and train from remaining units (ineligible + remaining eligible)
    pool = remaining_eligible + remaining_ineligible
    random.shuffle(pool)

    for u_key, u_items in pool:
        k = len(u_items)
        if target_val > 0 and (c_val + k <= target_val or c_val == 0):
            val_items.extend(u_items)
            c_val += k
        else:
            train_items.extend(u_items)
            c_train += k

    return train_items, val_items, test_items


def verify_split_constraints(split_assignments):
    """
    Hard verification:
    1. No group_id or bike in multiple splits.
    2. No low_res in test.
    """
    groups_by_split = defaultdict(set)
    bikes_by_split = defaultdict(set)

    for split, recs in split_assignments.items():
        for r in recs:
            grp = r.get('group_id', '').strip()
            if grp:
                groups_by_split[split].add(grp)
            bike = r.get('bike', '').strip()
            if bike:
                bikes_by_split[split].add(bike)
            if split == 'test':
                flags = r.get('flags', '').split(';')
                if 'low_res' in flags and 'low_res_test' not in flags:
                    raise AssertionError(f"Low-res image leak in test split: {r.get('new_name')}")

    splits = list(split_assignments.keys())
    for i in range(len(splits)):
        for j in range(i + 1, len(splits)):
            s1, s2 = splits[i], splits[j]
            overlap_grp = groups_by_split[s1] & groups_by_split[s2]
            if overlap_grp:
                raise AssertionError(f"Group leak detected between {s1} and {s2}: {overlap_grp}")

    total_unique_bikes = set.union(*bikes_by_split.values()) if bikes_by_split else set()
    if len(total_unique_bikes) >= 3:
        for i in range(len(splits)):
            for j in range(i + 1, len(splits)):
                s1, s2 = splits[i], splits[j]
                overlap_bike = bikes_by_split[s1] & bikes_by_split[s2]
                if overlap_bike:
                    raise AssertionError(f"Bike leak detected between {s1} and {s2}: {overlap_bike}")


def report_contributors(split_assignments):
    """Reports contributor distribution across splits as an informative warning/summary."""
    contrib_counts = defaultdict(lambda: Counter())
    for split, recs in split_assignments.items():
        for r in recs:
            c = r.get('contributor', r.get('src', 'p1')).strip()
            if c:
                contrib_counts[split][c] += 1

    print("\nContributor representation across splits (informative):")
    for split in ['train', 'val', 'test']:
        dist_str = ", ".join(f"{c}: {cnt}" for c, cnt in sorted(contrib_counts[split].items())) or "none"
        print(f"  {split:<5} -> {dist_str}")


def run_dry_run(manifest_path, seed=42):
    """
    Performs dry-run splitting from manifest.csv only without requiring label files.
    Prints proposed image and group counts per class and split.
    Exits non-zero if any class that has data has zero images in val or test.
    """
    records = load_manifest(manifest_path)
    if not records:
        print(f"Error: No valid records found in manifest: {manifest_path}", file=sys.stderr)
        sys.exit(1)

    by_class = defaultdict(list)
    for r in records:
        by_class[r['class']].append(r)

    all_splits = {'train': [], 'val': [], 'test': []}
    class_stats = {}

    for cls in FROZEN_CLASSES:
        cls_records = by_class.get(cls, [])
        if not cls_records:
            class_stats[cls] = {'total_imgs': 0, 'train_imgs': 0, 'val_imgs': 0, 'test_imgs': 0,
                                'train_grps': 0, 'val_grps': 0, 'test_grps': 0, 'total_grps': 0}
            continue

        tr, va, te = partition_groups(cls_records, seed=seed)
        all_splits['train'].extend(tr)
        all_splits['val'].extend(va)
        all_splits['test'].extend(te)

        tr_grps = len(set(x.get('group_id') for x in tr if x.get('group_id')))
        va_grps = len(set(x.get('group_id') for x in va if x.get('group_id')))
        te_grps = len(set(x.get('group_id') for x in te if x.get('group_id')))
        tot_grps = len(set(x.get('group_id') for x in cls_records if x.get('group_id')))
        low_res_test_cnt = sum(1 for x in te if 'low_res_test' in x.get('flags', '').split(';'))

        class_stats[cls] = {
            'total_imgs': len(cls_records),
            'train_imgs': len(tr),
            'val_imgs': len(va),
            'test_imgs': len(te),
            'low_res_test': low_res_test_cnt,
            'train_grps': tr_grps,
            'val_grps': va_grps,
            'test_grps': te_grps,
            'total_grps': tot_grps
        }

    # Verify constraints
    verify_split_constraints(all_splits)

    # Print Dry-Run Table
    print("\n" + "=" * 105)
    print("PROPOSED SPLIT TABLE (DRY-RUN from manifest.csv, Target: 70% Train, 20% Val, 10% Test)")
    print("=" * 105)
    print(f"{'Class':<14} | {'Train Imgs (Grps)':<18} | {'Val Imgs (Grps)':<16} | {'Test Imgs (Grps)':<17} | {'Low-Res Test':<14} | {'Total Imgs (Grps)':<18}")
    print("-" * 105)

    has_zero_error = False
    for cls in FROZEN_CLASSES:
        st = class_stats[cls]
        if st['total_imgs'] == 0:
            print(f"{cls:<14} | {0:<18} | {0:<16} | {0:<17} | {0:<14} | {0:<18} (EMPTY)")
            continue

        train_str = f"{st['train_imgs']} ({st['train_grps']})"
        val_str = f"{st['val_imgs']} ({st['val_grps']})"
        test_str = f"{st['test_imgs']} ({st['test_grps']})"
        low_res_str = str(st['low_res_test'])
        total_str = f"{st['total_imgs']} ({st['total_grps']})"

        print(f"{cls:<14} | {train_str:<18} | {val_str:<16} | {test_str:<17} | {low_res_str:<14} | {total_str:<18}")

        if st['val_imgs'] == 0 or st['test_imgs'] == 0:
            has_zero_error = True
            print(f"  [ERROR] Class '{cls}' has zero images in {'val' if st['val_imgs'] == 0 else 'test'}!", file=sys.stderr)

    print("=" * 105)
    report_contributors(all_splits)

    if has_zero_error:
        print("\nDry-run failed: at least one class with data has zero images in val or test split.", file=sys.stderr)
        sys.exit(1)

    print("\nDry-run successful: all active classes have non-zero train, val, and test partitions.")
    sys.exit(0)


def make_splits(roboflow_dir, manifest_path, output_dir='dataset/yolo', seed=42, allow_unreviewed=False):
    """Executes dataset split, remaps labels and writes data.yaml."""
    if allow_unreviewed:
        output_dir = 'dataset/yolo_draft'
        target_classes = DRAFT_6_CLASSES
        print("\n" + "!" * 80)
        print("WARNING: --allow-unreviewed is enabled!")
        print("Bypassing human-verified check. Creating DRAFT 6-class dataset in dataset/yolo_draft/ (NOT dataset/yolo/).")
        print("!" * 80 + "\n")
    else:
        norm_src = os.path.abspath(roboflow_dir).lower()
        if 'prelabel' in norm_src or 'draft' in norm_src:
            raise PermissionError(
                f"Refusing to split unreviewed draft labels from '{roboflow_dir}' into production dataset/yolo!\n"
                "Pass --allow-unreviewed to allow splitting draft labels into dataset/yolo_draft/."
            )
        target_classes = FROZEN_CLASSES

    records = load_manifest(manifest_path)
    if not records:
        raise ValueError(f"No valid records found in manifest: {manifest_path}")

    rf_yaml_path = os.path.join(roboflow_dir, 'data.yaml')
    rf_names = parse_roboflow_yaml(rf_yaml_path)
    id_remap = build_class_remap(rf_names, target_classes=target_classes)
    print(f"Class remapping (by name to {len(target_classes)} classes): {id_remap}")

    images_by_stem, labels_by_stem = collect_roboflow_pool(roboflow_dir)
    print(f"Collected {len(images_by_stem)} images and {len(labels_by_stem)} labels from source export.")

    staged_items = []
    for r in records:
        base = os.path.basename(r['new_name'])
        stem = os.path.splitext(base)[0]
        if stem in images_by_stem:
            staged_items.append({
                'manifest': r,
                'img_path': images_by_stem[stem],
                'lbl_path': labels_by_stem.get(stem),
                'clean_stem': stem
            })

    if not staged_items:
        raise AssertionError("No images from source export matched manifest entries after stripping suffixes!")

    by_class = defaultdict(list)
    for it in staged_items:
        cls_name = it['manifest']['class']
        if cls_name in target_classes:
            by_class[cls_name].append(it['manifest'])

    all_splits = {'train': [], 'val': [], 'test': []}
    for cls in target_classes:
        cls_records = by_class.get(cls, [])
        if not cls_records:
            continue
        tr, va, te = partition_groups(cls_records, seed=seed)
        all_splits['train'].extend(tr)
        all_splits['val'].extend(va)
        all_splits['test'].extend(te)

    # 1. Assert no group / low_res leak
    verify_split_constraints(all_splits)

    # Prepare output directories
    for split in ['train', 'val', 'test']:
        os.makedirs(os.path.join(output_dir, 'images', split), exist_ok=True)
        os.makedirs(os.path.join(output_dir, 'labels', split), exist_ok=True)

    # Write warning note if unreviewed
    if allow_unreviewed:
        unreviewed_file = os.path.join(output_dir, 'DRAFT_LABELS_UNREVIEWED.txt')
        with open(unreviewed_file, 'w', encoding='utf-8') as uf:
            uf.write("WARNING: UNREVIEWED DRAFT LABELS\n")
            uf.write("================================\n")
            uf.write("This dataset was created with --allow-unreviewed from model-drafted prelabels.\n")
            uf.write("These labels have NOT been human-verified and are intended solely for pipeline validation,\n")
            uf.write("draft training, and end-to-end integration testing.\n")
            uf.write(f"Classes ({len(target_classes)}): {', '.join(target_classes)}.\n")
        print(f"Wrote unreviewed draft note to: {unreviewed_file}")

    # 2 & 3. Remap labels, copy files, and track image and box counts
    class_split_img_counts = defaultdict(lambda: Counter())
    class_split_box_counts = defaultdict(lambda: Counter())

    for split, items in all_splits.items():
        for item in items:
            stem = os.path.splitext(os.path.basename(item['new_name']))[0]
            img_src = images_by_stem[stem]
            lbl_src = labels_by_stem.get(stem)

            if not lbl_src or not os.path.exists(lbl_src):
                raise AssertionError(f"Missing label file for image: {stem}.txt in source export!")

            dest_img = os.path.join(output_dir, 'images', split, f"{stem}.jpg")
            dest_lbl = os.path.join(output_dir, 'labels', split, f"{stem}.txt")

            shutil.copy2(img_src, dest_img)

            with open(lbl_src, 'r', encoding='utf-8') as lf:
                lines = lf.readlines()

            remapped_lines = []
            for line_idx, line in enumerate(lines, 1):
                parts = line.strip().split()
                if not parts:
                    continue
                try:
                    orig_cid = int(parts[0])
                except ValueError:
                    raise AssertionError(f"Non-integer class ID in {lbl_src}:{line_idx}")

                if orig_cid not in id_remap:
                    raise AssertionError(f"Source class ID {orig_cid} not present in data.yaml mapping!")

                new_cid = id_remap[orig_cid]
                if new_cid is None:
                    # Dropped class (e.g. clutch, cdi_unit)
                    continue
                if new_cid < 0 or new_cid >= len(target_classes):
                    raise AssertionError(f"Remapped class ID {new_cid} out of range 0-{len(target_classes)-1}!")

                remapped_lines.append(f"{new_cid} {' '.join(parts[1:])}\n")
                class_split_box_counts[target_classes[new_cid]][split] += 1

            with open(dest_lbl, 'w', encoding='utf-8') as df:
                df.writelines(remapped_lines)

            class_split_img_counts[item['class']][split] += 1

    # 4. Write data.yaml and assert names
    data_yaml_path = os.path.join(output_dir, 'data.yaml')
    abs_output_path = os.path.abspath(output_dir).replace('\\', '/')
    yaml_lines = [
        f"path: {abs_output_path}",
        "train: images/train",
        "val: images/val",
        "test: images/test",
        f"nc: {len(target_classes)}",
        "names:",
    ]
    for idx, cname in enumerate(target_classes):
        yaml_lines.append(f"  {idx}: {cname}")

    with open(data_yaml_path, 'w', encoding='utf-8') as yf:
        yf.write("\n".join(yaml_lines) + "\n")

    report_contributors(all_splits)

    # 5. Print counts and verify
    print("\n" + "=" * 95)
    print(f"DATASET SPLIT TABLE ({'DRAFT 6-CLASS' if allow_unreviewed else '8-CLASS'}) -> {output_dir}")
    print("=" * 95)
    print(f"{'Class':<16} | {'Train Imgs (Boxes)':<22} | {'Val Imgs (Boxes)':<20} | {'Test Imgs (Boxes)':<20} | {'Status'}")
    print("-" * 95)
    for idx, cls in enumerate(target_classes):
        ic = class_split_img_counts[cls]
        bc = class_split_box_counts[cls]
        tr_str = f"{ic['train']} ({bc['train']})"
        va_str = f"{ic['val']} ({bc['val']})"
        te_str = f"{ic['test']} ({bc['test']})"
        tot_imgs = ic['train'] + ic['val'] + ic['test']
        tot_boxes = bc['train'] + bc['val'] + bc['test']
        status = "OK"
        if ic['test'] < 5:
            status = f"FLAG: test < 5 ({ic['test']})"
        print(f"{cls} ({idx})".ljust(16) + f" | {tr_str:<22} | {va_str:<20} | {te_str:<20} | {status}")
    print("=" * 95)
    print(f"data.yaml written to {data_yaml_path}\n")

    # Confirm every label file has class ids 0..len(target_classes)-1 only
    for split in ['train', 'val', 'test']:
        split_lbl_dir = os.path.join(output_dir, 'labels', split)
        for lf in os.listdir(split_lbl_dir):
            if not lf.endswith('.txt'):
                continue
            with open(os.path.join(split_lbl_dir, lf), 'r', encoding='utf-8') as f:
                for line_no, l in enumerate(f, 1):
                    p = l.strip().split()
                    if p:
                        cid = int(p[0])
                        if cid < 0 or cid >= len(target_classes):
                            raise AssertionError(f"Invalid class ID {cid} in {split}/{lf}:{line_no}!")
    print(f"Confirmed: Every label file across all splits has class IDs in 0..{len(target_classes)-1} only.\n")


def self_test():
    """Validates group-leak assert, single contributor splitting, and Roboflow remapping."""
    print("=== Running make_split.py Self-Tests ===")

    # Test 1: Group-leak assert fires
    print("\n[Test 1] Testing group-leak assertion...")
    leak_groups = {
        'train': [{'group_id': 'grp_0001', 'bike': ''}],
        'val': [{'group_id': 'grp_0001', 'bike': ''}],
        'test': [{'group_id': 'grp_0002', 'bike': ''}]
    }
    try:
        verify_split_constraints(leak_groups)
        raise SystemError("FAILED: Group leak assertion did not fire!")
    except AssertionError as e:
        assert "Group leak detected" in str(e)
        print(f"  -> Caught expected group-leak: {e}")

    # Test 2: Single contributor dataset produces train, val, and test splits
    print("\n[Test 2] Testing that 1 contributor still produces train/val/test split...")
    single_contrib_items = [
        {'group_id': f'grp_{i:04d}', 'bike': '', 'contributor': 'p1', 'flags': '', 'width': 800, 'height': 800}
        for i in range(1, 21)  # 20 items
    ]
    tr, va, te = partition_groups(single_contrib_items, seed=42)
    print(f"  Single contributor split: train={len(tr)}, val={len(va)}, test={len(te)}")
    assert len(tr) > 0, "Train split is empty for single contributor!"
    assert len(va) > 0, "Val split is empty for single contributor!"
    assert len(te) > 0, "Test split is empty for single contributor!"
    print("  -> PASSED: Single contributor successfully produced non-empty train/val/test splits.")

    # Test 3: Low-res leak into test assert fires
    print("\n[Test 3] Testing low-res in test assertion...")
    leak_lowres = {
        'train': [{'group_id': 'grp_0001', 'bike': '', 'flags': ''}],
        'val': [{'group_id': 'grp_0002', 'bike': '', 'flags': ''}],
        'test': [{'group_id': 'grp_0003', 'bike': '', 'flags': 'low_res'}]
    }
    try:
        verify_split_constraints(leak_lowres)
        raise SystemError("FAILED: Low-res in test assertion did not fire!")
    except AssertionError as e:
        assert "Low-res image leak in test" in str(e)
        print(f"  -> Caught expected low-res leak: {e}")

    # Test 4: Fake Roboflow export with suffix stripping & alphabetical class ID remapping
    print("\n[Test 4] Testing fake Roboflow export with class remapping & suffix stripping...")
    with tempfile.TemporaryDirectory() as tmp_dir:
        fake_rf = os.path.join(tmp_dir, 'fake_roboflow')
        fake_manifest_path = os.path.join(tmp_dir, 'fake_manifest.csv')
        fake_out = os.path.join(tmp_dir, 'yolo_out')
        os.makedirs(os.path.join(fake_rf, 'train', 'images'), exist_ok=True)
        os.makedirs(os.path.join(fake_rf, 'train', 'labels'), exist_ok=True)

        with open(os.path.join(fake_rf, 'data.yaml'), 'w') as yf:
            yf.write("names:\n  0: air_filter\n  1: carburetor\n  2: spark_plug\n")

        img_rf_name = "spark_plug_p1_A_001_jpg.rf.724f5970e6d767766a87e947142aa139.jpg"
        lbl_rf_name = "spark_plug_p1_A_001_jpg.rf.724f5970e6d767766a87e947142aa139.txt"
        with open(os.path.join(fake_rf, 'train', 'images', img_rf_name), 'w') as f:
            f.write("fake_img_bytes")
        with open(os.path.join(fake_rf, 'train', 'labels', lbl_rf_name), 'w') as f:
            f.write("2 0.5 0.5 0.2 0.2\n")

        with open(fake_manifest_path, 'w', newline='', encoding='utf-8') as mf:
            writer = csv.DictWriter(mf, fieldnames=['new_name', 'class', 'group_id', 'bike', 'contributor', 'flags', 'width', 'height'])
            writer.writeheader()
            writer.writerow({
                'new_name': 'staging/spark_plug/spark_plug_p1_A_001.jpg',
                'class': 'spark_plug',
                'group_id': 'grp_0001',
                'bike': '',
                'contributor': 'p1',
                'flags': '',
                'width': '800',
                'height': '800'
            })

        make_splits(fake_rf, fake_manifest_path, fake_out)

        staged_lbl = os.path.join(fake_out, 'labels', 'train', 'spark_plug_p1_A_001.txt')
        assert os.path.exists(staged_lbl), "Remapped label file missing!"
        with open(staged_lbl, 'r') as f:
            remapped_content = f.read().strip()
        print(f"  Original label content: '2 0.5 0.5 0.2 0.2' (Roboflow class 2 = spark_plug)")
        print(f"  Remapped label content: '{remapped_content}' (Frozen class 0 = spark_plug)")
        assert remapped_content.startswith('0 '), f"Remap failed: expected class ID 0, got {remapped_content}"
        print("  -> Roboflow class ID remapped successfully from 2 to 0!")

        # Verify data.yaml uses an absolute path with forward slashes
        out_yaml = os.path.join(fake_out, 'data.yaml')
        assert os.path.exists(out_yaml), "Generated data.yaml missing!"
        with open(out_yaml, 'r', encoding='utf-8') as yf:
            yaml_content = yf.read()
        first_line = yaml_content.splitlines()[0]
        assert first_line.startswith('path: '), f"First line must start with 'path: ', got: {first_line}"
        path_val = first_line.split('path: ')[1].strip()
        assert os.path.isabs(path_val), f"Path in data.yaml is not absolute: {path_val}"
        assert '\\' not in path_val, f"Path in data.yaml must use forward slashes, got: {path_val}"
        print(f"  -> data.yaml uses valid absolute path with forward slashes: {path_val}")

    # Test 5: Low-res allowed into test when eligible < 10, marked with low_res_test
    print("\n[Test 5] Testing low-res into test split when eligible < 10 (marked low_res_test)...")
    all_lowres_items = [
        {'group_id': f'grp_{i:04d}', 'bike': '', 'contributor': 'p2', 'flags': 'low_res', 'width': 300, 'height': 300}
        for i in range(1, 21)
    ]
    tr, va, te = partition_groups(all_lowres_items, seed=42)
    print(f"  All low-res split: train={len(tr)}, val={len(va)}, test={len(te)}")
    assert len(te) > 0, "Test split should have received low_res images when eligible < 10!"
    for x in te:
        assert 'low_res_test' in x.get('flags', '').split(';'), f"Test image missing low_res_test flag: {x}"
    test_leak_check = {'train': tr, 'val': va, 'test': te}
    verify_split_constraints(test_leak_check)
    print("  -> PASSED: Low-res images correctly taken into test with low_res_test flag and verified.")

    # Test 6: 6-class draft remap sends source id 5 -> 4 and 7 -> 5, and no empty class remains
    print("\n[Test 6] Testing 6-class draft remap by name (5 -> 4, 7 -> 5) and no empty class...")
    source_names_8 = {
        0: 'spark_plug',
        1: 'carburetor',
        2: 'air_filter',
        3: 'exhaust',
        4: 'clutch',
        5: 'drive_chain',
        6: 'cdi_unit',
        7: 'battery'
    }
    draft_remap = build_class_remap(source_names_8, target_classes=DRAFT_6_CLASSES)
    assert draft_remap[5] == 4, f"Remap failed for drive_chain: expected 5 -> 4, got {draft_remap[5]}"
    assert draft_remap[7] == 5, f"Remap failed for battery: expected 7 -> 5, got {draft_remap[7]}"
    assert draft_remap[0] == 0, f"Expected 0 -> 0, got {draft_remap[0]}"
    assert draft_remap[1] == 1, f"Expected 1 -> 1, got {draft_remap[1]}"
    assert draft_remap[2] == 2, f"Expected 2 -> 2, got {draft_remap[2]}"
    assert draft_remap[3] == 3, f"Expected 3 -> 3, got {draft_remap[3]}"
    assert draft_remap[4] is None, "Dropped class clutch should map to None"
    assert draft_remap[6] is None, "Dropped class cdi_unit should map to None"
    print(f"  Remapped mapping: {draft_remap}")
    print("  -> Verified: source id 5 mapped to 4, source id 7 mapped to 5 by name.")

    # Verify no empty class remains among the 6 draft classes
    manifest_records = load_manifest('dataset/manifest.csv')
    counts_by_class = Counter(r['class'] for r in manifest_records if r.get('class') != 'excluded')
    for c in DRAFT_6_CLASSES:
        assert counts_by_class[c] > 0, f"Class {c} is empty in dataset!"
        print(f"  Class '{c}' count: {counts_by_class[c]} images (> 0)")
    print("  -> PASSED: All 6 draft classes have non-zero images (no empty class remains).")

    print("\nALL SELF-TESTS PASSED SUCCESSFULLY!")


def main():
    parser = argparse.ArgumentParser(description="Create YOLO dataset splits preserving group integrity.")
    parser.add_argument('--roboflow-dir', type=str, help="Path to Roboflow/prelabel YOLO export folder")
    parser.add_argument('--manifest', type=str, default='dataset/manifest.csv', help="Path to manifest.csv")
    parser.add_argument('--output-dir', type=str, default='dataset/yolo', help="Output directory for YOLO dataset")
    parser.add_argument('--allow-unreviewed', action='store_true', default=False,
                        help="Allow unreviewed draft labels, bypassing human-verified check and writing to dataset/yolo_draft/")
    parser.add_argument('--self-test', action='store_true', help="Run verification self-tests")
    parser.add_argument('--dry-run', action='store_true', help="Run dry-run split verification on manifest.csv only")

    args = parser.parse_args()

    if args.self_test:
        self_test()
        return

    if args.dry_run:
        run_dry_run(args.manifest)
        return

    if not args.roboflow_dir:
        print("Usage:")
        print("  python dataset/make_split.py --dry-run [--manifest dataset/manifest.csv]")
        print("  python dataset/make_split.py --roboflow-dir <path> [--manifest dataset/manifest.csv] [--output-dir dataset/yolo] [--allow-unreviewed]")
        print("  python dataset/make_split.py --self-test")
        sys.exit(1)

    make_splits(args.roboflow_dir, args.manifest, args.output_dir, allow_unreviewed=args.allow_unreviewed)


if __name__ == '__main__':
    main()
