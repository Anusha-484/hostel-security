
import cv2
import os
import numpy as np

from database import create_connection


# ==========================================
# FILE PATHS
# ==========================================

PROJECT_FOLDER = os.path.dirname(os.path.abspath(__file__))

YUNET_MODEL = os.path.join(
    PROJECT_FOLDER,
    "models",
    "face_detection_yunet_2023mar.onnx"
)

SFACE_MODEL = os.path.join(
    PROJECT_FOLDER,
    "models",
    "face_recognition_sface_2021dec.onnx"
)

FACES_FOLDER = os.path.join(
    PROJECT_FOLDER,
    "registered_faces"
)

OUTPUT_FILE = os.path.join(
    PROJECT_FOLDER,
    "face_embeddings.npz"
)


# ==========================================
# SAVE FACE MODEL
# ==========================================

def save_face_model(embeddings, names, roll_numbers):

    if embeddings:

        embedding_array = np.array(
            embeddings,
            dtype=np.float32
        )

    else:

        embedding_array = np.empty(
            (0, 128),
            dtype=np.float32
        )

    np.savez(
        OUTPUT_FILE,

        embeddings=embedding_array,

        student_names=np.array(
            names,
            dtype=str
        ),

        roll_numbers=np.array(
            roll_numbers,
            dtype=str
        )
    )

    print("\nFace model saved successfully!")

    print(
        "Total trained photos:",
        len(embedding_array)
    )

    print(
        "Saved file:",
        OUTPUT_FILE
    )


# ==========================================
# CHECK MODEL FILES
# ==========================================

if not os.path.exists(YUNET_MODEL):

    print("YuNet model not found!")

    raise SystemExit

if not os.path.exists(SFACE_MODEL):

    print("SFace model not found!")

    raise SystemExit

if not os.path.isdir(FACES_FOLDER):

    print("Registered faces folder not found!")

    raise SystemExit


# ==========================================
# LOAD YUNET AND SFACE
# ==========================================

try:

    detector = cv2.FaceDetectorYN.create(
        YUNET_MODEL,
        "",
        (320, 320),
        0.8,
        0.3,
        5000
    )

    recognizer = cv2.FaceRecognizerSF.create(
        SFACE_MODEL,
        ""
    )

    print("YuNet loaded successfully!")
    print("SFace loaded successfully!")

except Exception as error:

    print(
        "Unable to load face recognition models:",
        error
    )

    raise SystemExit


# ==========================================
# CONNECT TO MYSQL
# ==========================================

connection = create_connection()

if connection is None:

    print("Database connection failed!")

    raise SystemExit

cursor = connection.cursor(dictionary=True)


# ==========================================
# STORE FACE INFORMATION
# ==========================================

embeddings = []

student_names = []

roll_numbers = []


try:

    # ==========================================
    # GET ACTIVE STUDENTS
    # ==========================================

    cursor.execute(
        """
        SELECT roll_number, student_name
        FROM students
        WHERE is_active = 1
        """
    )

    active_students = cursor.fetchall()

    print(
        "\nActive students:",
        len(active_students)
    )

    print("----------------------------------")

    # Create lookup using roll number

    active_student_lookup = {

        student["roll_number"].strip().lower(): student

        for student in active_students

        if student["roll_number"]

    }

    # ==========================================
    # GET REGISTERED IMAGES
    # ==========================================

    image_files = [

        filename

        for filename in os.listdir(FACES_FOLDER)

        if filename.lower().endswith(
            (".jpg", ".jpeg", ".png")
        )

    ]

    print(
        "Registered face images:",
        len(image_files)
    )

    # ==========================================
    # TRAIN FACE EMBEDDINGS
    # ==========================================

    for filename in image_files:

        # Example: s012_prathyaksha.jpg

        roll_number = (
            filename.split("_")[0].strip().lower()
        )

        # Check whether student is ACTIVE

        student = active_student_lookup.get(
            roll_number
        )

        if student is None:

            print(
                "Skipped inactive or unregistered student:",
                filename
            )

            continue

        image_path = os.path.join(
            FACES_FOLDER,
            filename
        )

        image = cv2.imread(image_path)

        if image is None:

            print(
                "Cannot read image:",
                filename
            )

            continue

        height, width = image.shape[:2]

        detector.setInputSize(
            (width, height)
        )

        _, faces = detector.detect(image)

        if faces is None or len(faces) == 0:

            print(
                "No face detected:",
                filename
            )

            continue

        # Select largest detected face

        face = max(
            faces,
            key=lambda f: f[2] * f[3]
        )

        try:

            aligned_face = recognizer.alignCrop(
                image,
                face
            )

            feature = recognizer.feature(
                aligned_face
            )

            if feature is None:

                print(
                    "Could not extract face feature:",
                    filename
                )

                continue

            embeddings.append(
                feature.flatten()
            )

            student_names.append(
                student["student_name"]
            )

            roll_numbers.append(
                student["roll_number"]
            )

            print(
                "Trained:",
                student["student_name"],
                "-",
                student["roll_number"]
            )

        except Exception as error:

            print(
                "Face processing error:",
                filename,
                error
            )

            continue

    # ==========================================
    # SAVE TRAINED MODEL
    # ==========================================

    save_face_model(
        embeddings,
        student_names,
        roll_numbers
    )

    if embeddings:

        print("\nSFace training completed successfully!")

    else:

        print("\nNo usable active student faces found.")

        print(
            "Empty face model saved successfully."
        )

finally:

    cursor.close()

    connection.close()

    print("\nDatabase connection closed.")
