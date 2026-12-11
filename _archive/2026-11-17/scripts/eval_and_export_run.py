import os
import sys
import csv
import re
from ultralytics import YOLO

sys.stdout.reconfigure(encoding='utf-8')

if len(sys.argv) < 3:
    print("Usage: eval_and_export_run.py <run_name> <data_yaml_path>")
    sys.exit(1)

run_name = sys.argv[1]
data_yaml_path = sys.argv[2]

RUN_DIR = os.path.join(r"C:\aura_train\runs", run_name)
BEST_PT = os.path.join(RUN_DIR, "weights", "best.pt")
LOG_PATH = os.path.join(r"C:\aura_train\runs", f"{run_name}.log")

print("=" * 70)
print(f"EVALUATING & EXPORTING RUN: {run_name}")
print("=" * 70)

if not os.path.exists(BEST_PT):
    print(f"Error: {BEST_PT} not found!")
    sys.exit(1)

# Determine best epoch and training time
results_csv = os.path.join(RUN_DIR, "results.csv")
best_epoch = None
best_map50 = -1.0
best_map50_95 = -1.0
total_epochs = 0

if os.path.exists(results_csv):
    with open(results_csv, "r", encoding="utf-8") as f:
        reader = list(csv.DictReader(f))
        total_epochs = len(reader)
        for row in reader:
            clean_row = {k.strip(): v.strip() for k, v in row.items()}
            ep = int(clean_row['epoch'])
            m50 = float(clean_row['metrics/mAP50(B)'])
            m50_95 = float(clean_row['metrics/mAP50-95(B)'])
            if m50_95 > best_map50_95:
                best_map50_95 = m50_95
                best_map50 = m50
                best_epoch = ep

training_time_str = "unknown"
if os.path.exists(LOG_PATH):
    with open(LOG_PATH, "r", encoding="utf-8", errors="ignore") as f:
        text = f.read()
    m = re.findall(r'(\d+ epochs completed in [0-9\.]+ hours|\d+ epochs completed in [0-9\.]+ minutes)', text)
    if m:
        training_time_str = m[-1]

print(f"Total Epochs: {total_epochs}")
print(f"Best Epoch: {best_epoch} (mAP50={best_map50:.4f}, mAP50-95={best_map50_95:.4f})")
print(f"Training Time: {training_time_str}")

# Run validation on val split only
model = YOLO(BEST_PT)
metrics = model.val(data=data_yaml_path, split="val", batch=8, imgsz=640, plots=True, workers=0)

CLASS_NAMES = ['spark_plug', 'carburetor', 'air_filter', 'exhaust', 'drive_chain', 'battery']

overall_p = metrics.box.mp
overall_r = metrics.box.mr
overall_map50 = metrics.box.map50
overall_map50_95 = metrics.box.map

print("\n" + "=" * 80)
print(f"VALIDATION METRICS for {run_name} (val split only)")
print("=" * 80)
print(f"{'Class':<16} | {'Precision':<12} | {'Recall':<12} | {'mAP50':<12} | {'mAP50-95':<12}")
print("-" * 80)

class_indices = metrics.box.ap_class_index
p_per_class = metrics.box.p
r_per_class = metrics.box.r
map50_per_class = metrics.box.ap50
map_per_class = metrics.box.all_ap.mean(axis=1) if hasattr(metrics.box, 'all_ap') else metrics.box.ap

per_class_summary = {}
for i, cid in enumerate(class_indices):
    cname = CLASS_NAMES[cid]
    cp = p_per_class[i]
    cr = r_per_class[i]
    cmap50 = map50_per_class[i]
    cmap = map_per_class[i]
    per_class_summary[cname] = (cp, cr, cmap50, cmap)
    print(f"{cname:<16} | {cp:<12.4f} | {cr:<12.4f} | {cmap50:<12.4f} | {cmap:<12.4f}")

print("-" * 80)
print(f"{'all (overall)':<16} | {overall_p:<12.4f} | {overall_r:<12.4f} | {overall_map50:<12.4f} | {overall_map50_95:<12.4f}")
print("=" * 80)

# Export sanity ONNX
print(f"\nExporting ONNX for {run_name} (imgsz=640, opset=12)...")
onnx_path = model.export(format="onnx", imgsz=640, opset=12)
print(f"Exported ONNX: {onnx_path}")

import onnx
onnx_model = onnx.load(onnx_path)
output_shapes = []
for out in onnx_model.graph.output:
    shape = [d.dim_value if d.dim_value > 0 else d.dim_param for d in out.type.tensor_type.shape.dim]
    output_shapes.append((out.name, shape))

primary_out_shape = output_shapes[0][1] if output_shapes else None
print(f"ONNX Output Tensor: {output_shapes[0][0]}, Shape: {primary_out_shape}")

# Append to RUNLOG.md
runlog_path = r"E:\desktop1\ml\AuraMachina\dataset\RUNLOG.md"
with open(runlog_path, "a", encoding="utf-8") as rf:
    rf.write(f"- 2026-10-31T23:59:00+05:30 [EVAL] {run_name}: Best Epoch={best_epoch}, Time={training_time_str}, Val mAP50={overall_map50:.4f}, mAP50-95={overall_map50_95:.4f}, P={overall_p:.4f}, R={overall_r:.4f}, ONNX shape={primary_out_shape}.\n")

