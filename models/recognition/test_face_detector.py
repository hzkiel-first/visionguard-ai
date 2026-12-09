import cv2
import os
import sys

APP_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

from database.db_manager import get_face_trainer_path

# Load trained model
recognizer = cv2.face.LBPHFaceRecognizer_create()
recognizer.read(get_face_trainer_path())

# Load face detector
face_cascade = cv2.CascadeClassifier(
    cv2.data.haarcascades +
    "haarcascade_frontalface_default.xml"
)

print("Cascade Loaded:", not face_cascade.empty())

# Open webcam
camera = cv2.VideoCapture(0)

while True:

    ret, frame = camera.read()

    if not ret:
        break

    gray = cv2.cvtColor(
        frame,
        cv2.COLOR_BGR2GRAY
    )

    gray = cv2.equalizeHist(gray)

    faces = face_cascade.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(80, 80)
    )

    print("Faces detected:", len(faces))

    for (x, y, w, h) in faces:

        cv2.rectangle(
            frame,
            (x, y),
            (x + w, y + h),
            (0, 255, 0),
            2
        )

        face_roi = gray[y:y+h, x:x+w]

        face_roi = cv2.resize(
            face_roi,
            (200, 200)
        )

        label, confidence = recognizer.predict(
            face_roi
        )

        print(
            f"Label: {label}  Confidence: {confidence}"
        )

        if confidence < 150:
            name = "Emp001"
        else:
            name = "Unknown"

        cv2.putText(
            frame,
            name,
            (x, y - 10),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.9,
            (0, 255, 0),
            2
        )

    cv2.imshow(
        "Real Time Recognition",
        frame
    )

    key = cv2.waitKey(1) & 0xFF

    if key == 27:  # ESC
        break

camera.release()
cv2.destroyAllWindows()