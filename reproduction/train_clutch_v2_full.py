import os
import shutil
import time
from pathlib import Path
from ultralytics import YOLO
import onnx

def train_v2_full():
    repo_root = Path(__file__).resolve().parent.parent
    data_yaml = str(repo_root / "dataset" / "yolo_clutch2_full" / "data.yaml")

    best_epoch = 61
    epochs = max(60, round(best_epoch * 1.1))  # 67 epochs
    print(f"Starting Final Fit B2 (aura_clutch_v2_full) for {epochs} epochs on all 290 images (81 pos + 209 neg)...")

    start_time = time.time()
    model = YOLO(r"C:\aura_train\weights\yolov10n.pt")
    model.train(
        data=data_yaml,
        imgsz=640,
        batch=8,
        workers=2,
        amp=True,
        epochs=epochs,
        val=False,
        patience=0,
        seed=0,
        deterministic=True,
        name="aura_clutch_v2_full",
        project=r"C:\aura_train\runs",
        exist_ok=True
    )
    elapsed = time.time() - start_time
    print(f"Training completed in {elapsed:.2f} seconds ({elapsed/60:.2f} minutes).")

    # Export ONNX opset 12, imgsz 640
    last_pt = Path(r"C:\aura_train\runs\aura_clutch_v2_full\weights\last.pt")
    if not last_pt.exists():
        raise FileNotFoundError(f"last.pt not found at {last_pt}")

    print("Exporting to ONNX (opset=12, imgsz=640)...")
    export_model = YOLO(str(last_pt))
    onnx_path_str = export_model.export(format="onnx", opset=12, imgsz=640)
    onnx_path = Path(onnx_path_str)
    print(f"Exported ONNX: {onnx_path}")

    # Inspect ONNX shape
    onnx_proto = onnx.load(str(onnx_path))
    output_shapes = []
    for output in onnx_proto.graph.output:
        shape = [dim.dim_value if dim.dim_value > 0 else dim.dim_param for dim in output.type.tensor_type.shape.dim]
        output_shapes.append((output.name, shape))
    print(f"ONNX Output Tensor Shapes: {output_shapes}")

    # Copy to dataset/models with date and clutch_v2_full in name
    date_str = "20261109"
    target_dir = repo_root / "dataset" / "models"
    target_dir.mkdir(parents=True, exist_ok=True)

    dest_pt = target_dir / f"aura_clutch_v2_full_{date_str}_last.pt"
    dest_onnx = target_dir / f"aura_clutch_v2_full_{date_str}_clutch_v2_full.onnx"

    shutil.copy2(last_pt, dest_pt)
    shutil.copy2(onnx_path, dest_onnx)
    print(f"Copied weights to:\n  {dest_pt}\n  {dest_onnx}")

if __name__ == "__main__":
    train_v2_full()

