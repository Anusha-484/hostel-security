
import cv2
import numpy as np
import os

# Load the trained model
recognizer = cv2.face.LBPHFaceRecognizer_create()
recognizer.read("face_model.yml")

# Load student names
student_names = np.load(
    "student_labels.npy", allow_pickle=True
).item()

# Load face detector
face_cascade = cv2.CascadeClassifier(
    cv2.data.haarcascades +
    "haarcascade_frontalface_default.xml"
)

camera = cv2.VideoCapture(0)

print("Face recognition started. Press Q to quit.")

while True:
    ret, frame = camera.read()

    if not ret:
        print("Camera could not be opened.")
        break

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    faces = face_cascade.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(100, 100)
    )

    for (x, y, w, h) in faces:
        face = gray[y:y+h, x:x+w]
        face = cv2.resize(face, (200, 200))

        label, confidence = recognizer.predict(face)

        # Lower confidence means a closer match.
        if label in student_names and confidence < 65:
            name = student_names[label]
            display_text = "Registered: " + name
            color = (0, 255, 0)
        else:
            display_text = "Unknown Person"
            color = (0, 0, 255)

        cv2.rectangle(
            frame, (x, y), (x+w, y+h), color, 2
        )

        cv2.putText(
            frame, display_text,
            (x, max(y-10, 25)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65, color, 2
        )

    cv2.imshow("Hostel Security - Face Recognition", frame)

    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

camera.release()
cv2.destroyAllWindows()
