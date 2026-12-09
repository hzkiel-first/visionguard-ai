import cv2
import json
import os
import sys
from datetime import datetime

APP_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

from database.db_manager import DatabaseManager, get_face_trainer_path, get_label_map_path

# =====================================
# ATTENDANCE
# =====================================

attendance_recorded = set()
db = DatabaseManager()


def mark_attendance(employee_id):

    if employee_id in attendance_recorded:
        return

    now = datetime.now()

    date = now.strftime("%Y-%m-%d")
    time = now.strftime("%H:%M:%S")

    with db.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO attendance
            (employee_id, date, time)
            VALUES (?, ?, ?)
            """,
            (
                employee_id,
                date,
                time
            )
        )

    attendance_recorded.add(employee_id)

    print(f"Attendance Marked: {employee_id}")


# =====================================
# FACE RECOGNIZER
# =====================================

recognizer = cv2.face.LBPHFaceRecognizer_create()

recognizer.read(
    get_face_trainer_path()
)

label_map = {}
label_map_path = get_label_map_path()
if os.path.exists(label_map_path):
    with open(label_map_path, "r", encoding="utf-8") as f:
        label_map = json.load(f)

clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))

# =====================================
# FACE DETECTOR
# =====================================

face_cascade = cv2.CascadeClassifier(
    cv2.data.haarcascades +
    "haarcascade_frontalface_default.xml"
)

if face_cascade.empty():
    print("Face detector failed to load")
    exit()

print("Face Detector Loaded")

# =====================================
# CAMERA
# =====================================

camera = cv2.VideoCapture(0)

if not camera.isOpened():
    print("Cannot open webcam")
    exit()

print("Camera Started")

# =====================================
# RECOGNITION LOOP
# =====================================

while True:

    ret, frame = camera.read()

    if not ret:
        print("Camera Error")
        break

    gray = cv2.cvtColor(
        frame,
        cv2.COLOR_BGR2GRAY
    )

    gray = clahe.apply(gray)

    faces = face_cascade.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(80, 80)
    )

    for (x, y, w, h) in faces:

        face_roi = gray[
            y:y+h,
            x:x+w
        ]

        face_roi = cv2.resize(
            face_roi,
            (200, 200)
        )
        face_roi = clahe.apply(face_roi)

        label, confidence = recognizer.predict(
            face_roi
        )

        employee_id = label_map.get(str(label))
        if confidence < 150 and employee_id:
            emp = db.get_employee(employee_id)
            employee_name = emp["name"] if emp else employee_id

            mark_attendance(
                employee_id
            )

            color = (0, 255, 0)

            display_text = (
                f"{employee_id} | "
                f"{employee_name}"
            )

        else:

            color = (0, 0, 255)

            display_text = "Unknown"

        cv2.rectangle(
            frame,
            (x, y),
            (x + w, y + h),
            color,
            2
        )

        cv2.putText(
            frame,
            display_text,
            (x, y - 10),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            color,
            2
        )

        cv2.putText(
            frame,
            f"Confidence: {confidence:.2f}",
            (x, y + h + 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            color,
            2
        )

    cv2.imshow(
        "AI Human Recognition System",
        frame
    )

    key = cv2.waitKey(1) & 0xFF

    if key == 27:  # ESC
        break

# =====================================
# CLOSE
# =====================================

camera.release()
cv2.destroyAllWindows()