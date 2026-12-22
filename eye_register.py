import cv2
import os

student_id = input("Enter Student ID: ")
student_name = input("Enter Student Name: ")

folder = "registered_eyes"

if not os.path.exists(folder):
    os.makedirs(folder)

face_cascade = cv2.CascadeClassifier(
    cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
)

eye_cascade = cv2.CascadeClassifier(
    cv2.data.haarcascades + "haarcascade_eye.xml"
)

camera = cv2.VideoCapture(0)

print("\nLook at the camera.")
print("Press SPACE to capture.")
print("Press Q to exit.")

while True:

    ret, frame = camera.read()

    if not ret:
        print("Camera error")
        break

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    faces = face_cascade.detectMultiScale(
        gray,
        1.1,
        5,
        minSize=(100, 100)
    )

    eyes_found = []

    for (x, y, w, h) in faces:

        cv2.rectangle(
            frame,
            (x, y),
            (x + w, y + h),
            (0, 255, 0),
            2
        )

        face_gray = gray[y:y+h, x:x+w]

        eyes = eye_cascade.detectMultiScale(
            face_gray,
            1.1,
            5,
            minSize=(20, 20)
        )

        for (ex, ey, ew, eh) in eyes:

            eyes_found.append(
                (x + ex, y + ey, ew, eh)
            )

            cv2.rectangle(
                frame,
                (x + ex, y + ey),
                (x + ex + ew, y + ey + eh),
                (255, 0, 0),
                2
            )

    cv2.putText(
        frame,
        "SPACE = Capture | Q = Exit",
        (20, 40),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (255, 255, 255),
        2
    )

    cv2.imshow("Eye Registration", frame)

    key = cv2.waitKey(1) & 0xFF

    # SPACE
    if key == 32:

        if len(eyes_found) >= 2:

            # Take the first two detected eyes
            x1, y1, w1, h1 = eyes_found[0]
            x2, y2, w2, h2 = eyes_found[1]

            eye1 = gray[y1:y1+h1, x1:x1+w1]
            eye2 = gray[y2:y2+h2, x2:x2+w2]

            file1 = f"{folder}/{student_id}_{student_name}_eye1.jpg"
            file2 = f"{folder}/{student_id}_{student_name}_eye2.jpg"

            cv2.imwrite(file1, eye1)
            cv2.imwrite(file2, eye2)

            print("\nSUCCESS!")
            print("Left/right eye samples saved.")
            print(file1)
            print(file2)

            break

        else:
            print("\nEyes were not detected clearly.")
            print("Look straight at the camera and try again.")

    # Q
    elif key == ord("q"):
        print("Registration cancelled.")
        break

camera.release()
cv2.destroyAllWindows()