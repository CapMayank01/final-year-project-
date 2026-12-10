import os
from ultralytics import YOLO

if __name__ == "__main__":
    model = YOLO(r"C:\aura_train\weights\yolov10n.pt")
    data_yaml = r"E:/desktop1/ml/AuraMachina/dataset/yolo_clutch_split/data.yaml"
    model.train(
        data=data_yaml,
        imgsz=640,
        batch=8,
        workers=2,
        amp=True,
        epochs=100,
        patience=30,
        seed=0,
        deterministic=True,
        name="aura_clutch_v0",
        project=r"C:\aura_train\runs",
        exist_ok=True
    )

