import os
import shutil
import random
import sys
import time
import json
import gc
import torch
from PIL import Image, ImageDraw, ImageFont
from transformers import pipeline

sys.stdout.reconfigure(encoding='utf-8')

# 1. Directories & Setup
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..')) # AuraMachina
STAGING_DIR = os.path.join(BASE_DIR, 'dataset', 'staging')
PRELABEL_DIR = os.path.join(BASE_DIR, 'dataset', 'prelabel')
FULL_DIR = os.path.join(PRELABEL_DIR, 'v1_draft_labels')
IMAGES_OUT_DIR = os.path.join(FULL_DIR, 'images')
LABELS_OUT_DIR = os.path.join(FULL_DIR, 'labels')
CHECKPOINT_FILE = os.path.join(FULL_DIR, 'detections_checkpoint.jsonl')
DATA_YAML_PATH = os.path.join(FULL_DIR, 'data.yaml')
CSV_OUT_PATH = os.path.join(FULL_DIR, 'review_priority.csv')

os.makedirs(IMAGES_OUT_DIR, exist_ok=True)
os.makedirs(LABELS_OUT_DIR, exist_ok=True)

# 2. Frozen Class Configuration & Settings
# Frozen classes (ordered 0 to 7):
# 0: spark_plug, 1: carburetor, 2: air_filter, 3: exhaust, 4: clutch, 5: drive_chain, 6: cdi_unit, 7: battery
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

candidate_queries = ['spark plug.', 'carburetor.', 'air filter box.', 'exhaust pipe.', 'drive chain.', 'battery.']
query_to_class_id = {
    'spark plug.': 0,
    'carburetor.': 1,
    'air filter box.': 2,
    'exhaust pipe.': 3,
    'drive chain.': 5,
    'battery.': 7
}
class_id_to_name = {
    0: 'spark_plug',
    1: 'carburetor',
    2: 'air_filter',
    3: 'exhaust',
    4: 'clutch',
    5: 'drive_chain',
    6: 'cdi_unit',
    7: 'battery'
}

SCORE_THRESHOLD = 0.35
NMS_IOU_THRESHOLD = 0.5

# 3. Collect all images in dataset/staging
staging_folders = sorted(os.listdir(STAGING_DIR))
all_staging_images = []

for folder_name in staging_folders:
    folder_path = os.path.join(STAGING_DIR, folder_name)
    if not os.path.isdir(folder_path):
        continue
    files = sorted([f for f in os.listdir(folder_path) if f.lower().endswith(('.jpg', '.jpeg', '.png'))])
    for f in files:
        all_staging_images.append({
            'source_folder_class': folder_name,
            'filename': f,
            'src_path': os.path.join(folder_path, f),
            'dst_img_path': os.path.join(IMAGES_OUT_DIR, f),
            'dst_lbl_path': os.path.join(LABELS_OUT_DIR, os.path.splitext(f)[0] + '.txt')
        })

total_images = len(all_staging_images)
print(f"Total images found in dataset/staging: {total_images} across {len(staging_folders)} folders.")
for folder_name in staging_folders:
    p = os.path.join(STAGING_DIR, folder_name)
    if os.path.isdir(p):
        cnt = len([x for x in os.listdir(p) if x.lower().endswith(('.jpg', '.jpeg', '.png'))])
        print(f"  {folder_name}: {cnt}")

# 4. Box Utilities & NMS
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

def apply_nms(detections, iou_thresh=0.5):
    # Class-agnostic NMS
    sorted_dets = sorted(detections, key=lambda x: x['score'], reverse=True)
    kept = []
    for d in sorted_dets:
        discard = False
        for k in kept:
            if box_iou(d['box_xyxy'], k['box_xyxy']) > iou_thresh:
                discard = True
                break
        if not discard:
            kept.append(d)
    return kept

# 5. Load Resumption Checkpoint if exists
existing_results = {}
if os.path.exists(CHECKPOINT_FILE):
    print(f"Found existing checkpoint file: {CHECKPOINT_FILE}")
    with open(CHECKPOINT_FILE, 'r', encoding='utf-8') as f_chk:
        for line in f_chk:
            line = line.strip()
            if line:
                try:
                    data = json.loads(line)
                    existing_results[data['filename']] = data
                except Exception:
                    pass
    print(f"Loaded {len(existing_results)} existing records from checkpoint.")

# 6. Initialize Model
device_id = 0 if torch.cuda.is_available() else -1
print(f"Loading IDEA-Research/grounding-dino-tiny on device: {'cuda:0' if device_id == 0 else 'cpu'}")

detector = pipeline(
    task="zero-shot-object-detection",
    model="IDEA-Research/grounding-dino-tiny",
    device=device_id
)

# 7. Main Inference Loop
start_time = time.time()
failures = []
processed_this_run = 0

# Open checkpoint file in append mode
f_chk = open(CHECKPOINT_FILE, 'a', encoding='utf-8')

for idx, rec in enumerate(all_staging_images):
    fname = rec['filename']
    dst_img = rec['dst_img_path']
    dst_lbl = rec['dst_lbl_path']

    # Check if already completed
    if fname in existing_results and os.path.exists(dst_img) and os.path.exists(dst_lbl):
        continue

    # Copy image if not already copied
    if not os.path.exists(dst_img):
        shutil.copy2(rec['src_path'], dst_img)

    try:
        img = Image.open(rec['src_path']).convert('RGB')
        w, h = img.size
    except Exception as e:
        err_msg = f"Failed to open image {rec['src_path']}: {e}"
        print(err_msg, flush=True)
        failures.append({'filename': fname, 'error': err_msg})
        continue

    # Run detection
    try:
        raw_results = detector(img, candidate_labels=candidate_queries, threshold=SCORE_THRESHOLD)
    except torch.cuda.OutOfMemoryError:
        print(f"CUDA OOM on {fname}! Running on CPU...", flush=True)
        torch.cuda.empty_cache()
        gc.collect()
        cpu_detector = pipeline(task="zero-shot-object-detection", model="IDEA-Research/grounding-dino-tiny", device=-1)
        raw_results = cpu_detector(img, candidate_labels=candidate_queries, threshold=SCORE_THRESHOLD)
    except Exception as e:
        err_msg = f"Detection failed on {fname}: {e}"
        print(err_msg, flush=True)
        failures.append({'filename': fname, 'error': err_msg})
        # Write empty label file on failure so it's not skipped
        with open(dst_lbl, 'w', encoding='utf-8') as f_l:
            pass
        continue

    # Parse and filter boxes
    parsed_dets = []
    for r in raw_results:
        cid = query_to_class_id[r['label']]
        b = r['box'] # xmin, ymin, xmax, ymax
        parsed_dets.append({
            'class_id': cid,
            'class_name': class_id_to_name[cid],
            'score': float(r['score']),
            'box_xyxy': [float(b['xmin']), float(b['ymin']), float(b['xmax']), float(b['ymax'])]
        })

    # Apply class-agnostic NMS
    final_dets = apply_nms(parsed_dets, iou_thresh=NMS_IOU_THRESHOLD)

    # Write YOLO label file with clamping and dropping degenerate boxes
    valid_dets = []
    with open(dst_lbl, 'w', encoding='utf-8') as f_out:
        for d in final_dets:
            x1, y1, x2, y2 = d['box_xyxy']
            # Clamp to [0, w] and [0, h]
            x1 = max(0.0, min(float(w), x1))
            x2 = max(0.0, min(float(w), x2))
            y1 = max(0.0, min(float(h), y1))
            y2 = max(0.0, min(float(h), y2))

            bw = x2 - x1
            bh = y2 - y1

            # Drop degenerate boxes
            if bw <= 0.0 or bh <= 0.0:
                continue

            cx = x1 + bw / 2.0
            cy = y1 + bh / 2.0

            norm_cx = max(0.0, min(1.0, cx / w))
            norm_cy = max(0.0, min(1.0, cy / h))
            norm_w = max(0.0, min(1.0, bw / w))
            norm_h = max(0.0, min(1.0, bh / h))

            f_out.write(f"{d['class_id']} {norm_cx:.6f} {norm_cy:.6f} {norm_w:.6f} {norm_h:.6f}\n")
            valid_dets.append({
                'class_id': d['class_id'],
                'class_name': d['class_name'],
                'score': d['score'],
                'box_xyxy': [x1, y1, x2, y2],
                'yolo_norm': [norm_cx, norm_cy, norm_w, norm_h]
            })

    # Record detection entry
    scores = [d['score'] for d in valid_dets]
    rec_result = {
        'filename': fname,
        'source_folder_class': rec['source_folder_class'],
        'n_boxes': len(valid_dets),
        'min_score': min(scores) if scores else None,
        'max_score': max(scores) if scores else None,
        'detections': valid_dets
    }
    existing_results[fname] = rec_result

    # Flush to checkpoint
    f_chk.write(json.dumps(rec_result) + '\n')
    f_chk.flush()

    processed_this_run += 1
    total_completed = len(existing_results)

    # Periodic progress report and GPU memory release every 25 images
    if total_completed % 25 == 0 or total_completed == total_images:
        elapsed = time.time() - start_time
        pct = (total_completed / total_images) * 100.0
        rate = processed_this_run / elapsed if elapsed > 0 else 0
        rem_sec = (total_images - total_completed) / rate if rate > 0 else 0
        print(f"[Progress] {total_completed}/{total_images} ({pct:.1f}%) | Elapsed: {elapsed:.1f}s | Est remaining: {rem_sec:.1f}s | GPU mem allocated: {torch.cuda.memory_allocated() / (1024**2):.1f} MB", flush=True)
        # Release GPU memory cache
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            gc.collect()

f_chk.close()
total_time = time.time() - start_time
print(f"\nAll images processed in {total_time:.1f}s ({total_time/60.0:.2f} mins).")

# 8. Write dataset/prelabel/full/data.yaml
with open(DATA_YAML_PATH, 'w', encoding='utf-8') as f_yaml:
    f_yaml.write("path: " + FULL_DIR.replace("\\", "/") + "\n")
    f_yaml.write("train: images\n")
    f_yaml.write("val: images\n")
    f_yaml.write("test: images\n\n")
    f_yaml.write(f"nc: {len(ALL_8_CLASSES)}\n")
    f_yaml.write("names:\n")
    for cid, cname in enumerate(ALL_8_CLASSES):
        f_yaml.write(f"  {cid}: {cname}\n")

print(f"Wrote data.yaml to {DATA_YAML_PATH}")

# 9. Write dataset/prelabel/full/review_priority.csv
# Sort criteria: "Sort with the images most likely to be wrong first (no boxes, then lowest min_score, then more than 4 boxes)."
# Tier 0: n_boxes == 0
# Tier 1: sorted by min_score ascending (lowest min_score first), with ties/secondary broken by (n_boxes > 4) first
records_for_csv = list(existing_results.values())

def get_sort_key(r):
    n = r['n_boxes']
    if n == 0:
        return (0, 0.0, 0)
    ms = r['min_score'] if r['min_score'] is not None else 1.0
    gt4 = 0 if n > 4 else 1  # 0 comes before 1, prioritizing n > 4
    return (1, round(ms, 4), gt4, n)

records_for_csv.sort(key=get_sort_key)

with open(CSV_OUT_PATH, 'w', encoding='utf-8') as f_csv:
    f_csv.write("file,source_folder_class,n_boxes,min_score,max_score\n")
    for r in records_for_csv:
        ms_str = f"{r['min_score']:.4f}" if r['min_score'] is not None else ""
        max_s_str = f"{r['max_score']:.4f}" if r['max_score'] is not None else ""
        f_csv.write(f"{r['filename']},{r['source_folder_class']},{r['n_boxes']},{ms_str},{max_s_str}\n")

print(f"Wrote review_priority.csv to {CSV_OUT_PATH} ({len(records_for_csv)} rows).")

# 10. Generate 3 Contact Sheets (spot_check_1..3.jpg)
# 16 randomly chosen images (seed 1) with boxes and class names drawn:
random.seed(1)
all_filenames = sorted(existing_results.keys())
sampled_48 = random.sample(all_filenames, 48)

CLASS_COLORS = {
    0: (0, 200, 255),    # spark_plug: Cyan / Light Blue
    1: (50, 220, 50),    # carburetor: Lime Green
    2: (255, 140, 0),    # air_filter: Bright Orange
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

def draw_spot_check_tile(fname):
    info = existing_results[fname]
    img_path = os.path.join(IMAGES_OUT_DIR, fname)
    try:
        img = Image.open(img_path).convert('RGB')
    except Exception:
        img = Image.new('RGB', TILE_SIZE, color=(30, 30, 30))
    
    draw = ImageDraw.Draw(img)
    w, h = img.size
    
    for d in info['detections']:
        cid = d['class_id']
        color = CLASS_COLORS.get(cid, (255, 255, 255))
        x1, y1, x2, y2 = d['box_xyxy']
        
        # Draw box outline (3px)
        for thickness in range(3):
            draw.rectangle([x1 - thickness, y1 - thickness, x2 + thickness, y2 + thickness], outline=color)
            
        # Draw label banner
        label_str = f"{d['class_name']} {d['score']:.2f}"
        bbox = draw.textbbox((x1, max(0, y1 - 20)), label_str, font=font_main)
        draw.rectangle(bbox, fill=color)
        draw.text((x1 + 2, max(0, y1 - 20)), label_str, fill=(0, 0, 0), font=font_main)

    # Resize thumbnail to TILE_SIZE
    thumb = img.copy()
    thumb.thumbnail((TILE_SIZE[0], TILE_SIZE[1] - 30), Image.Resampling.LANCZOS)

    tile = Image.new('RGB', TILE_SIZE, color=(20, 24, 28))
    tw, th = thumb.size
    ox = (TILE_SIZE[0] - tw) // 2
    oy = (TILE_SIZE[1] - 30 - th) // 2 + 25
    tile.paste(thumb, (ox, oy))

    tile_draw = ImageDraw.Draw(tile)
    header_text = f"{fname} ({info['source_folder_class']})"
    tile_draw.rectangle([0, 0, TILE_SIZE[0], 22], fill=(35, 40, 48))
    tile_draw.text((5, 3), header_text, fill=(220, 220, 220), font=font_small)

    det_summary = f"Dets: {info['n_boxes']}"
    if info['n_boxes'] == 0:
        det_summary += " [NO DETECTIONS]"
    tile_draw.text((5, TILE_SIZE[1] - 18), det_summary, fill=(255, 100, 100) if info['n_boxes'] == 0 else (150, 220, 150), font=font_small)

    return tile

for sheet_idx in range(3):
    sheet = Image.new('RGB', (SHEET_W, SHEET_H), color=(10, 12, 14))
    chunk_fnames = sampled_48[sheet_idx * 16 : (sheet_idx + 1) * 16]
    for slot_idx, fname in enumerate(chunk_fnames):
        col = slot_idx % GRID_COLS
        row = slot_idx // GRID_COLS
        pos_x = col * TILE_SIZE[0]
        pos_y = row * TILE_SIZE[1]
        tile = draw_spot_check_tile(fname)
        sheet.paste(tile, (pos_x, pos_y))

    out_sheet_path = os.path.join(FULL_DIR, f"spot_check_{sheet_idx + 1}.jpg")
    sheet.save(out_sheet_path, quality=90)
    print(f"Saved contact sheet: {out_sheet_path} (16 images)")

# 11. Verification & Statistics Computation
total_imgs = len(os.listdir(IMAGES_OUT_DIR))
total_lbls = len(os.listdir(LABELS_OUT_DIR))

zero_box_count = sum(1 for r in existing_results.values() if r['n_boxes'] == 0)
gt_4_box_count = sum(1 for r in existing_results.values() if r['n_boxes'] > 4)

CLASS_NAMES = [
    'spark_plug', 'carburetor', 'air_filter', 'exhaust',
    'clutch', 'drive_chain', 'cdi_unit', 'battery'
]

boxes_per_class = {i: 0 for i in range(8)}
# Confusion / Co-occurrence matrix: source_folder_class vs predicted class
source_classes = sorted(list(set(r['source_folder_class'] for r in existing_results.values())))
matrix = {src: {i: 0 for i in range(8)} for src in source_classes}

for r in existing_results.values():
    src = r['source_folder_class']
    for d in r['detections']:
        cid = d['class_id']
        boxes_per_class[cid] += 1
        matrix[src][cid] += 1

print("\n" + "="*50)
print("FINAL RUN SUMMARY & VERIFICATION")
print("="*50)
print(f"Total image files in images/: {total_imgs}")
print(f"Total label files in labels/: {total_lbls}")
print(f"Images with 0 boxes: {zero_box_count}")
print(f"Images with > 4 boxes: {gt_4_box_count}")
print(f"Boxes per class:")
for cid, name in enumerate(CLASS_NAMES):
    print(f"  Class {cid} ({name}): {boxes_per_class[cid]}")
print(f"  Total boxes: {sum(boxes_per_class.values())}")
print("\nSource Folder Class vs Predicted Class Matrix (Box counts):")
hdr = f"{'Source Folder':<18} | " + " | ".join(f"{c[:8]} ({i})" for i, c in enumerate(CLASS_NAMES)) + " | Total Boxes"
print(hdr)
print("-" * len(hdr))
for src in source_classes:
    counts_str = " | ".join(f"{matrix[src][i]:<10}" for i in range(8))
    tot = sum(matrix[src].values())
    print(f"{src:<18} | {counts_str} | {tot:<12}")

print(f"\nFailures: {len(failures)}")
for f in failures:
    print(f"  {f['filename']}: {f['error']}")

print(f"Total execution time: {total_time:.1f}s ({total_time/60.0:.2f} mins)")
print("="*50)

