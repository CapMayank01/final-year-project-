# Roboflow Dataset Ingestion & Export Guide

## How Roboflow Expects Dataset Structure
Roboflow expects an object detection archive containing split folders, corresponding YOLO annotation files, and a dataset configuration descriptor:
1. **Folder Layout**:
   - `train/images/` and `train/labels/`
   - `valid/images/` and `valid/labels/`
   - `test/images/` and `test/labels/`
2. **Annotation Matching**:
   - Each image `<stem>.<ext>` must have an exact matching label file `<stem>.txt`.
   - Each line in `<stem>.txt` format: `<class_id> <x_center> <y_center> <width> <height>` (normalized 0.0 to 1.0).
3. **Descriptor (`data.yaml`)**:
   - Must specify `nc: 6` and the exact class names in index order:
     `0: spark_plug`, `1: carburetor`, `2: air_filter`, `3: exhaust`, `4: drive_chain`, `5: battery`.
   - Must point `train: train/images`, `val: valid/images`, `test: test/images`.

## How `dataset/roboflow_upload/` Satisfies These Requirements
- Generated directly from `dataset/yolo_draft/` while maintaining 100% split and group integrity.
- Renamed validation split from `val` to `valid` to conform to Roboflow's default directory parser.
- Retains 542 train, 155 valid, and 78 test images/labels with identical stems and class indices 0..5.
- Packaged as a standalone zip archive: `dataset/roboflow_upload.zip`.

## Export Settings for Downstream Use
When exporting back from Roboflow to keep the dataset identical to this repository:
1. **Format**: Select **YOLOv8** format.
2. **Augmentations**: Select **NO augmentations** (turn off flip, mosaic, rotation, etc. in Roboflow to prevent dataset divergence).
3. **Preprocessing**: Select **NO resize** and **NO auto-orient** (images are already preprocessed to max 1920 px with EXIF transposition applied).
4. **Split**: Maintain existing splits without rebalancing.

## Manual Upload Steps (when `ROBOFLOW_API_KEY` is not provided)
1. Log into your Roboflow workspace at [app.roboflow.com](https://app.roboflow.com) and click **Create New Project**.
2. Set Project Name to **aura-machina-draft**, Project Type to **Object Detection**, and Primary Part/Object to **motorcycle_part**.
3. Drag and drop `dataset/roboflow_upload.zip` into the upload zone. Verify the 6 classes appear in correct order (`spark_plug`, `carburetor`, `air_filter`, `exhaust`, `drive_chain`, `battery`), then click **Save and Continue**.

