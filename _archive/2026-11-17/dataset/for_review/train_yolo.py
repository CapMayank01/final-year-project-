import argparse
from ultralytics import YOLO

def main():
    parser = argparse.ArgumentParser(description="Train custom YOLOv10n model for Aura Machina mechanical components.")
    parser.add_argument("--data", type=str, default="model_prep/calibration/yolo_dataset.example.yaml", help="Path to dataset configuration YAML.")
    parser.add_argument("--epochs", type=int, default=100, help="Number of training epochs.")
    parser.add_argument("--imgsz", type=int, default=640, help="Image size.")
    parser.add_argument("--batch", type=int, default=16, help="Batch size.")
    parser.add_argument("--device", type=str, default="0", help="Execution device (e.g. '0' for GPU, 'cpu' for CPU).")
    args = parser.parse_args()

    print(f"Initializing YOLOv10n model...")
    # Load the base pretrained weights for transfer learning
    model = YOLO("yolov10n.pt")

    print(f"Starting training on {args.data} for {args.epochs} epochs...")
    model.train(
        data=args.data,
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        workers=4,
        val=True
    )
    print("Training complete! Best weights saved under 'runs/detect/train/weights/best.pt'.")
    print("You can now convert these weights using: python model_prep/scripts/prepare_yolo_tflite.py --weights runs/detect/train/weights/best.pt --calibration-data <calibration.yaml>")

if __name__ == "__main__":
    main()
