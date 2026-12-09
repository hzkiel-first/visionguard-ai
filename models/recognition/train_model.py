import json
import os
import sys
import cv2
import numpy as np

APP_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

from database.db_manager import get_face_database_dir, get_face_trainer_path, get_label_map_path


def preprocess_face_for_lbph(gray_img, size=(200, 200)):
    """Apply low-light gamma normalization (when dark) and CLAHE contrast enhancement."""
    resized = cv2.resize(gray_img, size)
    if float(np.mean(resized)) < 75.0:
        inv_gamma = 1.0 / 1.6
        lut = np.array([((i / 255.0) ** inv_gamma) * 255 for i in range(256)], dtype=np.uint8)
        resized = cv2.LUT(resized, lut)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    return clahe.apply(resized)


def train_face_model(dataset_path=None, trainer_path=None, label_map_path=None):
    """Train OpenCV LBPH face recognizer from face_database/<employee_id> folders and save label_map.json."""
    dataset_dir = dataset_path or get_face_database_dir()
    out_trainer = trainer_path or get_face_trainer_path()
    out_label_map = label_map_path or (
        os.path.join(os.path.dirname(out_trainer), "label_map.json")
        if trainer_path
        else get_label_map_path()
    )

    if not os.path.isdir(dataset_dir):
        return False, f"Face dataset directory not found: {dataset_dir}"

    faces = []
    labels = []
    label_map = {}
    label_id = 0

    for employee_folder in sorted(os.listdir(dataset_dir)):
        employee_path = os.path.join(dataset_dir, employee_folder)
        if not os.path.isdir(employee_path):
            continue

        emp_images = []
        for image_name in sorted(os.listdir(employee_path)):
            image_path = os.path.join(employee_path, image_name)
            image = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
            if image is not None:
                emp_images.append(preprocess_face_for_lbph(image))

        if not emp_images:
            continue

        label_map[str(label_id)] = employee_folder
        for image in emp_images:
            faces.append(image)
            labels.append(label_id)
        label_id += 1

    if not faces:
        return False, "No valid face images found in dataset."

    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.train(faces, np.array(labels))

    os.makedirs(os.path.dirname(out_trainer), exist_ok=True)
    recognizer.save(out_trainer)

    os.makedirs(os.path.dirname(out_label_map), exist_ok=True)
    with open(out_label_map, "w", encoding="utf-8") as f:
        json.dump(label_map, f, indent=2)

    print("\nTraining Complete")
    print("Employees:", label_map)
    print("Saved model:", out_trainer)
    print("Saved label map:", out_label_map)
    return True, label_map


if __name__ == "__main__":
    success, result = train_face_model()
    if not success:
        print(f"Training skipped: {result}")
        sys.exit(1)
