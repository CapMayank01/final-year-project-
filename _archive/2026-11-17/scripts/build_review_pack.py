import os
import sys
import shutil
import csv
from collections import defaultdict, Counter
from PIL import Image
from ultralytics import YOLO

sys.stdout.reconfigure(encoding='utf-8')

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
YOLO_DRAFT_DIR = os.path.join(BASE_DIR, "dataset", "yolo_draft")
PRELABEL_CSV = os.path.join(BASE_DIR, "dataset", "prelabel", "v2_cleaned_labels", "review_priority.csv")
MANIFEST_CSV = os.path.join(BASE_DIR, "dataset", "manifest.csv")
BEST_PT = r"C:\aura_train\runs\aura_v0_draft\weights\best.pt"

REVIEW_PACK_DIR = os.path.join(BASE_DIR, "dataset", "review_pack")
IMAGES_OUT_DIR = os.path.join(REVIEW_PACK_DIR, "images")
LABELS_OUT_DIR = os.path.join(REVIEW_PACK_DIR, "labels")
DATA_YAML_OUT = os.path.join(REVIEW_PACK_DIR, "data.yaml")
REVIEW_ORDER_CSV = os.path.join(REVIEW_PACK_DIR, "review_order.csv")

os.makedirs(IMAGES_OUT_DIR, exist_ok=True)
os.makedirs(LABELS_OUT_DIR, exist_ok=True)

CLASS_NAMES = [
    'spark_plug',
    'carburetor',
    'air_filter',
    'exhaust',
    'drive_chain',
    'battery'
]

# 1. Load prelabel tiers from review_priority.csv
tier_map = {}
with open(PRELABEL_CSV, "r", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        tier_map[row['file']] = row['action']

# 2. Load low_res info from manifest.csv
low_res_map = {}
manifest_class_map = {}
with open(MANIFEST_CSV, "r", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        fname = os.path.basename(row['new_name'])
        flags = row.get('flags', '').split(';')
        is_low_res = ('low_res' in flags) or ('low_res_test' in flags)
        low_res_map[fname] = is_low_res
        manifest_class_map[fname] = row.get('class', '')

# 3. Collect val and test images & labels from yolo_draft
splits = ['val', 'test']
image_records = []

for s in splits:
    img_split_dir = os.path.join(YOLO_DRAFT_DIR, "images", s)
    lbl_split_dir = os.path.join(YOLO_DRAFT_DIR, "labels", s)
    files = sorted([f for f in os.listdir(img_split_dir) if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp'))])

    for f in files:
        src_img = os.path.join(img_split_dir, f)
        dst_img = os.path.join(IMAGES_OUT_DIR, f)
        shutil.copy2(src_img, dst_img)

        lbl_f = os.path.splitext(f)[0] + ".txt"
        src_lbl = os.path.join(lbl_split_dir, lbl_f)
        dst_lbl = os.path.join(LABELS_OUT_DIR, lbl_f)
        if os.path.exists(src_lbl):
            shutil.copy2(src_lbl, dst_lbl)
        else:
            with open(dst_lbl, "w", encoding="utf-8") as empty_f:
                pass

        image_records.append({
            'file': f,
            'split': s,
            'img_path': dst_img,
            'lbl_path': dst_lbl
        })

print(f"Copied {len(image_records)} images and labels into dataset/review_pack/ (val: 155, test: 78).")

# 4. Write data.yaml
abs_pack_path = REVIEW_PACK_DIR.replace("\\", "/")
yaml_content = f"""path: {abs_pack_path}
train: images
val: images
test: images

nc: 6
names:
  0: spark_plug
  1: carburetor
  2: air_filter
  3: exhaust
  4: drive_chain
  5: battery
"""
with open(DATA_YAML_OUT, "w", encoding="utf-8") as yf:
    yf.write(yaml_content)
print(f"Wrote data.yaml to {DATA_YAML_OUT}")

# 5. Run prediction with aura_v0_draft best.pt
print("Running prediction with aura_v0_draft best.pt at conf=0.25, imgsz=640...")
model = YOLO(BEST_PT)
img_paths = [r['img_path'] for r in image_records]
preds = model.predict(source=img_paths, conf=0.25, imgsz=640, device=0, verbose=False)

def compute_iou(box1, box2):
    x1 = max(box1[0], box2[0])
    y1 = max(box1[1], box2[1])
    x2 = min(box1[2], box2[2])
    y2 = min(box1[3], box2[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    a1 = (box1[2] - box1[0]) * (box1[3] - box1[1])
    a2 = (box2[2] - box2[0]) * (box2[3] - box2[1])
    union = a1 + a2 - inter
    return inter / union if union > 0 else 0.0

rows_out = []

for rec, pred_res in zip(image_records, preds):
    f = rec['file']
    s = rec['split']
    lbl_p = rec['lbl_path']

    with Image.open(rec['img_path']) as im:
        img_w, img_h = im.size

    gt_boxes = []
    gt_classes = set()
    if os.path.exists(lbl_p):
        with open(lbl_p, "r", encoding="utf-8") as lf:
            for line in lf:
                p = line.strip().split()
                if p:
                    cid = int(p[0])
                    cx, cy, w, h = map(float, p[1:5])
                    x1 = (cx - w / 2.0) * img_w
                    y1 = (cy - h / 2.0) * img_h
                    x2 = (cx + w / 2.0) * img_w
                    y2 = (cy + h / 2.0) * img_h
                    gt_boxes.append({'cid': cid, 'box': [x1, y1, x2, y2], 'matched': False})
                    gt_classes.add(CLASS_NAMES[cid])

    classes_str = ";".join(sorted(gt_classes)) if gt_classes else manifest_class_map.get(f, 'unknown')

    pred_boxes = []
    if pred_res.boxes is not None and len(pred_res.boxes) > 0:
        for b in pred_res.boxes:
            cid = int(b.cls[0].item())
            conf = float(b.conf[0].item())
            xyxy = b.xyxy[0].tolist()
            pred_boxes.append({'cid': cid, 'conf': conf, 'box': xyxy, 'matched': False})

    candidate_pairs = []
    for g_idx, g in enumerate(gt_boxes):
        for p_idx, p in enumerate(pred_boxes):
            iou = compute_iou(g['box'], p['box'])
            if iou >= 0.5:
                candidate_pairs.append((iou, g_idx, p_idx))

    candidate_pairs.sort(key=lambda x: x[0], reverse=True)
    used_g = set()
    used_p = set()
    wrong_class_count = 0

    for iou, g_idx, p_idx in candidate_pairs:
        if g_idx not in used_g and p_idx not in used_p:
            used_g.add(g_idx)
            used_p.add(p_idx)
            gt_boxes[g_idx]['matched'] = True
            pred_boxes[p_idx]['matched'] = True
            if gt_boxes[g_idx]['cid'] != pred_boxes[p_idx]['cid']:
                wrong_class_count += 1

    missed_count = len(gt_boxes) - len(used_g)
    extra_count = len(pred_boxes) - len(used_p)
    disagreement_count = missed_count + extra_count + wrong_class_count

    tier = tier_map.get(f, 'manual_review')
    is_low_res = low_res_map.get(f, False)

    rows_out.append({
        'image': f,
        'classes': classes_str,
        'split': s,
        'tier': tier,
        'low_res': is_low_res,
        'missed': missed_count,
        'extra': extra_count,
        'wrong_class': wrong_class_count,
        'disagreement_count': disagreement_count
    })

# 6. Sort rows: by tier (manual_check, manual_review, auto_cleaned), then by disagreement_count descending
tier_order = {'manual_check': 0, 'manual_review': 1, 'auto_cleaned': 2}
rows_out.sort(key=lambda r: (tier_order.get(r['tier'], 9), -r['disagreement_count'], r['image']))

# 7. Write review_order.csv
fieldnames = ['image', 'classes', 'split', 'tier', 'low_res', 'disagreement_count', 'missed', 'extra', 'wrong_class']
with open(REVIEW_ORDER_CSV, "w", newline="", encoding="utf-8") as f_csv:
    writer = csv.DictWriter(f_csv, fieldnames=fieldnames)
    writer.writeheader()
    for r in rows_out:
        writer.writerow(r)

print(f"Wrote {len(rows_out)} rows to {REVIEW_ORDER_CSV}")

# 8. Report counts per split per tier
counts = defaultdict(lambda: Counter())
for r in rows_out:
    counts[r['split']][r['tier']] += 1

tiers = ['manual_check', 'manual_review', 'auto_cleaned']
print("\n" + "=" * 65)
print("REVIEW PACK: IMAGE COUNT PER SPLIT PER TIER")
print("=" * 65)
print(f"{'Split':<8} | {'manual_check':<14} | {'manual_review':<14} | {'auto_cleaned':<14} | {'Total':<8}")
print("-" * 65)
for s in ['val', 'test']:
    c_mc = counts[s]['manual_check']
    c_mr = counts[s]['manual_review']
    c_ac = counts[s]['auto_cleaned']
    tot = c_mc + c_mr + c_ac
    print(f"{s:<8} | {c_mc:<14} | {c_mr:<14} | {c_ac:<14} | {tot:<8}")

tot_mc = sum(counts[s]['manual_check'] for s in ['val', 'test'])
tot_mr = sum(counts[s]['manual_review'] for s in ['val', 'test'])
tot_ac = sum(counts[s]['auto_cleaned'] for s in ['val', 'test'])
grand_tot = tot_mc + tot_mr + tot_ac
print("-" * 65)
print(f"{'Total':<8} | {tot_mc:<14} | {tot_mr:<14} | {tot_ac:<14} | {grand_tot:<8}")
print("=" * 65)
