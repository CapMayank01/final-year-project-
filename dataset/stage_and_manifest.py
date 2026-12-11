import os
import sys
import shutil
import hashlib
import csv
import zipfile
from collections import defaultdict, Counter
from PIL import Image, ImageOps, ImageDraw
import imagehash
import networkx as nx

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

CLASS_MAP_P1 = {
    'sparkplug': 'spark_plug',
    'carburetor': 'carburetor',
    'airfilterbox': 'air_filter'
}

CLASS_MAP_P2 = {
    'Battery': 'battery',
    'Chain & Sprocket': 'drive_chain',
    'Exhaust pipe': 'exhaust'
}

RAW_BASE = 'dataset/raw'
STAGING_BASE = 'dataset/staging'
EXCLUDED_BASE = 'dataset/excluded'
MANIFEST_PATH = 'dataset/manifest.csv'
PREVIEW_PATH = 'dataset/groups_preview.jpg'
PROVENANCE_TEXT = "friend-collected, sent via chat app; camera EXIF likely stripped; not independently verified"


def get_camera_exif(im):
    try:
        exif = im.getexif()
        if exif:
            make = exif.get(271) or exif.get(0x010F)
            model = exif.get(272) or exif.get(0x0110)
            if (make and str(make).strip()) or (model and str(model).strip()):
                return True
        if hasattr(im, '_getexif') and im._getexif():
            raw_exif = im._getexif()
            if raw_exif:
                make = raw_exif.get(271)
                model = raw_exif.get(272)
                if (make and str(make).strip()) or (model and str(model).strip()):
                    return True
    except Exception:
        pass
    return False


def inspect_and_validate_p2_zip(zip_path):
    """
    Inspects person 2 zip and checks structure:
    Expected subfolders under top-level folder:
    - 'Battery' -> 'battery'
    - 'Chain & Sprocket' -> 'drive_chain'
    - 'Exhaust pipe' -> 'exhaust'
    Returns:
      valid (bool)
      subfolders_counts (dict): {folder_name: count}
      error_msg (str or None)
    """
    if not os.path.exists(zip_path):
        return False, {}, f"Zip file does not exist: {zip_path}"

    EXPECTED_NORMALIZED = {
        'battery': 'Battery',
        'chain & sprocket': 'Chain & Sprocket',
        'exhaust pipe': 'Exhaust pipe'
    }

    subfolders = defaultdict(int)

    with zipfile.ZipFile(zip_path, 'r') as z:
        for member in z.namelist():
            norm = member.replace('\\', '/').strip('/')
            if not norm:
                continue
            parts = norm.split('/')
            if len(parts) >= 2 and parts[0].lower().startswith('person'):
                folder = parts[1]
                if not member.endswith('/'):
                    subfolders[folder] += 1
                elif folder not in subfolders:
                    subfolders[folder] = 0
            elif len(parts) >= 1 and parts[0].lower() in EXPECTED_NORMALIZED:
                folder = parts[0]
                if not member.endswith('/'):
                    subfolders[folder] += 1
                elif folder not in subfolders:
                    subfolders[folder] = 0
            else:
                folder = parts[0]
                if not member.endswith('/'):
                    subfolders[folder] += 1
                elif folder not in subfolders:
                    subfolders[folder] = 0

    found_norm = {k.lower(): k for k in subfolders.keys()}
    missing = [EXPECTED_NORMALIZED[exp] for exp in sorted(EXPECTED_NORMALIZED.keys()) if exp not in found_norm]
    unexpected = [k for k in subfolders.keys() if k.lower() not in EXPECTED_NORMALIZED]

    errors = []
    if missing:
        errors.append(f"Missing expected folder(s): {missing}")
    if unexpected:
        errors.append(f"Unexpected folder(s) found: {unexpected}")

    if errors:
        return False, dict(subfolders), "; ".join(errors)

    return True, dict(subfolders), None


def check_and_extract_p2(zip_path=None):
    """
    Finds person 2 zip (defaulting to dataset/person2-photos.zip).
    Validates subfolder structure:
      Must have 'Battery', 'Chain & Sprocket', 'Exhaust pipe'.
      If missing or unexpected folders exist: stages nothing and reports.
    If valid:
      Extracts to dataset/raw/person2-photos/ without overwriting.
    Returns:
      (is_valid, subfolders_info)
    """
    if not zip_path:
        candidate_paths = [
            os.path.join('dataset', 'person2-photos.zip'),
            os.path.join('.', 'person2-photos.zip')
        ]
        for cp in candidate_paths:
            if os.path.exists(cp):
                zip_path = cp
                break

    if not zip_path:
        search_dirs = ['dataset', '.']
        for d in search_dirs:
            if not os.path.exists(d):
                continue
            for fname in os.listdir(d):
                if fname.lower().endswith('.zip') and fname.lower().startswith('person') and 'person1' not in fname.lower():
                    zip_path = os.path.join(d, fname)
                    break
            if zip_path:
                break

    p2_raw_dir = os.path.join(RAW_BASE, 'person2-photos')

    if not zip_path or not os.path.exists(zip_path):
        print(f"\nNotice: Person 2 archive ('dataset/person2-photos.zip') not found on disk.")
        subfolders_info = {}
        if os.path.exists(p2_raw_dir):
            for root, dirs, files in os.walk(p2_raw_dir):
                rel = os.path.relpath(root, p2_raw_dir)
                if rel != '.':
                    img_cnt = sum(1 for f in files if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')))
                    subfolders_info[rel] = img_cnt
        return False, subfolders_info

    print(f"\nFound Person 2 archive: {zip_path}")
    is_valid, subfolders_counts, error_msg = inspect_and_validate_p2_zip(zip_path)

    print("Person 2 subfolders and file counts in archive:")
    for s_name, s_count in sorted(subfolders_counts.items()):
        print(f"  '{s_name}': {s_count} files")

    if not is_valid:
        print(f"\n[ABORT PERSON 2 STAGING] Archive validation failed: {error_msg}")
        print("RULE ENFORCED: Staging NOTHING from Person 2 archive due to structure mismatch.")
        return False, subfolders_counts

    print(f"\nValidation passed! Extracting Person 2 archive into {p2_raw_dir}...")
    os.makedirs(p2_raw_dir, exist_ok=True)
    with zipfile.ZipFile(zip_path, 'r') as z:
        for member in z.namelist():
            target_path = os.path.join(p2_raw_dir, member)
            if not os.path.exists(target_path):
                z.extract(member, p2_raw_dir)
    print(f"Extracted Person 2 archive successfully into {p2_raw_dir}")
    return True, subfolders_counts


def test_p2_mock():
    """
    Tests the Person 2 code path with a mock zip copying real structure:
    'person 2 photos/Battery/'
    'person 2 photos/Chain & Sprocket/'
    'person 2 photos/Exhaust pipe/'
    Also tests missing expected folder and unexpected folder failure cases.
    """
    import tempfile
    print("\n=== Testing Person 2 Code Path with Mock Zips ===")
    tmp_dir = tempfile.mkdtemp()
    try:
        dummy_im = Image.new('RGB', (800, 600), color=(100, 150, 200))
        dummy_img_path = os.path.join(tmp_dir, 'dummy.jpg')
        dummy_im.save(dummy_img_path, 'JPEG')
        with open(dummy_img_path, 'rb') as f:
            dummy_bytes = f.read()

        # 1. Valid Mock Zip with spaces and ampersand in folder names
        mock_valid_zip = os.path.join(tmp_dir, 'mock_person2_valid.zip')
        with zipfile.ZipFile(mock_valid_zip, 'w') as z:
            z.writestr("person 2 photos/Battery/p2_loose_battery_001.jpg", dummy_bytes)
            z.writestr("person 2 photos/Battery/p2_in context_battery_002.jpg", dummy_bytes)
            z.writestr("person 2 photos/Chain & Sprocket/p2_bike_chain_001.jpg", dummy_bytes)
            z.writestr("person 2 photos/Exhaust pipe/p2_pipe_unknown_001.jpg", dummy_bytes)

        print("\n[Mock Test 1] Testing valid structure: 'Battery/', 'Chain & Sprocket/', 'Exhaust pipe/'...")
        valid, counts, err = inspect_and_validate_p2_zip(mock_valid_zip)
        print(f"  Validation result: valid={valid}, counts={counts}, error={err}")
        assert valid is True, f"Expected mock valid zip to pass validation, got error: {err}"
        assert 'Battery' in counts and counts['Battery'] == 2
        assert 'Chain & Sprocket' in counts and counts['Chain & Sprocket'] == 1
        assert 'Exhaust pipe' in counts and counts['Exhaust pipe'] == 1
        print("  -> PASSED: Valid structure correctly recognized with spaces and ampersand.")

        # Test candidate mapping
        mock_raw_dir = os.path.join(tmp_dir, 'raw_test')
        with zipfile.ZipFile(mock_valid_zip, 'r') as z:
            z.extractall(mock_raw_dir)

        parsed_cands = []
        for root, dirs, files in os.walk(mock_raw_dir):
            rel = os.path.relpath(root, mock_raw_dir)
            if rel == '.':
                continue
            matched_cls = None
            for key, val in CLASS_MAP_P2.items():
                if key.lower() == os.path.basename(rel).lower():
                    matched_cls = val
                    break
            if not matched_cls:
                continue
            for f in sorted(files):
                f_lower = f.lower()
                img_type = 'A' if 'loose' in f_lower else ('B' if ('in context' in f_lower or 'bike' in f_lower) else 'U')
                parsed_cands.append((matched_cls, img_type, f))

        print(f"  Parsed mock candidates: {parsed_cands}")
        assert ('battery', 'A', 'p2_loose_battery_001.jpg') in parsed_cands
        assert ('battery', 'B', 'p2_in context_battery_002.jpg') in parsed_cands
        assert ('drive_chain', 'B', 'p2_bike_chain_001.jpg') in parsed_cands
        assert ('exhaust', 'U', 'p2_pipe_unknown_001.jpg') in parsed_cands
        print("  -> PASSED: Class mapping and Type A/B/U parsing verified.")

        # 2. Missing expected folder test
        print("\n[Mock Test 2] Testing missing expected folder ('Exhaust pipe' missing)...")
        mock_missing_zip = os.path.join(tmp_dir, 'mock_person2_missing.zip')
        with zipfile.ZipFile(mock_missing_zip, 'w') as z:
            z.writestr("person 2 photos/Battery/p2_battery_001.jpg", dummy_bytes)
            z.writestr("person 2 photos/Chain & Sprocket/p2_chain_001.jpg", dummy_bytes)

        valid, counts, err = inspect_and_validate_p2_zip(mock_missing_zip)
        print(f"  Validation result: valid={valid}, counts={counts}, error={err}")
        assert valid is False, "Expected missing folder zip to fail validation!"
        assert "Missing expected folder(s)" in err and "Exhaust pipe" in err
        print("  -> PASSED: Missing folder successfully caught; staging aborted.")

        # 3. Unexpected folder test
        print("\n[Mock Test 3] Testing unexpected folder ('Carburetor_extra/' added)...")
        mock_unexpected_zip = os.path.join(tmp_dir, 'mock_person2_unexpected.zip')
        with zipfile.ZipFile(mock_unexpected_zip, 'w') as z:
            z.writestr("person 2 photos/Battery/p2_battery_001.jpg", dummy_bytes)
            z.writestr("person 2 photos/Chain & Sprocket/p2_chain_001.jpg", dummy_bytes)
            z.writestr("person 2 photos/Exhaust pipe/p2_exhaust_001.jpg", dummy_bytes)
            z.writestr("person 2 photos/Carburetor_extra/p2_carb_001.jpg", dummy_bytes)

        valid, counts, err = inspect_and_validate_p2_zip(mock_unexpected_zip)
        print(f"  Validation result: valid={valid}, counts={counts}, error={err}")
        assert valid is False, "Expected unexpected folder zip to fail validation!"
        assert "Unexpected folder(s) found" in err and "Carburetor_extra" in err
        print("  -> PASSED: Unexpected folder successfully caught; staging aborted.")

        print("\nALL PERSON 2 MOCK TESTS PASSED SUCCESSFULLY!\n")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main():
    os.makedirs(STAGING_BASE, exist_ok=True)
    os.makedirs(EXCLUDED_BASE, exist_ok=True)

    # 1. Check and extract Person 2 if zip exists
    p2_is_valid, p2_subfolders = check_and_extract_p2()

    # 2. Collect raw candidates
    p1_dir = os.path.join(RAW_BASE, 'person1-photos')
    p2_dir = os.path.join(RAW_BASE, 'person2-photos')
    ks_dir = os.path.join(RAW_BASE, 'kick_start_lever_raw', 'images Kick Start Lever')

    raw_candidates = []
    excluded_records = []

    # Process person1-photos
    if os.path.exists(p1_dir):
        for folder_name in sorted(os.listdir(p1_dir)):
            folder_path = os.path.join(p1_dir, folder_name)
            if not os.path.isdir(folder_path):
                continue

            if folder_name == 'airfilter':
                excl_dest_dir = os.path.join(EXCLUDED_BASE, 'loose_filter_element')
                os.makedirs(excl_dest_dir, exist_ok=True)
                for f in sorted(os.listdir(folder_path)):
                    if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
                        src_path = os.path.join(folder_path, f)
                        dst_path = os.path.join(excl_dest_dir, f)
                        if not os.path.exists(dst_path):
                            shutil.copy2(src_path, dst_path)
                        excluded_records.append({
                            'new_name': f'excluded/loose_filter_element/{f}',
                            'orig_path': src_path.replace('\\', '/'),
                            'reason': 'loose element photos'
                        })
                continue

            target_class = CLASS_MAP_P1.get(folder_name)
            if not target_class:
                print(f"Unknown folder in person1-photos: {folder_name} (skipped)")
                continue

            for f in sorted(os.listdir(folder_path)):
                if not f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
                    continue
                file_path = os.path.join(folder_path, f)
                with open(file_path, 'rb') as fp:
                    file_md5 = hashlib.md5(fp.read()).hexdigest()

                f_lower = f.lower()
                if 'loose' in f_lower:
                    img_type = 'A'
                elif 'bike' in f_lower:
                    img_type = 'B'
                else:
                    img_type = 'U'

                raw_candidates.append({
                    'class': target_class,
                    'src': 'p1',
                    'contributor': 'p1',
                    'bike': '',
                    'provenance': PROVENANCE_TEXT,
                    'type': img_type,
                    'orig_path': file_path.replace('\\', '/'),
                    'orig_filename': f,
                    'raw_md5': file_md5
                })

    # Process person2-photos if present
    unmapped_p2_folders = []
    if os.path.exists(p2_dir) and p2_is_valid:
        for root, dirs, files in os.walk(p2_dir):
            rel = os.path.relpath(root, p2_dir)
            if rel == '.':
                continue
            # Check if this folder matches any mapped class
            matched_cls = None
            for key, val in CLASS_MAP_P2.items():
                if key.lower() == os.path.basename(rel).lower():
                    matched_cls = val
                    break

            if not matched_cls:
                unmapped_p2_folders.append((rel, len(files)))
                continue

            for f in sorted(files):
                if not f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
                    continue
                file_path = os.path.join(root, f)
                with open(file_path, 'rb') as fp:
                    file_md5 = hashlib.md5(fp.read()).hexdigest()

                f_lower = f.lower()
                if 'loose' in f_lower:
                    img_type = 'A'
                elif 'in context' in f_lower or 'in_context' in f_lower or 'bike' in f_lower:
                    img_type = 'B'
                else:
                    img_type = 'U'

                raw_candidates.append({
                    'class': matched_cls,
                    'src': 'p2',
                    'contributor': 'p2',
                    'bike': 'p2_bike',
                    'provenance': "mixed: web and phone, forwarded via WhatsApp (recompressed)",
                    'type': img_type,
                    'orig_path': file_path.replace('\\', '/'),
                    'orig_filename': f,
                    'raw_md5': file_md5
                })

    if unmapped_p2_folders:
        print("\nNotice: Unmapped Person 2 subfolders (not staged):")
        for u_dir, u_cnt in unmapped_p2_folders:
            print(f"  {u_dir}: {u_cnt} files")

    # Process Kick Start Lever (Excluded: web images, not one of the 8 classes)
    if os.path.exists(ks_dir):
        excl_dest_dir = os.path.join(EXCLUDED_BASE, 'not_in_8_classes')
        os.makedirs(excl_dest_dir, exist_ok=True)
        idx = 1
        for f in sorted(os.listdir(ks_dir)):
            if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
                src_path = os.path.join(ks_dir, f)
                ext = os.path.splitext(f)[1].lower()
                dst_name = f'kick_start_lever_{idx:03d}{ext}'
                dst_path = os.path.join(excl_dest_dir, dst_name)
                if not os.path.exists(dst_path):
                    shutil.copy2(src_path, dst_path)
                excluded_records.append({
                    'new_name': f'excluded/not_in_8_classes/{dst_name}',
                    'orig_path': src_path.replace('\\', '/'),
                    'reason': 'web images, not one of the 8 classes'
                })
                idx += 1

    # 3. MD5 Exact duplicate check across ALL classes
    class_priority = {cls: idx for idx, cls in enumerate(FROZEN_CLASSES)}
    md5_groups = defaultdict(list)
    for cand in raw_candidates:
        md5_groups[cand['raw_md5']].append(cand)

    # 4. Re-runnable staging logic:
    # First, read existing staged files if manifest exists to preserve numbering
    existing_staged_by_md5 = {}
    highest_seq = defaultdict(int)

    if os.path.exists(MANIFEST_PATH):
        with open(MANIFEST_PATH, 'r', encoding='utf-8') as mf:
            reader = csv.DictReader(mf)
            for r in reader:
                if r.get('class') and r['class'] != 'excluded':
                    # Parse existing numbering: <class>_<src>_<type>_<nnn>.jpg
                    base = os.path.basename(r['new_name'])
                    parts = os.path.splitext(base)[0].split('_')
                    if len(parts) >= 4:
                        try:
                            seq = int(parts[-1])
                            c = r['class']
                            s = r.get('src', 'p1')
                            t = r.get('type', 'U')
                            highest_seq[(c, s, t)] = max(highest_seq[(c, s, t)], seq)
                        except ValueError:
                            pass
                    # Stored raw_md5 can map to existing record
                    if r.get('orig_path'):
                        existing_staged_by_md5[r['orig_path']] = r

    items_to_stage = []
    for md5_val, occs in md5_groups.items():
        # Order by frozen class priority, then src, then path
        occs_sorted = sorted(occs, key=lambda x: (class_priority.get(x['class'], 99), x['src'], x['orig_path']))
        primary = occs_sorted[0]
        other_occs = occs_sorted[1:]

        also_in_classes = [o['class'] for o in other_occs]
        also_in_str = ""
        is_multi_class = False
        if also_in_classes:
            is_multi_class = True
            classes_str = ", ".join(sorted(set(also_in_classes)))
            also_in_str = f"{classes_str} (multi-class: label all parts)"

        # Handle exact duplicates within the same class -> excluded
        for o in other_occs:
            if o['class'] == primary['class']:
                excl_dest_dir = os.path.join(EXCLUDED_BASE, 'duplicates')
                os.makedirs(excl_dest_dir, exist_ok=True)
                fname = os.path.basename(o['orig_path'])
                dst_path = os.path.join(excl_dest_dir, fname)
                if not os.path.exists(dst_path):
                    shutil.copy2(o['orig_path'], dst_path)
                excluded_records.append({
                    'new_name': f'excluded/duplicates/{fname}',
                    'orig_path': o['orig_path'],
                    'reason': f"exact duplicate of {primary['orig_path']}"
                })

        items_to_stage.append({
            'primary': primary,
            'raw_md5': md5_val,
            'is_multi_class': is_multi_class,
            'also_in': also_in_str
        })

    # Sort deterministically
    items_to_stage.sort(key=lambda x: (class_priority.get(x['primary']['class'], 99), x['primary']['src'], x['primary']['type'], x['primary']['orig_path']))

    # Process and stage files
    processed_items = []
    for item in items_to_stage:
        prim = item['primary']
        cls = prim['class']
        src = prim['src']
        img_type = prim['type']
        orig_path = prim['orig_path']

        # Determine filename re-runnably
        dest_dir = os.path.join(STAGING_BASE, cls)
        os.makedirs(dest_dir, exist_ok=True)

        existing_rec = existing_staged_by_md5.get(orig_path)
        if existing_rec and os.path.exists(os.path.join('dataset', existing_rec['new_name'])):
            new_filename = os.path.basename(existing_rec['new_name'])
            dest_path = os.path.join(dest_dir, new_filename)
        else:
            highest_seq[(cls, src, img_type)] += 1
            seq_num = highest_seq[(cls, src, img_type)]
            new_filename = f"{cls}_{src}_{img_type}_{seq_num:03d}.jpg"
            dest_path = os.path.join(dest_dir, new_filename)

        # Process image if not already processed or if updating
        if not os.path.exists(dest_path):
            try:
                im = Image.open(orig_path)
                has_camera_exif = get_camera_exif(im)
                transposed = ImageOps.exif_transpose(im)
            except Exception:
                # Fallback for modern formats (e.g. AVIF) using C:\aura_train\venv (Pillow 13)
                import subprocess, io
                helper_code = f"import sys; from PIL import Image, ImageOps; im = Image.open(r'''{orig_path}'''); im = ImageOps.exif_transpose(im).convert('RGB'); im.save(sys.stdout.buffer, 'JPEG', quality=95)"
                res = subprocess.run([r'C:\aura_train\venv\Scripts\python.exe', '-c', helper_code], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                if res.returncode == 0:
                    transposed = Image.open(io.BytesIO(res.stdout))
                    has_camera_exif = False
                else:
                    raise

            w, h = transposed.size

            if max(w, h) > 1920:
                scale = 1920.0 / max(w, h)
                new_w = int(round(w * scale))
                new_h = int(round(h * scale))
                transposed = transposed.resize((new_w, new_h), Image.Resampling.LANCZOS)
                w, h = transposed.size

            if transposed.mode != 'RGB':
                transposed = transposed.convert('RGB')

            transposed.save(dest_path, 'JPEG', quality=95)
            phash_val = str(imagehash.phash(transposed))
        else:
            with Image.open(dest_path) as im:
                has_camera_exif = get_camera_exif(im)
                w, h = im.size
                phash_val = str(imagehash.phash(im))

        with open(dest_path, 'rb') as fp:
            final_md5 = hashlib.md5(fp.read()).hexdigest()

        processed_items.append({
            'new_name': f"staging/{cls}/{new_filename}",
            'filename_only': new_filename,
            'dest_path': dest_path,
            'orig_path': orig_path,
            'class': cls,
            'src': src,
            'contributor': prim['contributor'],
            'bike': prim.get('bike', ''),
            'provenance': prim.get('provenance', PROVENANCE_TEXT),
            'type': img_type,
            'width': w,
            'height': h,
            'has_camera_exif': has_camera_exif,
            'md5': final_md5,
            'phash': phash_val,
            'is_multi_class': item['is_multi_class'],
            'also_in': item['also_in']
        })

    # 5. Near-duplicate distance evaluation (<= 8, <= 10, <= 12) & Grouping at <= 10
    print("\nComputing pairwise perceptual hash distances and near-duplicate groups (<= 10)...")
    items_by_class = defaultdict(list)
    for it in processed_items:
        items_by_class[it['class']].append(it)

    group_counter = 1
    near_dup_counts_report = {}
    all_multi_groups = []

    for cls in FROZEN_CLASSES:
        cls_items = items_by_class.get(cls, [])
        if not cls_items:
            continue

        n_cls = len(cls_items)
        phash_objs = [imagehash.hex_to_hash(it['phash']) for it in cls_items]

        p_le_8 = 0
        p_le_10 = 0
        p_le_12 = 0

        G = nx.Graph()
        for idx_i in range(n_cls):
            G.add_node(idx_i)

        for i in range(n_cls):
            for j in range(i + 1, n_cls):
                dist = phash_objs[i] - phash_objs[j]
                if dist <= 8:
                    p_le_8 += 1
                if dist <= 10:
                    p_le_10 += 1
                    G.add_edge(i, j)
                if dist <= 12:
                    p_le_12 += 1

        near_dup_counts_report[cls] = {'le_8': p_le_8, 'le_10': p_le_10, 'le_12': p_le_12}

        # Connected components at distance <= 10
        for comp in sorted(nx.connected_components(G), key=lambda c: min(c)):
            grp_id_str = f"grp_{group_counter:04d}"
            is_near_dup_group = (len(comp) > 1)
            member_paths = []
            for member_idx in comp:
                cls_items[member_idx]['group_id'] = grp_id_str
                cls_items[member_idx]['is_near_dup'] = is_near_dup_group
                member_paths.append(cls_items[member_idx]['dest_path'])
            if is_near_dup_group:
                all_multi_groups.append((cls, grp_id_str, member_paths))
            group_counter += 1

    # 6. Contact sheet of top 5 largest groups at distance <= 10
    all_multi_groups.sort(key=lambda g: len(g[2]), reverse=True)
    top_5_groups = all_multi_groups[:5]
    if top_5_groups:
        thumb_h = 240
        thumb_w = 240
        row_h = thumb_h + 50
        max_cols = max(len(imgs) for _, _, imgs in top_5_groups)
        canvas_w = max(max_cols * (thumb_w + 20) + 40, 600)
        canvas_h = len(top_5_groups) * row_h + 60

        canvas = Image.new('RGB', (canvas_w, canvas_h), color=(240, 240, 245))
        draw = ImageDraw.Draw(canvas)
        draw.text((20, 15), "Aura Machina Near-Duplicate Groups Preview (Hamming Distance <= 10)", fill=(20, 20, 20))

        y_off = 50
        for cls_name, grp_label, img_paths in top_5_groups:
            draw.text((20, y_off), f"{grp_label} ({cls_name}, {len(img_paths)} images)", fill=(40, 40, 80))
            x_off = 20
            for p in img_paths:
                if os.path.exists(p):
                    with Image.open(p) as im:
                        im_thumb = ImageOps.fit(im, (thumb_w, thumb_h))
                        canvas.paste(im_thumb, (x_off, y_off + 25))
                        fname = os.path.basename(p)
                        draw.text((x_off, y_off + thumb_h + 27), fname, fill=(50, 50, 50))
                x_off += thumb_w + 20
            y_off += row_h

        canvas.save(PREVIEW_PATH, 'JPEG', quality=90)
        print(f"Contact sheet saved to {PREVIEW_PATH}")

    # 7. Flags determination
    for it in processed_items:
        flags = []
        if min(it['width'], it['height']) < 640:
            flags.append('low_res')
        if it['type'] == 'U':
            flags.append('type_unknown')
        if it['is_multi_class']:
            flags.append('multi_class')
        if it.get('is_near_dup', False):
            flags.append('near_dup')
        it['flags'] = ";".join(flags)

    # 8. Write dataset/manifest.csv with contributor & provenance
    fieldnames = [
        'new_name',
        'orig_path',
        'class',
        'src',
        'type',
        'width',
        'height',
        'has_camera_exif',
        'md5',
        'phash',
        'group_id',
        'bike',
        'contributor',
        'provenance',
        'also_in',
        'flags'
    ]

    with open(MANIFEST_PATH, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for it in processed_items:
            writer.writerow({
                'new_name': it['new_name'],
                'orig_path': it['orig_path'],
                'class': it['class'],
                'src': it['src'],
                'type': it['type'],
                'width': it['width'],
                'height': it['height'],
                'has_camera_exif': str(it['has_camera_exif']),
                'md5': it['md5'],
                'phash': it['phash'],
                'group_id': it['group_id'],
                'bike': it.get('bike', ''),
                'contributor': it['contributor'],
                'provenance': it['provenance'],
                'also_in': it['also_in'],
                'flags': it['flags']
            })

        for excl in excluded_records:
            writer.writerow({
                'new_name': excl['new_name'],
                'orig_path': excl['orig_path'],
                'class': 'excluded',
                'src': 'p1' if 'person1' in excl['orig_path'] else 'web',
                'type': 'U',
                'width': '',
                'height': '',
                'has_camera_exif': '',
                'md5': '',
                'phash': '',
                'group_id': '',
                'bike': '',
                'contributor': 'p1' if 'person1' in excl['orig_path'] else 'web',
                'provenance': PROVENANCE_TEXT,
                'also_in': f"EXCLUDED: {excl['reason']}",
                'flags': 'excluded'
            })

    print(f"Manifest written to {MANIFEST_PATH} ({len(processed_items)} staged, {len(excluded_records)} excluded).")

    # 9. Print Per-Class Counts Summary Table
    excl_by_class = defaultdict(int)
    for excl in excluded_records:
        r_str = excl.get('reason', '')
        if 'loose element' in r_str:
            excl_by_class['air_filter'] += 1
        elif 'exact duplicate of' in r_str:
            for c in FROZEN_CLASSES:
                if c in excl['orig_path'].lower():
                    excl_by_class[c] += 1
                    break

    print("\n" + "=" * 92)
    print(f"{'Class':<15} | {'Staged':<7} | {'Excluded':<8} | {'Low Res':<8} | {'Type A':<7} | {'Type B':<7} | {'Type U':<7} | {'Status'}")
    print("-" * 92)

    for cls in FROZEN_CLASSES:
        cls_items = items_by_class.get(cls, [])
        count = len(cls_items)
        excl_cnt = excl_by_class.get(cls, 0)
        if count == 0:
            print(f"{cls:<15} | {0:<7} | {excl_cnt:<8} | {0:<8} | {0:<7} | {0:<7} | {0:<7} | EMPTY")
            continue

        cnt_a = sum(1 for x in cls_items if x['type'] == 'A')
        cnt_b = sum(1 for x in cls_items if x['type'] == 'B')
        cnt_u = sum(1 for x in cls_items if x['type'] == 'U')
        cnt_low_res = sum(1 for x in cls_items if 'low_res' in x['flags'].split(';'))
        print(f"{cls:<15} | {count:<7} | {excl_cnt:<8} | {cnt_low_res:<8} | {cnt_a:<7} | {cnt_b:<7} | {cnt_u:<7} | STAGED")

    print("=" * 92)

    # Print Near-Duplicate Pair Counts
    print("\nNear-Duplicate Pair Counts per Class:")
    for cls in FROZEN_CLASSES:
        if cls in near_dup_counts_report:
            rep = near_dup_counts_report[cls]
            print(f"  {cls:<15} -> dist <= 8: {rep['le_8']}, dist <= 10: {rep['le_10']}, dist <= 12: {rep['le_12']}")


if __name__ == '__main__':
    if '--test-p2-mock' in sys.argv:
        test_p2_mock()
    else:
        main()
