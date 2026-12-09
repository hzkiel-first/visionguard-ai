import argparse
import json
import os
import sys
import cv2
import numpy as np

APP_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

from database.db_manager import (
    DatabaseManager,
    get_face_database_dir,
    get_face_trainer_path,
    get_label_map_path,
)


def _load_biometric_checker(trainer_path=None, label_map_path=None):
    """Load LBPH recognizer, label_map, and Haar cascade if a trained model exists."""
    t_path = trainer_path or get_face_trainer_path()
    lm_path = label_map_path or get_label_map_path()
    if not (hasattr(cv2, "face") and os.path.exists(t_path) and os.path.exists(lm_path)):
        return None, {}, None
    try:
        rec = cv2.face.LBPHFaceRecognizer_create()
        rec.read(t_path)
        with open(lm_path, "r", encoding="utf-8") as f:
            lmap = {str(k): str(v) for k, v in json.load(f).items()}
        cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        return rec, lmap, cascade
    except Exception:
        return None, {}, None


def detect_duplicate_face_identity(
    frame,
    target_employee_id,
    recognizer=None,
    label_map=None,
    face_cascade=None,
    threshold=105.0,
):
    """
    Check if a captured face already belongs to a different registered employee ID.
    Returns (existing_employee_id, confidence) if a duplicate identity is detected, else (None, None).
    """
    if recognizer is None or face_cascade is None or not label_map:
        return None, None
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if frame.ndim == 3 else frame
    if float(np.mean(gray)) < 75.0:
        inv_gamma = 1.0 / 1.6
        lut = np.array([((i / 255.0) ** inv_gamma) * 255 for i in range(256)], dtype=np.uint8)
        gray = cv2.LUT(gray, lut)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    proc = clahe.apply(gray)

    faces = face_cascade.detectMultiScale(proc, scaleFactor=1.1, minNeighbors=4, minSize=(40, 40))
    rois = [clahe.apply(cv2.resize(proc[fy:fy + fh, fx:fx + fw], (200, 200))) for (fx, fy, fw, fh) in faces]
    if not rois:
        rois = [clahe.apply(cv2.resize(proc, (200, 200)))]

    target_norm = str(target_employee_id or "").strip().lower()
    for roi in rois:
        label, conf = recognizer.predict(roi)
        matched_id = label_map.get(str(label))
        if matched_id and matched_id.strip().lower() != target_norm and float(conf) < float(threshold):
            return matched_id, float(conf)
    return None, None


def capture_faces_for_employee(
    employee_id,
    max_images=20,
    camera_index=0,
    face_db_dir=None,
    db_path=None,
):
    """Capture up to max_images face frames for an existing employee_id into face_database/<employee_id>."""
    clean_id = (employee_id or "").strip()
    if not clean_id:
        raise ValueError("Employee ID is required for face capture.")

    db = DatabaseManager(db_path=db_path)
    emp = db.get_employee(clean_id)
    if not emp:
        raise ValueError(
            f"Employee ID '{clean_id}' is not registered in database. Register employee first."
        )
    canonical_id = emp["employee_id"]

    save_folder = os.path.join(face_db_dir or get_face_database_dir(), canonical_id)
    os.makedirs(save_folder, exist_ok=True)

    rec, lmap, cascade = _load_biometric_checker()

    camera = cv2.VideoCapture(camera_index)
    if not camera.isOpened():
        print(f"Cannot open webcam (index {camera_index}) for {canonical_id}.")
        return 0, save_folder

    count = 0
    try:
        while True:
            ret, frame = camera.read()
            if not ret:
                break

            cv2.imshow(f"Capture Face ({canonical_id}) - Press SPACE ({count}/{max_images})", frame)
            key = cv2.waitKey(1) & 0xFF

            if key == 32:  # Space key
                dup_id, dup_conf = detect_duplicate_face_identity(
                    frame, canonical_id, recognizer=rec, label_map=lmap, face_cascade=cascade
                )
                if dup_id:
                    print(
                        f"WARNING: Face matches existing employee '{dup_id}' (conf={dup_conf:.2f}). "
                        f"Update {dup_id} instead of enrolling a duplicate employee."
                    )
                    continue
                count += 1
                filename = os.path.join(save_folder, f"face{count}.jpg")
                cv2.imwrite(filename, frame)
                print(f"Saved: {filename}")

            if count >= max_images or key == 27:  # ESC
                break
    finally:
        camera.release()
        cv2.destroyAllWindows()

    print(f"Face Capture Complete ({count} images saved to {save_folder})")
    return count, save_folder


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Capture employee face samples.")
    parser.add_argument("--employee-id", help="Registered employee ID (e.g. Emp002)")
    parser.add_argument("--count", type=int, default=20, help="Number of images to capture")
    args = parser.parse_args()

    emp_id = args.employee_id or input("Enter Employee ID: ")
    capture_faces_for_employee(emp_id, max_images=args.count)
