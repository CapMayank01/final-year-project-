import os
import shutil
import random
import sys
import torch
from PIL import Image, ImageDraw, ImageFont
from transformers import pipeline

sys.stdout.reconfigure(encoding='utf-8')

# 1. Paths & Setup
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..')) # AuraMachina
PRELABEL_DIR = os.path.join(BASE_DIR, 'dataset', 'prelabel')
PILOT_DIR = os.path.join(PRELABEL_DIR, 'v1_draft_labels', 'pilot')
IMAGES_OUT_DIR = os.path.join(PILOT_DIR, 'images')
LABELS_OUT_DIR = os.path.join(PILOT_DIR, 'labels')

os.makedirs(IMAGES_OUT_DIR, exist_ok=True)
os.makedirs(LABELS_OUT_DIR, exist_ok=True)

# 2. Deterministic Sampling (Fixed Seed 0)
random.seed(0)
classes_with_data = ['spark_plug', 'carburetor', 'air_filter']
sampled_records = []

for cls_name in classes_with_data:
    folder = os.path.join(BASE_DIR, 'dataset', 'staging', cls_name)
    files = sorted([f for f in os.listdir(folder) if f.lower().endswith(('.jpg', '.jpeg', '.png'))])
    picked = random.sample(files, 15)
    for f in picked:
        sampled_records.append({
            'source_class': cls_name,
            'filename': f,
            'src_path': os.path.join(folder, f),
            'dst_path': os.path.join(IMAGES_OUT_DIR, f),
            'lbl_path': os.path.join(LABELS_OUT_DIR, os.path.splitext(f)[0] + '.txt')
        })

print(f"Total images sampled: {len(sampled_records)} (15 per class from spark_plug, carburetor, air_filter)")

# Copy images to dataset/prelabel/pilot/images/
for rec in sampled_records:
    shutil.copy2(rec['src_path'], rec['dst_path'])

print(f"Copied all {len(sampled_records)} images to {IMAGES_OUT_DIR}")

# 3. Model & Pipeline Initialization
# Open-vocabulary detector IDEA-Research/grounding-dino-tiny
device_id = 0 if torch.cuda.is_available() else -1
print(f"Loading IDEA-Research/grounding-dino-tiny on device: {'cuda:0' if device_id == 0 else 'cpu'}")

try:
    detector = pipeline(
        task="zero-shot-object-detection",
        model="IDEA-Research/grounding-dino-tiny",
        device=device_id
    )
except Exception as e:
    print(f"Error loading on GPU: {e}. Falling back to CPU...")
    detector = pipeline(
        task="zero-shot-object-detection",
        model="IDEA-Research/grounding-dino-tiny",
        device=-1
    )

# Candidate queries with trailing dot as required by Grounding DINO tokenization
# Frozen IDs:
# 0: spark plug
# 1: carburetor
# 2: air filter box
candidate_queries = ['spark plug.', 'carburetor.', 'air filter box.']
query_to_class_id = {
    'spark plug.': 0,
    'carburetor.': 1,
    'air filter box.': 2
}
class_id_to_name = {
    0: 'spark plug',
    1: 'carburetor',
    2: 'air filter box'
}

# 4. Box utilities & NMS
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
    # Class-agnostic NMS to resolve overlapping detections across classes & duplicates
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

# 5. Run Inference
# Selected score threshold: 0.35
# Rationale: Strike an effective balance for human-review draft labelling — eliminates weak background
# artifacts and spurious low-confidence noise (<0.30) while preserving true mechanical component candidates.
SCORE_THRESHOLD = 0.35

all_detections = {}
images_with_boxes = 0
boxes_per_class = {0: 0, 1: 0, 2: 0}
no_detection_images = []
cpu_fallback_images = []

for idx, rec in enumerate(sampled_records):
    img_path = rec['src_path']
    try:
        img = Image.open(img_path).convert('RGB')
    except Exception as e:
        print(f"Error opening image {img_path}: {e}")
        continue
    
    w, h = img.size
    
    try:
        raw_results = detector(img, candidate_labels=candidate_queries, threshold=SCORE_THRESHOLD)
    except torch.cuda.OutOfMemoryError:
        print(f"CUDA OOM on {rec['filename']}! Falling back to CPU for this image.")
        cpu_fallback_images.append(rec['filename'])
        torch.cuda.empty_cache()
        cpu_detector = pipeline(task="zero-shot-object-detection", model="IDEA-Research/grounding-dino-tiny", device=-1)
        raw_results = cpu_detector(img, candidate_labels=candidate_queries, threshold=SCORE_THRESHOLD)

    # Format detections
    parsed_dets = []
    for r in raw_results:
        cid = query_to_class_id[r['label']]
        b = r['box'] # dict: xmin, ymin, xmax, ymax (absolute pixels)
        parsed_dets.append({
            'class_id': cid,
            'class_name': class_id_to_name[cid],
            'score': float(r['score']),
            'box_xyxy': [float(b['xmin']), float(b['ymin']), float(b['xmax']), float(b['ymax'])]
        })

    # Apply NMS
    final_dets = apply_nms(parsed_dets, iou_thresh=0.5)
    all_detections[rec['filename']] = {
        'img': img,
        'detections': final_dets,
        'source_class': rec['source_class']
    }

    # Write YOLO label file
    # Format: class_id cx cy w h (all normalized [0, 1])
    with open(rec['lbl_path'], 'w', encoding='utf-8') as f_lbl:
        for d in final_dets:
            xmin, ymin, xmax, ymax = d['box_xyxy']
            # clip to image boundaries
            xmin = max(0.0, min(float(w), xmin))
            xmax = max(0.0, min(float(w), xmax))
            ymin = max(0.0, min(float(h), ymin))
            ymax = max(0.0, min(float(h), ymax))
            
            box_w = xmax - xmin
            box_h = ymax - ymin
            cx = xmin + box_w / 2.0
            cy = ymin + box_h / 2.0
            
            # normalize
            norm_cx = cx / w
            norm_cy = cy / h
            norm_w = box_w / w
            norm_h = box_h / h
            
            f_lbl.write(f"{d['class_id']} {norm_cx:.6f} {norm_cy:.6f} {norm_w:.6f} {norm_h:.6f}\n")
            boxes_per_class[d['class_id']] += 1

    if len(final_dets) > 0:
        images_with_boxes += 1
    else:
        no_detection_images.append(rec['filename'])

print(f"\nInference complete:")
print(f"  Images with >= 1 detection: {images_with_boxes} / {len(sampled_records)}")
print(f"  Boxes per class: spark_plug (0): {boxes_per_class[0]}, carburetor (1): {boxes_per_class[1]}, air_filter_box (2): {boxes_per_class[2]}")
print(f"  Zero detection images ({len(no_detection_images)}): {no_detection_images}")

# 6. Generate Contact Sheets
# 3 contact sheets: dataset/prelabel/pilot_preview_1.jpg, pilot_preview_2.jpg, pilot_preview_3.jpg
# 16 images each in a 4x4 grid.
# Total images = 45 -> 16 on sheet 1, 16 on sheet 2, 13 on sheet 3.
CLASS_COLORS = {
    0: (0, 200, 255),    # spark plug: Cyan / Light Blue
    1: (50, 220, 50),    # carburetor: Lime Green
    2: (255, 140, 0),    # air filter box: Orange
}

TILE_SIZE = (400, 400)
GRID_COLS = 4
GRID_ROWS = 4
SHEET_W = GRID_COLS * TILE_SIZE[0]
SHEET_H = GRID_ROWS * TILE_SIZE[1]

# Try to load a nice font, fallback to default
try:
    font_main = ImageFont.truetype("arial.ttf", 15)
    font_small = ImageFont.truetype("arial.ttf", 12)
except Exception:
    font_main = ImageFont.load_default()
    font_small = ImageFont.load_default()

def draw_annotated_tile(rec, info):
    img = info['img'].copy()
    draw = ImageDraw.Draw(img)
    w, h = img.size
    
    for d in info['detections']:
        cid = d['class_id']
        color = CLASS_COLORS[cid]
        x1, y1, x2, y2 = d['box_xyxy']
        
        # Draw box outline
        for thickness in range(3):
            draw.rectangle([x1 - thickness, y1 - thickness, x2 + thickness, y2 + thickness], outline=color)
            
        # Draw label banner
        label_str = f"{d['class_name']} {d['score']:.2f}"
        # text bounding box
        bbox = draw.textbbox((x1, max(0, y1 - 20)), label_str, font=font_main)
        draw.rectangle(bbox, fill=color)
        draw.text((x1 + 2, max(0, y1 - 20)), label_str, fill=(0, 0, 0), font=font_main)
        
    # Resize thumbnail to TILE_SIZE preserving aspect ratio with black background
    thumb = img.copy()
    thumb.thumbnail((TILE_SIZE[0], TILE_SIZE[1] - 30), Image.Resampling.LANCZOS)
    
    tile = Image.new('RGB', TILE_SIZE, color=(20, 24, 28))
    # center thumbnail
    tw, th = thumb.size
    ox = (TILE_SIZE[0] - tw) // 2
    oy = (TILE_SIZE[1] - 30 - th) // 2 + 25
    tile.paste(thumb, (ox, oy))
    
    tile_draw = ImageDraw.Draw(tile)
    # Header banner with filename and source class
    header_text = f"{rec['filename']} ({rec['source_class']})"
    tile_draw.rectangle([0, 0, TILE_SIZE[0], 22], fill=(35, 40, 48))
    tile_draw.text((5, 3), header_text, fill=(220, 220, 220), font=font_small)
    
    # Footer detection summary
    det_summary = f"Dets: {len(info['detections'])}"
    if len(info['detections']) == 0:
        det_summary += " [NO DETECTIONS]"
    tile_draw.text((5, TILE_SIZE[1] - 18), det_summary, fill=(255, 100, 100) if len(info['detections']) == 0 else (150, 220, 150), font=font_small)
    
    return tile

def make_empty_tile(index, text=""):
    tile = Image.new('RGB', TILE_SIZE, color=(15, 18, 20))
    draw = ImageDraw.Draw(tile)
    draw.rectangle([0, 0, TILE_SIZE[0], 22], fill=(25, 30, 35))
    draw.text((10, 4), f"Slot {index+1} - Empty", fill=(100, 100, 100), font=font_small)
    draw.text((TILE_SIZE[0]//4, TILE_SIZE[1]//2), text, fill=(80, 80, 80), font=font_main)
    return tile

# Chunk 45 images into 3 sheets of up to 16 images each
sheet_chunks = [
    sampled_records[0:16],   # sheet 1 (16 images)
    sampled_records[16:32],  # sheet 2 (16 images)
    sampled_records[32:45]   # sheet 3 (13 images)
]

for sheet_idx, chunk in enumerate(sheet_chunks):
    sheet = Image.new('RGB', (SHEET_W, SHEET_H), color=(10, 12, 14))
    
    for slot_idx in range(16):
        col = slot_idx % GRID_COLS
        row = slot_idx // GRID_COLS
        pos_x = col * TILE_SIZE[0]
        pos_y = row * TILE_SIZE[1]
        
        if slot_idx < len(chunk):
            rec = chunk[slot_idx]
            info = all_detections[rec['filename']]
            tile = draw_annotated_tile(rec, info)
        else:
            tile = make_empty_tile(slot_idx, text="(End of Pilot Sample)")
            
        sheet.paste(tile, (pos_x, pos_y))
        
    out_sheet_path = os.path.join(PILOT_DIR, f"pilot_preview_{sheet_idx + 1}.jpg")
    sheet.save(out_sheet_path, quality=90)
    print(f"Saved contact sheet {sheet_idx + 1}: {out_sheet_path} ({len(chunk)} images)")

print("\nPilot auto-labelling completed successfully.")
