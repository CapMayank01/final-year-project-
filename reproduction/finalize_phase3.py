"""
Finalize Phase 3 Deliverables:
1. Export ONNX (opset 12, imgsz 640).
2. Inspect ONNX output shape & benchmark ONNX Runtime CPU forward pass.
3. Copy weights to dataset/models/ with dated names.
4. Generate 24-image qualitative contact sheet (seen_in_training_preview.jpg).
"""
import os
import sys
import time
import shutil
import cv2
import numpy as np
from pathlib import Path

def main():
    project_root = Path(__file__).resolve().parent.parent
    run_dir = Path(r"C:\aura_train\runs\aura_v1_full")
    weights_dir = run_dir / "weights"
    best_pt = weights_dir / "best.pt"
    last_pt = weights_dir / "last.pt"

    if not best_pt.exists():
        print(f"Error: {best_pt} not found!")
        sys.exit(1)

    print("=== STEP 1: EXPORT ONNX ===")
    from ultralytics import YOLO
    model = YOLO(str(best_pt))
    onnx_path_str = model.export(format="onnx", opset=12, imgsz=640)
    best_onnx = Path(onnx_path_str)
    print(f"ONNX exported to: {best_onnx}")

    print("=== STEP 2: INSPECT ONNX & RUN ONNX RUNTIME CPU FORWARD PASS ===")
    import onnx
    import onnxruntime as ort

    onnx_model = onnx.load(str(best_onnx))
    output_info = []
    for out in onnx_model.graph.output:
        shape = [dim.dim_value if dim.dim_value > 0 else dim.dim_param for dim in out.type.tensor_type.shape.dim]
        output_info.append((out.name, shape))
        print(f"ONNX Output Tensor: {out.name}, Shape: {shape}")

    session = ort.InferenceSession(str(best_onnx), providers=["CPUExecutionProvider"])
    dummy_input = np.zeros((1, 3, 640, 640), dtype=np.float32)
    input_name = session.get_inputs()[0].name

    # Warmup
    for _ in range(3):
        _ = session.run(None, {input_name: dummy_input})

    # Benchmark 10 passes
    start_t = time.perf_counter()
    iterations = 10
    for _ in range(iterations):
        _ = session.run(None, {input_name: dummy_input})
    end_t = time.perf_counter()
    cpu_latency_ms = ((end_t - start_t) / iterations) * 1000.0
    print(f"ONNX Runtime CPU Inference Latency (batch=1, imgsz=640): {cpu_latency_ms:.2f} ms")

    print("=== STEP 3: COPY WEIGHTS TO dataset/models/ ===")
    models_dir = project_root / "dataset" / "models"
    models_dir.mkdir(parents=True, exist_ok=True)

    date_tag = "20261101"
    dest_best_pt = models_dir / f"aura_v1_full_{date_tag}_best.pt"
    dest_best_onnx = models_dir / f"aura_v1_full_{date_tag}_best.onnx"
    dest_last_pt = models_dir / f"aura_v1_full_{date_tag}_last.pt"

    shutil.copy2(best_pt, dest_best_pt)
    shutil.copy2(best_onnx, dest_best_onnx)
    if last_pt.exists():
        shutil.copy2(last_pt, dest_last_pt)
    print(f"Copied weights to:\n  {dest_best_pt}\n  {dest_best_onnx}\n  {dest_last_pt}")

    print("=== STEP 4: GENERATE QUALITATIVE CONTACT SHEET (24 seen-in-training images) ===")
    # Classes: 0: spark_plug, 1: carburetor, 2: air_filter, 3: exhaust, 4: drive_chain, 5: battery
    class_names = ['spark_plug', 'carburetor', 'air_filter', 'exhaust', 'drive_chain', 'battery']
    train_images_dir = project_root / "dataset" / "yolo_full" / "images" / "train"
    train_labels_dir = project_root / "dataset" / "yolo_full" / "labels" / "train"

    # Find 4 images per class
    class_to_images = {i: [] for i in range(6)}
    for lbl_file in sorted(train_labels_dir.glob("*.txt")):
        img_file = train_images_dir / f"{lbl_file.stem}.jpg"
        if not img_file.exists():
            continue
        with open(lbl_file, "r") as f:
            classes_in_file = set()
            for line in f:
                parts = line.strip().split()
                if parts:
                    classes_in_file.add(int(parts[0]))
        for c in classes_in_file:
            if c in class_to_images and len(class_to_images[c]) < 4:
                if img_file not in class_to_images[c]:
                    class_to_images[c].append(img_file)

    selected_images = []
    for c in range(6):
        selected_images.extend(class_to_images[c])
    print(f"Selected {len(selected_images)} images for contact sheet (4 per class across 6 classes)")

    # Run prediction with model
    results = model.predict([str(img) for img in selected_images], conf=0.25, imgsz=640, verbose=False)

    rendered_tiles = []
    tile_size = (480, 480)
    for res, img_path in zip(results, selected_images):
        orig_img = cv2.imread(str(img_path))
        h, w = orig_img.shape[:2]

        # Draw predicted boxes
        boxes = res.boxes
        for box in boxes:
            xyxy = box.xyxy[0].cpu().numpy().astype(int)
            cls_id = int(box.cls[0].item())
            conf = float(box.conf[0].item())
            c_name = class_names[cls_id] if cls_id < len(class_names) else str(cls_id)

            cv2.rectangle(orig_img, (xyxy[0], xyxy[1]), (xyxy[2], xyxy[3]), (0, 255, 0), 2)
            label_text = f"{c_name} {conf:.2f}"
            cv2.putText(orig_img, label_text, (xyxy[0], max(15, xyxy[1] - 5)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1, cv2.LINE_AA)

        # Add image name header
        cv2.putText(orig_img, img_path.name[:25], (10, 25),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2, cv2.LINE_AA)

        resized_tile = cv2.resize(orig_img, tile_size)
        rendered_tiles.append(resized_tile)

    # Build 6 rows x 4 cols grid
    cols = 4
    rows = 6
    grid_rows = []
    for r in range(rows):
        row_tiles = rendered_tiles[r*cols:(r+1)*cols]
        grid_rows.append(np.hstack(row_tiles))
    contact_sheet = np.vstack(grid_rows)

    # Add header banner
    banner = np.zeros((60, contact_sheet.shape[1], 3), dtype=np.uint8)
    banner[:] = (30, 30, 30)
    caption = "Aura Machina aura_v1_full: 24 Seen-In-Training Images (Sanity Check Only - 4 per class, conf=0.25)"
    cv2.putText(banner, caption, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
    final_sheet = np.vstack([banner, contact_sheet])

    out_sheet_path = run_dir / "seen_in_training_preview.jpg"
    cv2.imwrite(str(out_sheet_path), final_sheet, [cv2.IMWRITE_JPEG_QUALITY, 90])
    print(f"Saved contact sheet to: {out_sheet_path}")

    # Log to RUNLOG.md
    runlog_path = project_root / "dataset" / "RUNLOG.md"
    with open(runlog_path, "a", encoding="utf-8") as f:
        f.write(f"- 2026-11-01T01:00:00+05:30 [PHASE 3 COMPLETE] Final model aura_v1_full trained and exported. ONNX shape={output_info[0][1]}, CPU latency={cpu_latency_ms:.2f}ms. Weights copied to dataset/models/. Contact sheet saved at {out_sheet_path}.\n")

    print("=== PHASE 3 FINALIZATION COMPLETE ===")

if __name__ == "__main__":
    main()

