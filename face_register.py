
import cv2
import os
from database import create_connection

# --------------------------------
# GET STUDENT DETAILS
# --------------------------------

student_id = input("Enter Student ID: ").strip()
student_name = input("Enter Student Name: ").strip()
department = input("Enter Department: ").strip()

if not student_id or not student_name or not department:
    print("All student details are required.")
    raise SystemExit

folder = "registered_faces"
os.makedirs(folder, exist_ok=True)

# --------------------------------
# CHECK STUDENT IN MYSQL
# --------------------------------

connection = create_connection()

if connection is None:
    print("Database connection failed!")
    raise SystemExit

cursor = connection.cursor()

try:
    cursor.execute(
        """
        SELECT student_id, student_name
        FROM students
        WHERE roll_number = %s
        """,
        (student_id,)
    )

    existing_student = cursor.fetchone()

finally:
    cursor.close()
    connection.close()

if existing_student:
    print("Existing student found:", existing_student[1])
    print("Student details will be updated.")
else:
    print("New student registration.")

# --------------------------------
# LOAD FACE DETECTOR
# --------------------------------

face_cascade = cv2.CascadeClassifier(
    cv2.data.haarcascades +
    "haarcascade_frontalface_default.xml"
)

# --------------------------------
# OPEN CAMERA
# --------------------------------

camera = cv2.VideoCapture(0)

if not camera.isOpened():
    print("Camera could not be opened.")
    raise SystemExit

print("\nCamera opened.")
print("Look at the camera.")
print("Click the camera window and press SPACE to capture.")
print("Press Q to cancel.")

saved = False

filename = os.path.join(
    folder,
    f"{student_id}_{student_name}.jpg"
)

try:
    while True:

        ret, frame = camera.read()

        if not ret:
            print("Camera could not read frame.")
            break

        gray = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2GRAY
        )

        faces = face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(100, 100)
        )

        for (x, y, w, h) in faces:

            cv2.rectangle(
                frame,
                (x, y),
                (x + w, y + h),
                (0, 255, 0),
                2
            )

            cv2.putText(
                frame,
                "Press SPACE to capture",
                (x, y - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 255, 0),
                2
            )

        cv2.imshow("Student Face Registration", frame)

        key = cv2.waitKey(1) & 0xFF

        if key == 32:

            if len(faces) != 1:
                print("Please show exactly one face.")
                continue

            x, y, w, h = faces[0]
            face = gray[y:y+h, x:x+w]

            if not cv2.imwrite(filename, face):
                print("Could not save face image.")
                break

            connection = create_connection()

            if connection is None:
                if os.path.exists(filename):
                    os.remove(filename)
                print("Database connection failed!")
                break

            cursor = connection.cursor()

            try:

                if existing_student:

                    cursor.execute(
                        """
                        UPDATE students
                        SET student_name = %s,
                            department = %s
                        WHERE roll_number = %s
                        """,
                        (student_name, department, student_id)
                    )

                else:

                    cursor.execute(
                        """
                        INSERT INTO students
                        (roll_number, student_name, department)
                        VALUES (%s, %s, %s)
                        """,
                        (student_id, student_name, department)
                    )

                connection.commit()

                print("\nFace registration successful!")
                print("Student ID:", student_id)
                print("Student Name:", student_name)
                print("Department:", department)
                print("Image saved:", filename)

                saved = True
                break

            except Exception as error:

                connection.rollback()

                if os.path.exists(filename):
                    os.remove(filename)

                print("Database Error:", error)

            finally:
                cursor.close()
                connection.close()

        elif key == ord("q"):
            print("Registration cancelled.")
            break

finally:
    camera.release()
    cv2.destroyAllWindows()

if not saved:
    print("Face registration was not completed.")
