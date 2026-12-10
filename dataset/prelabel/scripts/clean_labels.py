import os
import shutil
import random
import sys
import json
from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding='utf-8')

# 1. Directories & Setup
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
STAGING_DIR = os.path.join(BASE_DIR, 'dataset', 'staging')
PRELABEL_DIR = os.path.join(BASE_DIR, 'dataset', 'prelabel')
FULL_DIR = os.path.join(PRELABEL_DIR, 'v1_draft_labels')
CLEAN_DIR = os.path.join(PRELABEL_DIR, 'v2_cleaned_labels')
IMAGES_OUT_DIR = os.path.join(CLEAN_DIR, 'images')
LABELS_OUT_DIR = os.path.join(CLEAN_DIR, 'labels')

os.makedirs(IMAGES_OUT_DIR, exist_ok=True)
os.makedirs(LABELS_OUT_DIR, exist_ok=True)

CHECKPOINT_FILE = os.path.join(FULL_DIR, 'detections_checkpoint.jsonl')
DETECTIONS_OUT_JSON = os.path.join(CLEAN_DIR, 'detections.json')
DATA_YAML_PATH = os.path.join(CLEAN_DIR, 'data.yaml')
CSV_OUT_PATH = os.path.join(CLEAN_DIR, 'review_priority.csv')

# 2. Load draft detections from intermediate checkpoint
print(f"Loading intermediate detections from: {CHECKPOINT_FILE}")
records = []
with open(CHECKPOINT_FILE, 'r', encoding='utf-8') as f:
    for line in f:
        line = line.strip()
        if line:
            records.append(json.loads(line))

print(f"Loaded {len(records)} image records from intermediate file.")

# Save to dataset/prelabel/v2_cleaned_labels/detections.json as requested
with open(DETECTIONS_OUT_JSON, 'w', encoding='utf-8') as f_out_json:
    json.dump(records, f_out_json, indent=2)
print(f"Saved detections to: {DETECTIONS_OUT_JSON}")

# 3. Class definitions
ALL_8_CLASSES = [
    'spark_plug',
    'carburetor',
    'air_filter',
    'exhaust',
    'clutch',
    'drive_chain',
    'cdi_unit',
    'battery'
]

CLASS_NAME_TO_ID = {
    'spark_plug': 0,
    'carburetor': 1,
    'air_filter': 2,
    'exhaust': 3,
    'clutch': 4,
    'drive_chain': 5,
    'cdi_unit': 6,
    'battery': 7
}
ID_TO_CLASS_NAME = {
    0: 'spark_plug',
    1: 'carburetor',
    2: 'air_filter',
    3: 'exhaust',
    4: 'clutch',
    5: 'drive_chain',
    6: 'cdi_unit',
    7: 'battery'
}

def box_iou(b1, b2):
    # b: [xmin, ymin, xmax, ymax]
    x1 = max(b1[0], b2[0])
    y1 = max(b1[1], b2[1])
    x2 = min(b1[2], b2[2])
    y2 = min(b1[3], b2[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area1 = (b1[2] - b1[0]) * (b1[3] - b1[1])
    area2 = (b2[2] - b2[0]) * (b2[3] - b2[1])
    union = area1 + area2 - inter
    return inter / union if union > 0 else 0.0

# 4. Process each image according to cleaning rules
clean_records = []
action_counts = {'auto_cleaned': 0, 'manual_check': 0, 'manual_review': 0}
relabelled_count = 0

boxes_before_by_class = {i: 0 for i in range(8)}
boxes_after_by_class = {i: 0 for i in range(8)}

matrix_after = {cls: {i: 0 for i in range(8)} for cls in ALL_8_CLASSES}

for rec in records:
    fname = rec['filename']
    src_class = rec['source_folder_class']
    dets = rec['detections']
    n_before = len(dets)
    
    # Record boxes before
    for d in dets:
        boxes_before_by_class[d['class_id']] += 1

    # Copy image to dataset/prelabel/v2_cleaned_labels/images/
    src_img_path = os.path.join(FULL_DIR, 'images', fname)
    if not os.path.exists(src_img_path):
        src_img_path = os.path.join(STAGING_DIR, src_class, fname)
    dst_img_path = os.path.join(IMAGES_OUT_DIR, fname)
    if not os.path.exists(dst_img_path):
        shutil.copy2(src_img_path, dst_img_path)

    dst_lbl_path = os.path.join(LABELS_OUT_DIR, os.path.splitext(fname)[0] + '.txt')

    img_type = 'A' if '_A_' in fname else 'B'
    top_score = max([d['score'] for d in dets]) if dets else 0.0

    if img_type == 'A':
        # Rule 3: Type A images
        if n_before == 0:
            action = 'auto_cleaned'
            relabelled = 'no'
            final_boxes = []
        else:
            best_box = max(dets, key=lambda x: x['score'])
            # Check if another box with score >= 0.5 has IoU < 0.3 with the kept box
            has_conflict = False
            for d in dets:
                if d is best_box:
                    continue
                if d['score'] >= 0.5 and box_iou(d['box_xyxy'], best_box['box_xyxy']) < 0.3:
                    has_conflict = True
                    break
            
            if has_conflict:
                # Do not auto-clean: copy original draft labels unchanged, mark manual_check
                action = 'manual_check'
                relabelled = 'no'
                final_boxes = [dict(d) for d in dets]
            else:
                # Keep ONLY highest-scoring box, set class id to source folder's class
                action = 'auto_cleaned'
                target_cid = CLASS_NAME_TO_ID[src_class]
                was_relabelled = (best_box['class_id'] != target_cid)
                if was_relabelled:
                    relabelled_count += 1
                    relabelled = 'yes'
                else:
                    relabelled = 'no'
                
                kept_box = dict(best_box)
                kept_box['class_id'] = target_cid
                kept_box['class_name'] = src_class
                # Update yolo norm class
                norm = list(kept_box['yolo_norm'])
                kept_box['yolo_norm'] = norm
                final_boxes = [kept_box]

    else:
        # Rule 4: Type B images
        action = 'manual_review'
        relabelled = 'no'
        final_boxes = [dict(d) for d in dets]

    action_counts[action] += 1
    n_after = len(final_boxes)

    # Write YOLO label file
    with open(dst_lbl_path, 'w', encoding='utf-8') as f_lbl:
        for b in final_boxes:
            cid = b['class_id']
            cx, cy, w, h = b['yolo_norm']
            f_lbl.write(f"{cid} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}\n")
            boxes_after_by_class[cid] += 1
            matrix_after[src_class][cid] += 1

    clean_records.append({
        'file': fname,
        'type': img_type,
        'source_class': src_class,
        'action': action,
        'n_boxes_before': n_before,
        'n_boxes_after': n_after,
        'top_score': top_score,
        'relabelled': relabelled,
        'final_boxes': final_boxes
    })

print(f"Processed all {len(clean_records)} images.")
print(f"Action counts: {action_counts}")
print(f"Type A relabelled count: {relabelled_count}")

# 5. Write data.yaml
with open(DATA_YAML_PATH, 'w', encoding='utf-8') as f_yaml:
    f_yaml.write("path: " + CLEAN_DIR.replace("\\", "/") + "\n")
    f_yaml.write("train: images\n")
    f_yaml.write("val: images\n")
    f_yaml.write("test: images\n\n")
    f_yaml.write(f"nc: {len(ALL_8_CLASSES)}\n")
    f_yaml.write("names:\n")
    for cid, cname in enumerate(ALL_8_CLASSES):
        f_yaml.write(f"  {cid}: {cname}\n")
print(f"Wrote data.yaml to {DATA_YAML_PATH}")

# 6. Write review_priority.csv
# Sort order: manual_check first, then manual_review, then auto_cleaned
# Within each tier, sort by top_score ascending (lower confidence first)
action_priority = {'manual_check': 0, 'manual_review': 1, 'auto_cleaned': 2}
clean_records.sort(key=lambda r: (action_priority[r['action']], round(r['top_score'], 4), r['file']))

with open(CSV_OUT_PATH, 'w', encoding='utf-8') as f_csv:
    f_csv.write("file,type,source_class,action,n_boxes_before,n_boxes_after,top_score,relabelled\n")
    for r in clean_records:
        f_csv.write(f"{r['file']},{r['type']},{r['source_class']},{r['action']},{r['n_boxes_before']},{r['n_boxes_after']},{r['top_score']:.4f},{r['relabelled']}\n")
print(f"Wrote review_priority.csv to {CSV_OUT_PATH} ({len(clean_records)} rows).")

# 7. Make 2 Contact Sheets (16 images each, seed 1):
# One of auto_cleaned images, one of manual_check images
random.seed(1)
auto_cleaned_list = [r for r in clean_records if r['action'] == 'auto_cleaned']
manual_check_list = [r for r in clean_records if r['action'] == 'manual_check']

sampled_auto = random.sample(auto_cleaned_list, 16)
sampled_manual = random.sample(manual_check_list, 16)

CLASS_COLORS = {
    0: (0, 200, 255),    # spark_plug: Cyan / Light Blue
    1: (50, 220, 50),    # carburetor: Lime Green
    2: (255, 140, 0),    # air_filter: Bright Orange
    3: (255, 50, 50),    # exhaust: Red
    4: (200, 50, 200),   # clutch: Magenta
    5: (255, 215, 0),    # drive_chain: Gold / Yellow
    6: (150, 150, 250),  # cdi_unit: Lavender
    7: (0, 255, 180)     # battery: Turquoise / Mint
}

TILE_SIZE = (400, 400)
GRID_COLS = 4
GRID_ROWS = 4
SHEET_W = GRID_COLS * TILE_SIZE[0]
SHEET_H = GRID_ROWS * TILE_SIZE[1]

try:
    font_main = ImageFont.truetype("arial.ttf", 15)
    font_small = ImageFont.truetype("arial.ttf", 12)
except Exception:
    font_main = ImageFont.load_default()
    font_small = ImageFont.load_default()

def draw_clean_tile(rec):
    fname = rec['file']
    img_path = os.path.join(IMAGES_OUT_DIR, fname)
    try:
        img = Image.open(img_path).convert('RGB')
    except Exception:
        img = Image.new('RGB', TILE_SIZE, color=(30, 30, 30))
        
    draw = ImageDraw.Draw(img)
    w, h = img.size
    
    for d in rec['final_boxes']:
        cid = d['class_id']
        cname = ID_TO_CLASS_NAME.get(cid, str(cid))
        color = CLASS_COLORS.get(cid, (255, 255, 255))
        x1, y1, x2, y2 = d['box_xyxy']
        
        for thickness in range(3):
            draw.rectangle([x1 - thickness, y1 - thickness, x2 + thickness, y2 + thickness], outline=color)
            
        score = d.get('score', 0.0)
        label_str = f"{cname} {score:.2f}"
        bbox = draw.textbbox((x1, max(0, y1 - 20)), label_str, font=font_main)
        draw.rectangle(bbox, fill=color)
        draw.text((x1 + 2, max(0, y1 - 20)), label_str, fill=(0, 0, 0), font=font_main)

    thumb = img.copy()
    thumb.thumbnail((TILE_SIZE[0], TILE_SIZE[1] - 30), Image.Resampling.LANCZOS)

    tile = Image.new('RGB', TILE_SIZE, color=(20, 24, 28))
    tw, th = thumb.size
    ox = (TILE_SIZE[0] - tw) // 2
    oy = (TILE_SIZE[1] - 30 - th) // 2 + 25
    tile.paste(thumb, (ox, oy))

    tile_draw = ImageDraw.Draw(tile)
    relabel_flag = " [RELABELLED]" if rec['relabelled'] == 'yes' else ""
    header_text = f"{fname} ({rec['source_class']}){relabel_flag}"
    tile_draw.rectangle([0, 0, TILE_SIZE[0], 22], fill=(35, 40, 48))
    tile_draw.text((5, 3), header_text, fill=(240, 200, 100) if rec['relabelled'] == 'yes' else (220, 220, 220), font=font_small)

    footer_text = f"Action: {rec['action']} | Boxes: {rec['n_boxes_before']} -> {rec['n_boxes_after']}"
    tile_draw.text((5, TILE_SIZE[1] - 18), footer_text, fill=(100, 220, 100) if rec['action'] == 'auto_cleaned' else (255, 140, 100), font=font_small)

    return tile

def build_sheet(sampled_list, out_path):
    sheet = Image.new('RGB', (SHEET_W, SHEET_H), color=(10, 12, 14))
    for slot_idx, rec in enumerate(sampled_list):
        col = slot_idx % GRID_COLS
        row = slot_idx // GRID_COLS
        pos_x = col * TILE_SIZE[0]
        pos_y = row * TILE_SIZE[1]
        tile = draw_clean_tile(rec)
        sheet.paste(tile, (pos_x, pos_y))
    sheet.save(out_path, quality=90)
    print(f"Saved contact sheet: {out_path} (16 images)")

sheet1_path = os.path.join(CLEAN_DIR, "spot_check_auto_cleaned.jpg")
sheet2_path = os.path.join(CLEAN_DIR, "spot_check_manual_check.jpg")
build_sheet(sampled_auto, sheet1_path)
build_sheet(sampled_manual, sheet2_path)

# Also create aliases spot_check_1 and spot_check_2 for convenience
shutil.copy2(sheet1_path, os.path.join(CLEAN_DIR, "spot_check_1.jpg"))
shutil.copy2(sheet2_path, os.path.join(CLEAN_DIR, "spot_check_2.jpg"))

# 8. Output Final Report Data
total_imgs = len(os.listdir(IMAGES_OUT_DIR))
total_lbls = len(os.listdir(LABELS_OUT_DIR))

print("\n" + "="*60)
print("CLEANUP REPORT")
print("="*60)
print(f"Total image files in v2_cleaned_labels/images/: {total_imgs}")
print(f"Total label files in v2_cleaned_labels/labels/: {total_lbls}")
print(f"Counts per action:")
print(f"  auto_cleaned:  {action_counts['auto_cleaned']}")
print(f"  manual_check:  {action_counts['manual_check']}")
print(f"  manual_review: {action_counts['manual_review']}")
print(f"  Total:         {sum(action_counts.values())}")
print(f"\nType A relabelled to folder class: {relabelled_count} / {action_counts['auto_cleaned']} auto-cleaned")

print(f"\nBoxes Before vs After per Class:")
print(f"{'Class':<20} | {'Before':<10} | {'After':<10} | {'Delta':<10}")
print("-" * 55)
for cid in range(len(ALL_8_CLASSES)):
    cname = f"{ID_TO_CLASS_NAME[cid]} ({cid})"
    b_bef = boxes_before_by_class[cid]
    b_aft = boxes_after_by_class[cid]
    delta = b_aft - b_bef
    print(f"{cname:<20} | {b_bef:<10} | {b_aft:<10} | {delta:<+10}")
tot_bef = sum(boxes_before_by_class.values())
tot_aft = sum(boxes_after_by_class.values())
print(f"{'Total':<20} | {tot_bef:<10} | {tot_aft:<10} | {tot_aft - tot_bef:<+10}")

print("\nNew Source Folder Class vs Predicted Class Matrix (Box counts after cleanup):")
hdr = f"{'Source Folder':<18} | " + " | ".join(f"{c[:8]} ({i})" for i, c in enumerate(ALL_8_CLASSES)) + " | Total Boxes"
print(hdr)
print("-" * len(hdr))
for src in sorted(matrix_after.keys()):
    counts_str = " | ".join(f"{matrix_after[src][i]:<10}" for i in range(8))
    tot = sum(matrix_after[src].values())
    print(f"{src:<18} | {counts_str} | {tot:<12}")

print("="*60)

