import os
import sys

if __name__ == "__main__":
    from ultralytics import YOLO

    model = YOLO(r"C:\aura_train\weights\yolov10n.pt")
    data_yaml = r"E:\desktop1\ml\AuraMachina\dataset\yolo_full\data.yaml"

    results = model.train(
        data=data_yaml,
        epochs=81,
        imgsz=640,
        batch=8,
        workers=2,
        amp=True,
        seed=42,
        name="aura_v1_full",
        project=r"C:\aura_train\runs",
        val=False,
        patience=0,
        exist_ok=True,
    )
    print("Training aura_v1_full completed successfully.")

