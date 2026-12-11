import os
from collections import defaultdict, Counter

YOLO_DIR = 'dataset/yolo_draft'
classes = ['spark_plug', 'carburetor', 'air_filter', 'exhaust', 'drive_chain', 'battery']
splits = ['train', 'val', 'test']

img_counts = {s: Counter() for s in splits}
box_counts = {s: Counter() for s in splits}
all_cids = set()

for s in splits:
    img_dir = os.path.join(YOLO_DIR, 'images', s)
    lbl_dir = os.path.join(YOLO_DIR, 'labels', s)
    for f in os.listdir(img_dir):
        if not f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
            continue
        cname = 'unknown'
        for c in classes:
            if f.startswith(c):
                cname = c
                break
        img_counts[s][cname] += 1
        
        lbl_f = os.path.splitext(f)[0] + '.txt'
        lbl_p = os.path.join(lbl_dir, lbl_f)
        if os.path.exists(lbl_p):
            with open(lbl_p, 'r') as lf:
                for line in lf:
                    p = line.strip().split()
                    if p:
                        cid = int(p[0])
                        all_cids.add(cid)
                        box_counts[s][classes[cid]] += 1

print('All class IDs found:', sorted(list(all_cids)))
print('\nImage Counts:')
for c in classes:
    tr = img_counts['train'][c]
    va = img_counts['val'][c]
    te = img_counts['test'][c]
    print(f"{c:<12}: train={tr} val={va} test={te} total={tr+va+te}")
print('Totals:', {s: sum(img_counts[s].values()) for s in splits})

print('\nBox Counts:')
for c in classes:
    tr = box_counts['train'][c]
    va = box_counts['val'][c]
    te = box_counts['test'][c]
    print(f"{c:<12}: train={tr} val={va} test={te} total={tr+va+te}")
print('Totals:', {s: sum(box_counts[s].values()) for s in splits})

# Low res count from manifest
import csv
manifest_low_res = Counter()
with open('dataset/manifest.csv', 'r') as f:
    for row in csv.DictReader(f):
        if row.get('class') in classes:
            flags = row.get('flags', '').split(';')
            if 'low_res' in flags or 'low_res_test' in flags:
                manifest_low_res[row['class']] += 1
print('\nLow-res counts in manifest:')
for c in classes:
    print(f"{c:<12}: {manifest_low_res[c]}")

