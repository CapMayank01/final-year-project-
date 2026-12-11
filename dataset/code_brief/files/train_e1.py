from ultralytics import YOLO

if __name__ == "__main__":
    m = YOLO(r"C:\aura_train\weights\yolov10n.pt")
    m.train(
        data=r"E:/desktop1/ml/AuraMachina/dataset/yolo_clean/data.yaml",
        epochs=100,
        imgsz=640,
        batch=8,
        device=0,
        workers=2,
        amp=True,
        patience=30,
        seed=0,
        deterministic=True,
        project=r"C:\aura_train\runs",
        name="aura_e1_clean",
        exist_ok=False,
        plots=True
    )

