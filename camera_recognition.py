
import cv2
import numpy as np
import time
import threading
import atexit

from collections import deque, Counter

try:
    import winsound
except ImportError:
    winsound = None

from database_operations import record_movement


# ==========================================
# SETTINGS
# ==========================================

YUNET_MODEL = "models/face_detection_yunet_2023mar.onnx"
SFACE_MODEL = "models/face_recognition_sface_2021dec.onnx"
EMBEDDINGS_FILE = "face_embeddings.npz"

SIMILARITY_THRESHOLD = 0.45
FRAME_WINDOW = 7
REQUIRED_VOTES = 5

recognition_history = deque(maxlen=FRAME_WINDOW)

camera = None
camera_lock = threading.Lock()
state_lock = threading.Lock()

camera_active = False
active_streams = 0

current_student_name = None
current_status = "Waiting for camera..."

unknown_sound_played = False
last_recorded = {}


# ==========================================
# LOAD MODELS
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
# LOAD STUDENT EMBEDDINGS
# ==========================================

def load_embeddings_from_file():

    data = np.load(
        EMBEDDINGS_FILE,
        allow_pickle=True
    )

    try:

        new_embeddings = data["embeddings"].astype(
            np.float32
        )

        new_names = data["student_names"].astype(str)

        new_roll_numbers = data["roll_numbers"].astype(str)

    finally:

        data.close()

    if not (
        len(new_embeddings)
        == len(new_names)
        == len(new_roll_numbers)
    ):

        raise RuntimeError(
            "Student embedding data is inconsistent."
        )

    return (
        new_embeddings,
        new_names,
        new_roll_numbers
    )


try:

    (
        student_embeddings,
        student_names,
        student_roll_numbers
    ) = load_embeddings_from_file()

except Exception as error:

    raise RuntimeError(
        "Could not load face_embeddings.npz. "
        "Please run train_sface.py first."
    ) from error


print(
    "Student embeddings loaded:",
    len(student_embeddings)
)


# ==========================================
# CLEAR STUDENT EMBEDDINGS
# ==========================================

def clear_student_embeddings():

    global student_embeddings
    global student_names
    global student_roll_numbers
    global current_student_name
    global current_status
    global unknown_sound_played

    with state_lock:

        student_embeddings = np.empty(
            (0, 128),
            dtype=np.float32
        )

        student_names = np.array([], dtype=str)

        student_roll_numbers = np.array([], dtype=str)

        recognition_history.clear()

        current_student_name = None

        current_status = "Face model is being updated."

        unknown_sound_played = False

        last_recorded.clear()

    print("Student embeddings cleared.")


# ==========================================
# RELOAD STUDENT EMBEDDINGS
# ==========================================

def reload_student_embeddings():

    global student_embeddings
    global student_names
    global student_roll_numbers
    global current_student_name
    global current_status
    global unknown_sound_played

    (
        new_embeddings,
        new_names,
        new_roll_numbers
    ) = load_embeddings_from_file()

    with state_lock:

        student_embeddings = new_embeddings

        student_names = new_names

        student_roll_numbers = new_roll_numbers

        recognition_history.clear()

        current_student_name = None

        current_status = "Face model updated successfully."

        unknown_sound_played = False

        last_recorded.clear()

    print(
        "Updated student embeddings:",
        len(student_embeddings)
    )

    return len(student_embeddings)


# ==========================================
# START CAMERA
# ==========================================

def get_camera():

    global camera
    global camera_active

    with camera_lock:

        if camera is None or not camera.isOpened():

            camera = cv2.VideoCapture(0)

            if not camera.isOpened():

                camera.release()
                camera = None
                camera_active = False

                raise RuntimeError(
                    "Unable to open webcam."
                )

            camera.set(
                cv2.CAP_PROP_BUFFERSIZE,
                1
            )

        camera_active = True

        print("Camera started successfully.")

        return camera


# ==========================================
# STOP CAMERA
# ==========================================

def close_camera():

    global camera
    global camera_active
    global current_student_name
    global current_status
    global unknown_sound_played

    with camera_lock:

        camera_active = False

        if camera is not None:

            if camera.isOpened():
                camera.release()

            camera = None

    with state_lock:

        current_student_name = None

        current_status = "Camera stopped."

        unknown_sound_played = False

        recognition_history.clear()

    print("Camera released successfully.")


# ==========================================
# UNKNOWN PERSON ALERT
# ==========================================

def play_unknown_alert():

    try:

        if winsound:

            winsound.Beep(1200, 700)

        print("ALERT: Unknown person detected!")

    except Exception as error:

        print("Sound Error:", error)


# ==========================================
# RECOGNIZE STUDENT
# ==========================================

def recognize_student(face_feature):

    best_name = "UNKNOWN"
    best_score = -1.0

    for index, stored_embedding in enumerate(
        student_embeddings
    ):

        stored_feature = stored_embedding.reshape(
            1, -1
        ).astype(np.float32)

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
# PROCESS FRAME
# ==========================================

def process_frame(frame):

    global current_student_name
    global current_status
    global unknown_sound_played

    height, width = frame.shape[:2]

    detector.setInputSize(
        (width, height)
    )

    _, faces = detector.detect(frame)

    display_text = "No Face Detected"

    similarity_text = "SFace Similarity: N/A"

    color = (0, 0, 255)

    if faces is None or len(faces) == 0:

        recognition_history.clear()

        current_student_name = None

        unknown_sound_played = False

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

    else:

        face_data = faces[0]

        x, y, w, h = face_data[:4].astype(int)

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

                    display_text = (
                        "UNKNOWN PERSON - ALERT!"
                    )

                    color = (0, 0, 255)

                    if not unknown_sound_played:

                        unknown_sound_played = True

                        play_unknown_alert()

            else:

                display_text = "Identity Not Confirmed"

                color = (0, 165, 255)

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

    cv2.putText(
        frame,
        similarity_text,
        (20, 35),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (255, 255, 0),
        2
    )

    current_status = display_text

    return frame


# ==========================================
# GENERATE LIVE VIDEO
# ==========================================

def generate_frames():

    global camera
    global camera_active
    global active_streams
    global current_student_name
    global current_status
    global unknown_sound_played

    cam = None

    stream_registered = False

    try:

        cam = get_camera()

        with camera_lock:

            if camera is not cam or not camera_active:
                return

            active_streams += 1

            stream_registered = True

        while True:

            with camera_lock:

                if (
                    not camera_active
                    or camera is not cam
                    or not cam.isOpened()
                ):
                    break

                success, frame = cam.read()

            if not success:

                time.sleep(0.1)

                continue

            with state_lock:

                processed_frame = process_frame(frame)

            success, buffer = cv2.imencode(
                ".jpg",
                processed_frame
            )

            if not success:
                continue

            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n"
                + buffer.tobytes()
                + b"\r\n"
            )

    except GeneratorExit:

        print("Browser video connection closed.")

    except Exception as error:

        print("Video Stream Error:", error)

    finally:

        if stream_registered:

            with camera_lock:

                active_streams = max(
                    0,
                    active_streams - 1
                )

                if (
                    active_streams == 0
                    and camera is cam
                ):

                    camera_active = False

                    if cam.isOpened():
                        cam.release()

                    camera = None

                    print(
                        "Video stream camera released."
                    )

            with state_lock:

                if active_streams == 0:

                    current_student_name = None

                    current_status = "Camera stopped."

                    unknown_sound_played = False

                    recognition_history.clear()


# ==========================================
# GET CURRENT STUDENT
# ==========================================

def get_current_student():

    with state_lock:

        return {
            "student_name": current_student_name,
            "status": current_status
        }


# ==========================================
# SAVE ENTRY OR EXIT
# ==========================================

def save_movement(movement_type):

    global last_recorded

    if movement_type not in ["Entry", "Exit"]:

        return False, "Invalid movement type."

    with state_lock:

        student_name = current_student_name

        if student_name is None:

            return (
                False,
                "No registered student is currently confirmed."
            )

        key = (student_name, movement_type)

        current_time = time.time()

        if key in last_recorded:

            if current_time - last_recorded[key] < 2:

                return (
                    False,
                    "Please wait before recording again."
                )

        success = record_movement(
            student_name,
            movement_type
        )

        if not success:

            return (
                False,
                "Movement could not be saved. "
                "Check the student's current status."
            )

        last_recorded[key] = current_time

        return True, (
            f"{movement_type} recorded successfully "
            f"for {student_name}."
        )


# ==========================================
# APPLICATION EXIT
# ==========================================

atexit.register(close_camera)
