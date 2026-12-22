
import cv2
import numpy as np
import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageTk
from collections import deque, Counter
import time
import winsound

from database_operations import record_movement


# ==========================================
# 1. SETTINGS
# ==========================================

YUNET_MODEL = "models/face_detection_yunet_2023mar.onnx"
SFACE_MODEL = "models/face_recognition_sface_2021dec.onnx"
EMBEDDINGS_FILE = "face_embeddings.npz"

# Initial SFace similarity threshold
SIMILARITY_THRESHOLD = 0.45

# Frame voting
FRAME_WINDOW = 7
REQUIRED_VOTES = 5

recognition_history = deque(maxlen=FRAME_WINDOW)


# ==========================================
# 2. LOAD YUNET AND SFACE MODELS
# ==========================================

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


# ==========================================
# 3. LOAD STUDENT EMBEDDINGS
# ==========================================

try:
    data = np.load(EMBEDDINGS_FILE, allow_pickle=True)

    student_embeddings = data["embeddings"].astype(np.float32)
    student_names = data["student_names"].astype(str)
    student_roll_numbers = data["roll_numbers"].astype(str)

except Exception as error:
    raise RuntimeError(
        "Could not load face_embeddings.npz. "
        "Please run train_sface.py first."
    ) from error


if len(student_embeddings) == 0:
    raise RuntimeError("No trained student embeddings found.")

if not (
    len(student_embeddings)
    == len(student_names)
    == len(student_roll_numbers)
):
    raise RuntimeError("Student embedding data is inconsistent.")

print("Student embeddings loaded:", len(student_embeddings))


# ==========================================
# 4. OPEN CAMERA
# ==========================================

camera = cv2.VideoCapture(0)

if not camera.isOpened():
    raise RuntimeError("Unable to open webcam.")

current_student_name = None
camera_running = True

unknown_sound_played = False
last_recorded = {}


# ==========================================
# 5. UNKNOWN PERSON SOUND
# ==========================================

def play_unknown_alert():

    try:
        winsound.Beep(1200, 700)
        print("ALERT: Unknown person detected!")

    except Exception as error:
        print("Sound Error:", error)


# ==========================================
# 6. RECOGNIZE STUDENT USING SFACE
# ==========================================

def recognize_student(face_feature):

    best_name = "UNKNOWN"
    best_score = -1.0

    for index, stored_embedding in enumerate(student_embeddings):

        stored_feature = stored_embedding.reshape(1, -1).astype(
            np.float32
        )

        score = recognizer.match(
            face_feature,
            stored_feature,
            cv2.FaceRecognizerSF_FR_COSINE
        )

        if score > best_score:
            best_score = score
            best_name = student_names[index]

    if best_score >= SIMILARITY_THRESHOLD:
        return best_name, best_score

    return "UNKNOWN", best_score


# ==========================================
# 7. SAVE ENTRY OR EXIT
# ==========================================

def save_movement(movement_type):

    global current_student_name

    if current_student_name is None:

        messagebox.showwarning(
            "Face Not Recognized",
            "Only a confirmed registered student "
            "can record Entry or Exit."
        )
        return

    student_name = current_student_name

    key = (student_name, movement_type)
    current_time = time.time()

    if key in last_recorded:

        if current_time - last_recorded[key] < 2:

            messagebox.showwarning(
                "Please Wait",
                "This movement was just recorded."
            )
            return

    success = record_movement(
        student_name,
        movement_type
    )

    if not success:

        messagebox.showwarning(
            "Movement Rejected",
            "Movement could not be saved.\n"
            "Check the student's current status."
        )
        return

    last_recorded[key] = current_time

    messagebox.showinfo(
        "Success",
        f"{movement_type} recorded successfully!\n"
        f"Student: {student_name}"
    )


# ==========================================
# 8. UPDATE WEBCAM
# ==========================================

def update_frame():

    global current_student_name
    global unknown_sound_played

    if not camera_running:
        return

    success, frame = camera.read()

    if success:

        height, width = frame.shape[:2]

        detector.setInputSize((width, height))

        _, faces = detector.detect(frame)

        display_text = "No Face Detected"
        similarity_text = "SFace Similarity: N/A"
        color = (0, 0, 255)

        # ==================================
        # NO FACE
        # ==================================

        if faces is None or len(faces) == 0:

            recognition_history.clear()
            current_student_name = None
            unknown_sound_played = False

        # ==================================
        # MULTIPLE FACES
        # ==================================

        elif len(faces) > 1:

            recognition_history.clear()
            current_student_name = None
            unknown_sound_played = False

            display_text = "Multiple Faces - Try Again"
            color = (0, 165, 255)

            for face_data in faces:

                x, y, w, h = face_data[:4].astype(int)

                cv2.rectangle(
                    frame,
                    (x, y),
                    (x + w, y + h),
                    color,
                    2
                )

        # ==================================
        # ONE FACE
        # ==================================

        else:

            face_data = faces[0]

            x, y, w, h = face_data[:4].astype(int)

            # Align and extract face features
            aligned_face = recognizer.alignCrop(
                frame,
                face_data
            )

            face_feature = recognizer.feature(
                aligned_face
            )

            prediction, similarity = recognize_student(
                face_feature
            )

            similarity_text = (
                f"SFace Similarity: {similarity:.3f}"
            )

            recognition_history.append(prediction)

            current_student_name = None

            display_text = "Verifying Identity..."
            color = (0, 255, 255)

            # ==================================
            # STABLE RECOGNITION
            # ==================================

            if len(recognition_history) == FRAME_WINDOW:

                counts = Counter(recognition_history)

                best_name, votes = counts.most_common(1)[0]

                if votes >= REQUIRED_VOTES:

                    if best_name != "UNKNOWN":

                        current_student_name = best_name

                        display_text = (
                            "REGISTERED: " + best_name
                        )

                        color = (0, 255, 0)

                        unknown_sound_played = False

                    else:

                        current_student_name = None

                        display_text = "UNKNOWN PERSON - ALERT!"
                        color = (0, 0, 255)

                        if not unknown_sound_played:

                            unknown_sound_played = True
                            play_unknown_alert()

                else:

                    display_text = "Identity Not Confirmed"
                    color = (0, 165, 255)

            # ==================================
            # DRAW FACE BOX
            # ==================================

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
                (x, max(y - 10, 25)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                color,
                2
            )

        # ==================================
        # DISPLAY SIMILARITY
        # ==================================

        cv2.putText(
            frame,
            similarity_text,
            (20, 35),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (255, 255, 0),
            2
        )

        # ==================================
        # UPDATE STATUS
        # ==================================

        status_label.config(
            text=display_text,
            fg=(
                "green"
                if current_student_name is not None
                else "red"
            )
        )

        # ==================================
        # DISPLAY CAMERA
        # ==================================

        rgb_frame = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        image = Image.fromarray(rgb_frame)

        photo = ImageTk.PhotoImage(image=image)

        camera_label.config(image=photo)
        camera_label.image = photo

    if camera_running:
        root.after(20, update_frame)


# ==========================================
# 9. CLOSE APPLICATION
# ==========================================

def close_app():

    global camera_running

    camera_running = False

    if camera.isOpened():
        camera.release()

    root.destroy()


# ==========================================
# 10. MAIN WINDOW
# ==========================================

root = tk.Tk()

root.title("Hostel Security System")
root.geometry("900x700")
root.configure(bg="#f0f0f0")

heading = tk.Label(
    root,
    text="HOSTEL SECURITY SYSTEM",
    font=("Arial", 22, "bold"),
    bg="#f0f0f0"
)

heading.pack(pady=15)

camera_label = tk.Label(
    root,
    bg="black"
)

camera_label.pack(pady=10)

status_label = tk.Label(
    root,
    text="Waiting for face...",
    font=("Arial", 15, "bold"),
    fg="blue",
    bg="#f0f0f0"
)

status_label.pack(pady=10)


# ==========================================
# 11. ENTRY AND EXIT BUTTONS
# ==========================================

button_frame = tk.Frame(
    root,
    bg="#f0f0f0"
)

button_frame.pack(pady=20)

exit_button = tk.Button(
    button_frame,
    text="EXIT",
    font=("Arial", 18, "bold"),
    bg="red",
    fg="white",
    width=15,
    command=lambda: save_movement("Exit")
)

exit_button.grid(row=0, column=0, padx=20)

entry_button = tk.Button(
    button_frame,
    text="ENTRY",
    font=("Arial", 18, "bold"),
    bg="green",
    fg="white",
    width=15,
    command=lambda: save_movement("Entry")
)

entry_button.grid(row=0, column=1, padx=20)


# ==========================================
# 12. START APPLICATION
# ==========================================

root.protocol(
    "WM_DELETE_WINDOW",
    close_app
)

update_frame()

root.mainloop()
