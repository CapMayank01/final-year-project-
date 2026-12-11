"""
Aura Machina Dual-Model Inference Pipeline

Merge Rule Documentation:
-------------------------
1. Concatenate detections from Detector A (6-class: spark_plug, carburetor, air_filter,
   exhaust, drive_chain, battery) and Detector B (single-class: clutch).
2. Class ID remapping: Detector A IDs (0..5) remain 0..5. Detector B ID 0 is remapped to 6 (clutch)
   based on dataset/pipeline/class_names.json.
3. Cross-model NMS Merge Logic:
   (i) Engine Cover Override Rule:
       A Detector B box with conf >= tB (default 0.5, configurable) suppresses any Detector A box
       of class 'carburetor' or 'air_filter' that has an IoU >= 0.5 against it. (Rationale: Detector A
       has never seen motorcycle engine covers and frequently confuses them with engine block parts).
   (ii) Standard Cross-Model NMS Rule (otherwise):
       For all other overlapping pairs between Detector A and Detector B where IoU >= 0.6:
       the detection with higher confidence is kept and the lower-confidence detection is suppressed.
       Within each detector model, each model's internal NMS is retained.
"""

import os
import sys
import json
import argparse
from pathlib import Path
import cv2
import numpy as np

# Load class names from single source of truth
CLASS_NAMES_FILE = Path(__file__).resolve().parent / "class_names.json"
if CLASS_NAMES_FILE.exists():
    with open(CLASS_NAMES_FILE, "r", encoding="utf-8") as f:
        CLASS_NAMES = json.load(f)
else:
    CLASS_NAMES = ["spark_plug", "carburetor", "air_filter", "exhaust", "drive_chain", "battery", "clutch"]

def calculate_iou(box1, box2):
    """
    Calculate IoU between two boxes in [x1, y1, x2, y2] format.
    """
    x1 = max(box1[0], box2[0])
    y1 = max(box1[1], box2[1])
    x2 = min(box1[2], box2[2])
    y2 = min(box1[3], box2[3])

    inter_w = max(0.0, x2 - x1)
    inter_h = max(0.0, y2 - y1)
    inter_area = inter_w * inter_h

    area1 = max(0.0, box1[2] - box1[0]) * max(0.0, box1[3] - box1[1])
    area2 = max(0.0, box2[2] - box2[0]) * max(0.0, box2[3] - box2[1])

    union = area1 + area2 - inter_area
    if union <= 0:
        return 0.0
    return inter_area / union

def cross_model_nms(dets_a, dets_b, t_b=0.5, iou_override_thresh=0.5, iou_cross_thresh=0.6):
    """
    Merge detections from Model A and Model B using the new 2-stage cross-model NMS.
    dets_a: list of dicts with keys {'class_id', 'conf', 'xyxy', ...}
    dets_b: list of dicts with keys {'class_id', 'conf', 'xyxy', ...}
    t_b: threshold for Model B override on carburetor / air_filter (default 0.5)
    Returns: merged list of dicts {'class', 'class_id', 'conf', 'xyxy', 'model'}
    """
    norm_a = []
    for d in dets_a:
        cid = int(d["class_id"])
        cname = CLASS_NAMES[cid] if cid < len(CLASS_NAMES) else f"unknown_{cid}"
        norm_a.append({
            "class": cname,
            "class_id": cid,
            "conf": float(d["conf"]),
            "xyxy": [float(c) for c in d["xyxy"]],
            "model": "A"
        })

    norm_b = []
    for d in dets_b:
        # B's class_id 0 maps to 6 (clutch)
        cid = 6
        cname = CLASS_NAMES[cid]
        norm_b.append({
            "class": cname,
            "class_id": cid,
            "conf": float(d["conf"]),
            "xyxy": [float(c) for c in d["xyxy"]],
            "model": "B"
        })

    suppress_a = set()
    suppress_b = set()

    # Rule (i): A B box with conf >= tB suppresses any A box of class carburetor or air_filter with IoU >= 0.5
    for j, b in enumerate(norm_b):
        if b["conf"] >= t_b:
            for i, a in enumerate(norm_a):
                if i not in suppress_a and a["class"] in ["carburetor", "air_filter"]:
                    iou = calculate_iou(a["xyxy"], b["xyxy"])
                    if iou >= iou_override_thresh:
                        suppress_a.add(i)

    # Rule (ii): Standard higher-conf rule for remaining pairs
    for i, a in enumerate(norm_a):
        if i in suppress_a:
            continue
        for j, b in enumerate(norm_b):
            if j in suppress_b:
                continue
            iou = calculate_iou(a["xyxy"], b["xyxy"])
            if iou >= iou_cross_thresh:
                if a["conf"] >= b["conf"]:
                    suppress_b.add(j)
                else:
                    suppress_a.add(i)

    merged = [a for i, a in enumerate(norm_a) if i not in suppress_a]
    merged += [b for j, b in enumerate(norm_b) if j not in suppress_b]

    # Sort descending by confidence
    merged.sort(key=lambda x: x["conf"], reverse=True)
    return merged

def run_self_test():
    """
    Validates cross_model_nms merge logic without loading any weights.
    (1) overlapping A/B keeps higher conf (under rule ii);
    (2) non-overlapping both kept;
    (3) class ids are remapped to 7-class order;
    (4) empty inputs return [];
    (5) Rule (i): B conf >= tB suppresses A carburetor even when A has higher conf;
    (6) Rule (i): B conf >= tB suppresses A air_filter;
    (7) Rule (i) boundary: B conf < tB falls back to higher conf rule (A wins if higher);
    (8) Rule (i) specificity: B conf >= tB does NOT override spark_plug (falls back to rule ii).
    """
    print("Running Pipeline Self-Test...")

    # (4) Empty inputs return []
    res_empty = cross_model_nms([], [])
    assert res_empty == [], f"Failed (4): Expected empty list, got {res_empty}"

    # (1) Overlapping A/B keeps higher conf under rule ii (e.g. spark_plug)
    box1 = [10.0, 10.0, 50.0, 50.0]
    da1 = [{"class_id": 0, "conf": 0.90, "xyxy": box1}]  # spark_plug
    db1 = [{"class_id": 0, "conf": 0.75, "xyxy": box1}]
    res1 = cross_model_nms(da1, db1, t_b=0.5)
    assert len(res1) == 1 and res1[0]["model"] == "A" and res1[0]["conf"] == 0.90, f"Failed (1): {res1}"

    # (2) Non-overlapping both kept
    box_non_overlap = [100.0, 100.0, 150.0, 150.0]
    da2 = [{"class_id": 1, "conf": 0.80, "xyxy": box1}]
    db2 = [{"class_id": 0, "conf": 0.70, "xyxy": box_non_overlap}]
    res2 = cross_model_nms(da2, db2, t_b=0.5)
    assert len(res2) == 2, f"Failed (2): Expected 2 boxes, got {len(res2)}"

    # (3) Class IDs remapped to 7-class order
    models_in_res = {r["model"]: r for r in res2}
    assert models_in_res["A"]["class_id"] == 1 and models_in_res["A"]["class"] == "carburetor", f"Failed (3a): {models_in_res['A']}"
    assert models_in_res["B"]["class_id"] == 6 and models_in_res["B"]["class"] == "clutch", f"Failed (3b): {models_in_res['B']}"

    # (5) Rule (i): B conf >= 0.5 suppresses A carburetor even if A conf is higher
    da3 = [{"class_id": 1, "conf": 0.92, "xyxy": box1}]  # carburetor conf 0.92
    db3 = [{"class_id": 0, "conf": 0.55, "xyxy": box1}]  # clutch conf 0.55 >= 0.5
    res3 = cross_model_nms(da3, db3, t_b=0.5)
    assert len(res3) == 1 and res3[0]["model"] == "B" and res3[0]["class"] == "clutch", f"Failed (5): Expected clutch override, got {res3}"

    # (6) Rule (i): B conf >= 0.5 suppresses A air_filter even if A conf is higher
    da4 = [{"class_id": 2, "conf": 0.88, "xyxy": box1}]  # air_filter conf 0.88
    db4 = [{"class_id": 0, "conf": 0.51, "xyxy": box1}]  # clutch conf 0.51 >= 0.5
    res4 = cross_model_nms(da4, db4, t_b=0.5)
    assert len(res4) == 1 and res4[0]["model"] == "B" and res4[0]["class"] == "clutch", f"Failed (6): Expected clutch override, got {res4}"

    # (7) Rule (i) boundary: B conf < 0.5 does NOT trigger rule (i), falls back to rule (ii) where higher-conf A wins
    da5 = [{"class_id": 1, "conf": 0.85, "xyxy": box1}]  # carburetor conf 0.85
    db5 = [{"class_id": 0, "conf": 0.42, "xyxy": box1}]  # clutch conf 0.42 < 0.5
    res5 = cross_model_nms(da5, db5, t_b=0.5)
    assert len(res5) == 1 and res5[0]["model"] == "A" and res5[0]["class"] == "carburetor", f"Failed (7): Expected rule ii fallback (A wins), got {res5}"

    # (8) Rule (i) specificity: B conf >= 0.5 does NOT suppress spark_plug (only carburetor/air_filter)
    da6 = [{"class_id": 0, "conf": 0.90, "xyxy": box1}]  # spark_plug conf 0.90
    db6 = [{"class_id": 0, "conf": 0.65, "xyxy": box1}]  # clutch conf 0.65
    res6 = cross_model_nms(da6, db6, t_b=0.5)
    assert len(res6) == 1 and res6[0]["model"] == "A" and res6[0]["class"] == "spark_plug", f"Failed (8): Expected spark_plug retained, got {res6}"

    print("ALL 8 SELF-TEST CHECKS (INCLUDING RULE (i) OVERRIDE) PASSED SUCCESSFULLY.")
    return True

class DualModelDetector:
    def __init__(self, model_a_path=None, model_b_path=None):
        from ultralytics import YOLO
        repo_root = Path(__file__).resolve().parent.parent.parent

        if model_a_path is None:
            model_a_path = repo_root / "dataset" / "models" / "aura_v1_full_20261101_last.pt"
        if model_b_path is None:
            # Prefer v2_full if present, then v1_full
            candidates_v2 = list((repo_root / "dataset" / "models").glob("*clutch_v2_full*last.pt"))
            if candidates_v2:
                model_b_path = candidates_v2[0]
            else:
                candidates_v1 = list((repo_root / "dataset" / "models").glob("*clutch*last.pt"))
                if candidates_v1:
                    model_b_path = candidates_v1[0]
                else:
                    model_b_path = Path(r"C:\aura_train\runs\aura_clutch_v2_full\weights\last.pt")

        self.model_a_path = Path(model_a_path)
        self.model_b_path = Path(model_b_path)

        if not self.model_a_path.exists():
            raise FileNotFoundError(f"Model A not found: {self.model_a_path}")
        if not self.model_b_path.exists():
            raise FileNotFoundError(f"Model B not found: {self.model_b_path}")

        print(f"Loading Model A: {self.model_a_path.name}")
        self.model_a = YOLO(str(self.model_a_path))
        print(f"Loading Model B: {self.model_b_path.name}")
        self.model_b = YOLO(str(self.model_b_path))

    def detect(self, img_input, conf_a=0.25, conf_b=0.25, t_b=0.5):
        """
        Runs Detector A and Detector B, applies cross-model NMS with rule (i) override.
        Returns list of dicts: {'class', 'class_id', 'conf', 'xyxy', 'model'}
        """
        res_a = self.model_a.predict(img_input, conf=conf_a, imgsz=640, verbose=False)[0]
        dets_a = []
        for box in res_a.boxes:
            dets_a.append({
                "class_id": int(box.cls[0].item()),
                "conf": float(box.conf[0].item()),
                "xyxy": [float(x) for x in box.xyxy[0].tolist()]
            })

        res_b = self.model_b.predict(img_input, conf=conf_b, imgsz=640, verbose=False)[0]
        dets_b = []
        for box in res_b.boxes:
            dets_b.append({
                "class_id": int(box.cls[0].item()),
                "conf": float(box.conf[0].item()),
                "xyxy": [float(x) for x in box.xyxy[0].tolist()]
            })

        return cross_model_nms(dets_a, dets_b, t_b=t_b)

def draw_detections(img_path, detections, out_path):
    img = cv2.imread(str(img_path))
    if img is None:
        return
    for d in detections:
        x1, y1, x2, y2 = [int(v) for v in d["xyxy"]]
        label = f"{d['class']} {d['conf']:.2f} ({d['model']})"
        color = (0, 255, 0) if d["model"] == "A" else (255, 0, 255)
        cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)
        cv2.putText(img, label, (x1, max(20, y1 - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    cv2.imwrite(str(out_path), img)

def main():
    parser = argparse.ArgumentParser(description="Dual-Model Inference Pipeline")
    parser.add_argument("--self-test", action="store_true", help="Run merge self-test")
    parser.add_argument("--image", type=str, help="Path to input image")
    parser.add_argument("--out", type=str, help="Path to output annotated image")
    parser.add_argument("--json", type=str, dest="json_out", help="Path to output JSON")
    parser.add_argument("--folder", type=str, help="Folder of images to process")
    parser.add_argument("--conf-a", type=float, default=0.25, help="Confidence threshold for Model A")
    parser.add_argument("--conf-b", type=float, default=0.25, help="Confidence threshold for Model B")
    parser.add_argument("--tb", type=float, default=0.5, help="Threshold tB for Model B override")
    args = parser.parse_args()

    if args.self_test:
        success = run_self_test()
        sys.exit(0 if success else 1)

    detector = DualModelDetector()

    if args.image:
        img_path = Path(args.image)
        results = detector.detect(str(img_path), conf_a=args.conf_a, conf_b=args.conf_b, t_b=args.tb)
        print(f"Results for {img_path.name}: {results}")
        if args.json_out:
            with open(args.json_out, "w", encoding="utf-8") as f:
                json.dump(results, f, indent=2)
            print(f"Saved JSON to {args.json_out}")
        if args.out:
            draw_detections(img_path, results, args.out)
            print(f"Saved annotated image to {args.out}")

    elif args.folder:
        folder_path = Path(args.folder)
        img_files = list(folder_path.glob("*.jpg")) + list(folder_path.glob("*.png"))
        print(f"Processing {len(img_files)} images in {folder_path}...")
        for img_file in img_files:
            results = detector.detect(str(img_file), conf_a=args.conf_a, conf_b=args.conf_b, t_b=args.tb)
            print(f"{img_file.name}: {len(results)} detections")

if __name__ == "__main__":
    main()
