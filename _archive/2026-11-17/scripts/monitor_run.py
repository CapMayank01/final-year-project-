import sys
import os
import csv

if len(sys.argv) < 2:
    print("Usage: monitor_run.py <run_name>")
    sys.exit(1)

run_name = sys.argv[1]
csv_path = os.path.join(r"C:\aura_train\runs", run_name, "results.csv")

if not os.path.exists(csv_path):
    print(f"results.csv not found for {run_name}")
    sys.exit(0)

with open(csv_path, "r", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

print(f"[{run_name}] Total epochs completed: {len(rows)}/100")
if rows:
    r = rows[-1]
    clean = {k.strip(): v.strip() for k, v in r.items()}
    ep = clean.get('epoch', '?')
    box = float(clean.get('train/box_loss', 0))
    cls_l = float(clean.get('train/cls_loss', 0))
    p = float(clean.get('metrics/precision(B)', 0))
    rec = float(clean.get('metrics/recall(B)', 0))
    m50 = float(clean.get('metrics/mAP50(B)', 0))
    m95 = float(clean.get('metrics/mAP50-95(B)', 0))
    print(f"  Epoch {ep:>3}: box_loss={box:.4f}, cls_loss={cls_l:.4f}, P={p:.4f}, R={rec:.4f}, mAP50={m50:.4f}, mAP50-95={m95:.4f}")

