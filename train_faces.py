
import cv2
import os
import numpy as np

from database import create_connection

folder = "registered_faces"

faces = []
labels = []
student_names = {}

# Load face detector
face_cascade = cv2.CascadeClassifier(
    cv2.data.haarcascades +
    "haarcascade_frontalface_default.xml"
)

if not os.path.isdir(folder):
    print("Registered faces folder not found!")
    raise SystemExit

# Connect to MySQL
connection = create_connection()

if connection is None:
    print("Database connection failed!")
    raise SystemExit

cursor = connection.cursor()

try:
    # Get registered students from MySQL
    cursor.execute(
        "SELECT roll_number, student_name FROM students"
    )

    students = {
        roll_number: student_name
        for roll_number, student_name in cursor.fetchall()
    }

    # Assign one label to each student
    student_labels = {}
    next_label = 0

    filenames = sorted(os.listdir(folder))

    for filename in filenames:

        if not filename.lower().endswith(
            (".jpg", ".jpeg", ".png")
        ):
            continue

        # Extract student ID from filename
        # Example: S001_Anusha.jpg
        student_id = filename.split("_", 1)[0]

        if student_id not in students:
            print("Student not found in MySQL:", filename)
            continue

        # Give each student one label
        if student_id not in student_labels:
            student_labels[student_id] = next_label

            student_names[next_label] = students[student_id]

            next_label += 1

        label_id = student_labels[student_id]

        image_path = os.path.join(folder, filename)

        image = cv2.imread(
            image_path,
            cv2.IMREAD_GRAYSCALE
        )

        if image is None:
            print("Could not read:", filename)
            continue

        detected = face_cascade.detectMultiScale(
            image,
            scaleFactor=1.1,
            minNeighbors=4,
            minSize=(40, 40)
        )

        if len(detected) == 0:
            print("No face found in:", filename)
            continue

        # Select largest detected face
        x, y, w, h = max(
            detected,
            key=lambda rect: rect[2] * rect[3]
        )

        face = image[y:y+h, x:x+w]

        face = cv2.resize(face, (200, 200))

        faces.append(face)
        labels.append(label_id)

        print("Loaded:", filename, "Label:", label_id)

    # Check training images
    if len(faces) < 2:
        print("Please register at least two usable face images.")

    elif len(student_labels) < 1:
        print("No registered students found for training.")

    else:
        # Train LBPH model
        recognizer = cv2.face.LBPHFaceRecognizer_create()

        recognizer.train(
            faces,
            np.array(labels, dtype=np.int32)
        )

        # Update face labels in MySQL
        cursor.execute(
            "UPDATE students SET face_label = NULL"
        )

        for student_id, label_id in student_labels.items():

            cursor.execute(
                """
                UPDATE students
                SET face_label = %s
                WHERE roll_number = %s
                """,
                (label_id, student_id)
            )

        connection.commit()

        # Save trained model and student names
        recognizer.save("face_model.yml")

        np.save(
            "student_labels.npy",
            student_names
        )

        print("\nFace training completed successfully!")
        print("Model saved: face_model.yml")
        print("Labels saved: student_labels.npy")
        print("MySQL face labels updated!")

        print("\nStudent Labels:")

        for label, name in student_names.items():
            print(label, ":", name)

except Exception as error:

    connection.rollback()
    print("Training Error:", error)

finally:
    cursor.close()
    connection.close()
