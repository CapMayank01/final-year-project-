import os
import sys
import shutil
import zipfile
import argparse
import yaml

sys.stdout.reconfigure(encoding='utf-8')

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
YOLO_DRAFT_DIR = os.path.join(BASE_DIR, "dataset", "yolo_draft")
ROBOFLOW_DIR = os.path.join(BASE_DIR, "dataset", "roboflow_upload")
ROBOFLOW_ZIP = os.path.join(BASE_DIR, "dataset", "roboflow_upload.zip")

CLASS_NAMES = [
    'spark_plug',
    'carburetor',
    'air_filter',
    'exhaust',
    'drive_chain',
    'battery'
]

SPLIT_MAP = {
    'train': 'train',
    'val': 'valid',
    'test': 'test'
}

def build_roboflow_folder():
    print(f"Building Roboflow upload folder at: {ROBOFLOW_DIR}")
    if os.path.exists(ROBOFLOW_DIR):
        shutil.rmtree(ROBOFLOW_DIR)

    for src_split, dst_split in SPLIT_MAP.items():
        dst_img_dir = os.path.join(ROBOFLOW_DIR, dst_split, "images")
        dst_lbl_dir = os.path.join(ROBOFLOW_DIR, dst_split, "labels")
        os.makedirs(dst_img_dir, exist_ok=True)
        os.makedirs(dst_lbl_dir, exist_ok=True)

        src_img_dir = os.path.join(YOLO_DRAFT_DIR, "images", src_split)
        src_lbl_dir = os.path.join(YOLO_DRAFT_DIR, "labels", src_split)

        img_files = sorted(os.listdir(src_img_dir))
        for img_f in img_files:
            shutil.copy2(os.path.join(src_img_dir, img_f), os.path.join(dst_img_dir, img_f))
            lbl_f = os.path.splitext(img_f)[0] + ".txt"
            src_lbl = os.path.join(src_lbl_dir, lbl_f)
            dst_lbl = os.path.join(dst_lbl_dir, lbl_f)
            if os.path.exists(src_lbl):
                shutil.copy2(src_lbl, dst_lbl)
            else:
                with open(dst_lbl, "w", encoding="utf-8") as empty_f:
                    pass

        print(f"  {dst_split}: copied {len(img_files)} images and labels")

    # Write data.yaml
    yaml_dict = {
        'names': {i: name for i, name in enumerate(CLASS_NAMES)},
        'nc': len(CLASS_NAMES),
        'train': 'train/images',
        'val': 'valid/images',
        'test': 'test/images'
    }
    data_yaml_path = os.path.join(ROBOFLOW_DIR, "data.yaml")
    with open(data_yaml_path, "w", encoding="utf-8") as f:
        yaml.dump(yaml_dict, f, default_flow_style=False, sort_keys=False)
    print(f"Wrote data.yaml to: {data_yaml_path}")

    # Create zip archive
    print(f"Creating zip archive at: {ROBOFLOW_ZIP}...")
    with zipfile.ZipFile(ROBOFLOW_ZIP, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, _, files in os.walk(ROBOFLOW_DIR):
            for file in files:
                full_path = os.path.join(root, file)
                rel_path = os.path.relpath(full_path, ROBOFLOW_DIR)
                zipf.write(full_path, rel_path)
    print(f"Created {ROBOFLOW_ZIP} ({os.path.getsize(ROBOFLOW_ZIP):,} bytes).")

    # Check for ROBOFLOW_API_KEY
    api_key = os.environ.get("ROBOFLOW_API_KEY")
    if api_key:
        print("\nROBOFLOW_API_KEY detected. Attempting automated upload...")
        try:
            from roboflow import Roboflow
            rf = Roboflow(api_key=api_key)
            workspace = rf.workspace()
            project = workspace.create_project(
                project_name="aura-machina-draft",
                project_type="object-detection",
                project_license="Private",
                annotation="motorcycle_part"
            )
            project.upload(ROBOFLOW_ZIP)
            print(f"Uploaded successfully. Project URL: {project.url}")
        except Exception as e:
            print(f"Automated upload failed: {e}")
            print_manual_steps()
    else:
        print("\nROBOFLOW_API_KEY is not set. Skipping automated upload.")
        print_manual_steps()

def print_manual_steps():
    print("\n--- Manual Roboflow Upload Steps ---")
    print("1. Log in to Roboflow (app.roboflow.com) and create project: 'aura-machina-draft' (Object Detection).")
    print(f"2. Upload zip file: {ROBOFLOW_ZIP}")
    print("3. Check class order: 0: spark_plug, 1: carburetor, 2: air_filter, 3: exhaust, 4: drive_chain, 5: battery.")

def validate_roboflow_folder():
    print("\n=== Validating Roboflow Upload Folder (--self-test) ===")
    assert os.path.exists(ROBOFLOW_DIR), f"Folder missing: {ROBOFLOW_DIR}"
    assert os.path.exists(ROBOFLOW_ZIP), f"Zip missing: {ROBOFLOW_ZIP}"

    expected_splits = {'train': 542, 'valid': 155, 'test': 78}
    split_files = {}

    for split, exp_count in expected_splits.items():
        img_dir = os.path.join(ROBOFLOW_DIR, split, "images")
        lbl_dir = os.path.join(ROBOFLOW_DIR, split, "labels")
        assert os.path.exists(img_dir), f"Missing images dir for {split}"
        assert os.path.exists(lbl_dir), f"Missing labels dir for {split}"

        imgs = sorted(os.listdir(img_dir))
        lbls = sorted(os.listdir(lbl_dir))
        assert len(imgs) == exp_count, f"{split} images count mismatch: expected {exp_count}, got {len(imgs)}"
        assert len(lbls) == exp_count, f"{split} labels count mismatch: expected {exp_count}, got {len(lbls)}"

        split_files[split] = set(imgs)

        # Check all class IDs in labels
        for lf in lbls:
            with open(os.path.join(lbl_dir, lf), "r", encoding="utf-8") as f:
                for line in f:
                    p = line.strip().split()
                    if p:
                        cid = int(p[0])
                        assert 0 <= cid <= 5, f"Invalid class ID {cid} in {split}/{lf}"

        print(f"  [OK] {split}: verified {len(imgs)} images, {len(lbls)} labels, all IDs in 0..5.")

    # Check disjointness across splits
    splits = list(expected_splits.keys())
    for i in range(len(splits)):
        for j in range(i + 1, len(splits)):
            s1, s2 = splits[i], splits[j]
            overlap = split_files[s1] & split_files[s2]
            assert not overlap, f"Filename overlap between {s1} and {s2}: {overlap}"
    print("  [OK] Verified 0 filename overlap across train, valid, and test splits.")

    # Check data.yaml
    data_yaml_path = os.path.join(ROBOFLOW_DIR, "data.yaml")
    assert os.path.exists(data_yaml_path), "data.yaml missing in roboflow_upload"
    with open(data_yaml_path, "r", encoding="utf-8") as f:
        ydata = yaml.safe_load(f)
    assert ydata['nc'] == 6, f"Expected nc=6, got {ydata['nc']}"
    for i, name in enumerate(CLASS_NAMES):
        assert ydata['names'][i] == name, f"Name mismatch at {i}: expected {name}, got {ydata['names'][i]}"
    print(f"  [OK] data.yaml verified: nc=6, class names in order: {CLASS_NAMES}")

    print("\nALL ROBOFLOW VALIDATION CHECKS PASSED SUCCESSFULLY!\n")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true", help="Validate existing roboflow upload folder")
    args = parser.parse_args()

    if args.self_test:
        validate_roboflow_folder()
    else:
        build_roboflow_folder()
        validate_roboflow_folder()

if __name__ == "__main__":
    main()

