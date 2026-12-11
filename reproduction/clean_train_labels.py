import os
import sys
import shutil
import csv
from collections import defaultdict, Counter
from ultralytics import YOLO

sys.stdout.reconfigure(encoding='utf-8')

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DRAFT_DIR = os.path.join(BASE_DIR, "dataset", "yolo_draft")
CLEAN_DIR = os.path.join(BASE_DIR, "dataset", "yolo_clean")
FLAGS_CSV = os.path.join(BASE_DIR, "dataset", "prelabel", "train_flags.csv")
B0_WEIGHTS = r"C:\aura_train\runs\aura_v0_draft\weights\best.pt"

CLASS_NAMES = [
    'spark_plug',
    'carburetor',
    'air_filter',
    'exhaust',
    'drive_chain',
    'battery'
]

print("=" * 70)
print("PHASE 2 - E1: TRAIN-ONLY LABEL CLEANUP")
print("=" * 70)

# Setup directories for dataset/yolo_clean
if os.path.exists(CLEAN_DIR):
    shutil.rmtree(CLEAN_DIR)

for split in ['train', 'val', 'test']:
    os.makedirs(os.path.join(CLEAN_DIR, "images", split), exist_ok=True)
    os.makedirs(os.path.join(CLEAN_DIR, "labels", split), exist_ok=True)

# Copy images for all splits
for split in ['train', 'val', 'test']:
    src_img_dir = os.path.join(DRAFT_DIR, "images", split)
    dst_img_dir = os.path.join(CLEAN_DIR, "images", split)
    for f in os.listdir(src_img_dir):
        shutil.copy2(os.path.join(src_img_dir, f), os.path.join(dst_img_dir, f))

# Copy val and test labels UNCHANGED
for split in ['val', 'test']:
    src_lbl_dir = os.path.join(DRAFT_DIR, "labels", split)
    dst_lbl_dir = os.path.join(CLEAN_DIR, "labels", split)
    for f in os.listdir(src_lbl_dir):
        shutil.copy2(os.path.join(src_lbl_dir, f), os.path.join(dst_lbl_dir, f))

# Write data.yaml for yolo_clean
clean_yaml_path = os.path.join(CLEAN_DIR, "data.yaml")
abs_clean_path = CLEAN_DIR.replace("\\", "/")
yaml_content = f"""path: {abs_clean_path}
train: images/train
val: images/val
test: images/test

nc: 6
names:
  0: spark_plug
  1: carburetor
  2: air_filter
  3: exhaust
  4: drive_chain
  5: battery
"""
with open(clean_yaml_path, "w", encoding="utf-8") as yf:
    yf.write(yaml_content)
print(f"Wrote data.yaml to {clean_yaml_path}")

# Run B0 predictions on TRAIN images only
print(f"Loading baseline model B0: {B0_WEIGHTS}...")
model = YOLO(B0_WEIGHTS)

train_img_dir = os.path.join(CLEAN_DIR, "images", "train")
train_img_files = sorted(os.listdir(train_img_dir))
train_img_paths = [os.path.join(train_img_dir, f) for f in train_img_files]

print(f"Predicting on {len(train_img_paths)} train images (batch=8, conf=0.25, imgsz=640)...")
train_preds = []
BATCH_SIZE = 16
for i in range(0, len(train_img_paths), BATCH_SIZE):
    batch_paths = train_img_paths[i:i + BATCH_SIZE]
    batch_res = model.predict(source=batch_paths, conf=0.25, imgsz=640, device=0, verbose=False)
    train_preds.extend(batch_res)

def compute_norm_iou(b1, b2):
    # Normalized xywh to xyxy
    x1_min, y1_min = b1[0] - b1[2]/2.0, b1[1] - b1[3]/2.0
    x1_max, y1_max = b1[0] + b1[2]/2.0, b1[1] + b1[3]/2.0
    x2_min, y2_min = b2[0] - b2[2]/2.0, b2[1] - b2[3]/2.0
    x2_max, y2_max = b2[0] + b2[2]/2.0, b2[1] + b2[3]/2.0

    inter_x1 = max(x1_min, x2_min)
    inter_y1 = max(y1_min, y2_min)
    inter_x2 = min(x1_max, x2_max)
    inter_y2 = min(y1_max, y2_max)
    inter = max(0.0, inter_x2 - inter_x1) * max(0.0, inter_y2 - inter_y1)

    a1 = b1[2] * b1[3]
    a2 = b2[2] * b2[3]
    union = a1 + a2 - inter
    return inter / union if union > 0 else 0.0

dropped_junk_boxes = 0
dropped_per_class = Counter()
boxes_before = Counter()
boxes_after = Counter()

train_flags = []

src_train_lbl_dir = os.path.join(DRAFT_DIR, "labels", "train")
dst_train_lbl_dir = os.path.join(CLEAN_DIR, "labels", "train")

for img_f, pred_res in zip(train_img_files, train_preds):
    lbl_f = os.path.splitext(img_f)[0] + ".txt"
    src_lbl = os.path.join(src_train_lbl_dir, lbl_f)
    dst_lbl = os.path.join(dst_train_lbl_dir, lbl_f)

    # Predictions
    pred_boxes = []
    if pred_res.boxes is not None and len(pred_res.boxes) > 0:
        for b in pred_res.boxes:
            cid = int(b.cls[0].item())
            conf = float(b.conf[0].item())
            # normalized xywh
            xywh = b.xywhn[0].tolist()
            pred_boxes.append({'cid': cid, 'conf': conf, 'xywh': xywh})

    # Read original draft boxes
    kept_boxes = []
    if os.path.exists(src_lbl):
        with open(src_lbl, "r", encoding="utf-8") as lf:
            for line_no, line in enumerate(lf, 1):
                p = line.strip().split()
                if not p:
                    continue
                cid = int(p[0])
                cx, cy, w, h = map(float, p[1:5])
                area = w * h
                boxes_before[CLASS_NAMES[cid]] += 1

                # (a) Check if junk box:
                # area < 0.002 (0.2%) or area > 0.85 (85%)
                is_extreme_size = (area < 0.002 or area > 0.85)
                # Check if matching prediction at conf >= 0.5
                has_pred_match_05 = any(
                    compute_norm_iou([cx, cy, w, h], pb['xywh']) >= 0.5 and pb['conf'] >= 0.5
                    for pb in pred_boxes
                )

                if is_extreme_size and not has_pred_match_05:
                    # Drop junk box
                    dropped_junk_boxes += 1
                    dropped_per_class[CLASS_NAMES[cid]] += 1
                    continue

                # (b) Check wrong-class overlap:
                # IoU >= 0.7 with same region predicted as a DIFFERENT class at conf >= 0.6
                for pb in pred_boxes:
                    if pb['conf'] >= 0.6 and pb['cid'] != cid:
                        iou = compute_norm_iou([cx, cy, w, h], pb['xywh'])
                        if iou >= 0.7:
                            train_flags.append({
                                'image': img_f,
                                'draft_box_idx': line_no,
                                'draft_class': CLASS_NAMES[cid],
                                'draft_box': f"{cx:.4f},{cy:.4f},{w:.4f},{h:.4f}",
                                'pred_class': CLASS_NAMES[pb['cid']],
                                'pred_conf': f"{pb['conf']:.4f}",
                                'iou': f"{iou:.4f}",
                                'flag': 'wrong_class_overlap'
                            })

                # Keep this box (no automatic relabeling)
                kept_boxes.append((cid, cx, cy, w, h))
                boxes_after[CLASS_NAMES[cid]] += 1

    # Write cleaned label file
    with open(dst_lbl, "w", encoding="utf-8") as out_lf:
        for b in kept_boxes:
            out_lf.write(f"{b[0]} {b[1]:.6f} {b[2]:.6f} {b[3]:.6f} {b[4]:.6f}\n")

# Write train_flags.csv
os.makedirs(os.path.dirname(FLAGS_CSV), exist_ok=True)
with open(FLAGS_CSV, "w", newline="", encoding="utf-8") as ff:
    writer = csv.DictWriter(ff, fieldnames=['image', 'draft_box_idx', 'draft_class', 'draft_box', 'pred_class', 'pred_conf', 'iou', 'flag'])
    writer.writeheader()
    for row in train_flags:
        writer.writerow(row)

print(f"\nWrote {len(train_flags)} flagged training boxes to {FLAGS_CSV}")
print(f"Total dropped (a)-type junk boxes: {dropped_junk_boxes}")

print("\n" + "=" * 65)
print("TRAINING BOXES PER CLASS: BEFORE vs AFTER CLEANUP")
print("=" * 65)
print(f"{'Class':<14} | {'Before':<10} | {'After':<10} | {'Dropped (Junk)':<14}")
print("-" * 65)
for c in CLASS_NAMES:
    bef = boxes_before[c]
    aft = boxes_after[c]
    drp = dropped_per_class[c]
    print(f"{c:<14} | {bef:<10} | {aft:<10} | {drp:<14}")
print("-" * 65)
tot_bef = sum(boxes_before.values())
tot_aft = sum(boxes_after.values())
print(f"{'TOTAL':<14} | {tot_bef:<10} | {tot_aft:<10} | {dropped_junk_boxes:<14}")
print("=" * 65)
