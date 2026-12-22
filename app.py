
import subprocess
import sys
import cv2
import os
import re
import base64
import numpy as np

from flask import (
    Flask, render_template, request,
    redirect, url_for, session, flash,
    Response, jsonify
)

from werkzeug.security import check_password_hash
from database import create_connection
from functools import wraps
from datetime import datetime

# CAMERA RECOGNITION IMPORTS

from camera_recognition import (
    generate_frames,
    get_current_student,
    save_movement,
    close_camera,
    reload_student_embeddings,
    clear_student_embeddings
)


app = Flask(__name__)
app.secret_key = "hostel-security-development-secret-change-later"


# ==========================================
# MAIN HOME DASHBOARD
# ==========================================

@app.route("/")
@app.route("/main-dashboard")
def main_dashboard():

    return render_template("main_dashboard.html")


# ==========================================
# LOGIN DECORATORS
# ==========================================

def login_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if "warden_id" not in session:
            return redirect(url_for("login"))

        return function(*args, **kwargs)

    return wrapper


def registration_login_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if "registration_staff_id" not in session:
            return redirect(url_for("registration_login"))

        return function(*args, **kwargs)

    return wrapper


# ==========================================
# WARDEN LOGIN
# ==========================================

@app.route("/login", methods=["GET", "POST"])
@app.route("/warden-login", methods=["GET", "POST"])
def login():

    close_camera()

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        connection = create_connection()

        if connection is None:
            flash("Database connection failed.")
            return render_template("login.html")

        cursor = connection.cursor(dictionary=True)

        try:

            cursor.execute(
                """
                SELECT warden_id, username, password_hash
                FROM warden
                WHERE username = %s
                """,
                (username,)
            )

            warden = cursor.fetchone()

            if warden and check_password_hash(
                warden["password_hash"], password
            ):

                session.pop("registration_staff_id", None)
                session.pop("registration_staff_username", None)

                session["warden_id"] = warden["warden_id"]
                session["warden_username"] = warden["username"]

                return redirect(url_for("dashboard"))

            flash("Invalid username or password.")

        except Exception as error:

            print("Login Error:", error)
            flash("Something went wrong. Please try again.")

        finally:

            cursor.close()
            connection.close()

    return render_template("login.html")


# ==========================================
# WARDEN DASHBOARD
# ==========================================

@app.route("/dashboard")
@login_required
def dashboard():

    close_camera()

    connection = create_connection()

    if connection is None:
        return "Database connection failed."

    cursor = connection.cursor(dictionary=True)

    try:

        search_query = request.args.get("search", "").strip()
        status_filter = request.args.get("status", "All")

        if status_filter not in ["All", "Inside", "Outside"]:
            status_filter = "All"

        movement_type = request.args.get("movement_type", "All")
        selected_date = request.args.get("movement_date", "").strip()
        selected_student = request.args.get("student_id", "").strip()

        if movement_type not in ["All", "Entry", "Exit"]:
            movement_type = "All"

        if selected_date:

            try:
                datetime.strptime(selected_date, "%Y-%m-%d")

            except ValueError:
                selected_date = ""

        if selected_student:

            try:
                selected_student = int(selected_student)

                if selected_student <= 0:
                    selected_student = ""

            except ValueError:
                selected_student = ""

        # ACTIVE STUDENTS ONLY

        cursor.execute(
            """
            SELECT
                s.student_id,
                s.roll_number,
                s.student_name,
                s.department,
                (
                    SELECT m.movement_type
                    FROM movement_records m
                    WHERE m.student_id = s.student_id
                    ORDER BY m.record_id DESC
                    LIMIT 1
                ) AS last_movement
            FROM students s
            WHERE s.is_active = 1
            ORDER BY s.student_name
            """
        )

        all_students = cursor.fetchall()

        inside_count = 0
        outside_count = 0

        for student in all_students:

            if student["last_movement"] == "Exit":

                student["status"] = "Outside"
                outside_count += 1

            else:

                student["status"] = "Inside"
                inside_count += 1

        # SEARCH STUDENTS

        search_lower = search_query.casefold()

        students = [
            student for student in all_students
            if (
                search_lower in str(
                    student["student_name"] or ""
                ).casefold()

                or search_lower in str(
                    student["roll_number"] or ""
                ).casefold()

                or search_lower in str(
                    student["department"] or ""
                ).casefold()
            )
        ]

        if status_filter != "All":

            students = [
                student for student in students
                if student["status"] == status_filter
            ]

        # VALIDATE STUDENT FILTER

        if selected_student:

            valid_student_ids = {
                student["student_id"]
                for student in all_students
            }

            if selected_student not in valid_student_ids:
                selected_student = ""

        # MOVEMENT HISTORY

        movement_sql = """
            SELECT
                m.record_id,
                s.student_id,
                s.roll_number,
                s.student_name,
                s.department,
                m.movement_type,
                m.movement_date,
                m.movement_time
            FROM movement_records m
            JOIN students s ON m.student_id = s.student_id
            WHERE 1=1
        """

        movement_values = []

        if movement_type != "All":

            movement_sql += " AND m.movement_type = %s"
            movement_values.append(movement_type)

        if selected_date:

            movement_sql += " AND m.movement_date = %s"
            movement_values.append(selected_date)

        if selected_student:

            movement_sql += " AND m.student_id = %s"
            movement_values.append(selected_student)

        movement_sql += """
            ORDER BY m.movement_date DESC, m.movement_time DESC
            LIMIT 100
        """

        cursor.execute(movement_sql, tuple(movement_values))

        movements = cursor.fetchall()

        return render_template(
            "dashboard.html",
            students=students,
            movements=movements,
            total_students=len(all_students),
            inside_count=inside_count,
            outside_count=outside_count,
            warden_username=session.get("warden_username"),
            search_query=search_query,
            status_filter=status_filter,
            movement_type=movement_type,
            selected_date=selected_date,
            selected_student=selected_student,
            all_students=all_students
        )

    except Exception as error:

        print("Dashboard Error:", error)
        return "Unable to load dashboard."

    finally:

        cursor.close()
        connection.close()


# ==========================================
# WARDEN LOGOUT
# ==========================================

@app.route("/logout")
@login_required
def logout():

    close_camera()
    session.clear()

    return redirect(url_for("login"))


# ==========================================
# REGISTRATION STAFF LOGIN
# ==========================================

@app.route("/registration-login", methods=["GET", "POST"])
def registration_login():

    close_camera()

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        connection = create_connection()

        if connection is None:

            flash("Database connection failed.")
            return render_template("registration_login.html")

        cursor = connection.cursor(dictionary=True)

        try:

            cursor.execute(
                """
                SELECT staff_id, username, password_hash
                FROM registration_staff
                WHERE username = %s
                """,
                (username,)
            )

            staff = cursor.fetchone()

            if staff and check_password_hash(
                staff["password_hash"], password
            ):

                session.pop("warden_id", None)
                session.pop("warden_username", None)

                session["registration_staff_id"] = staff["staff_id"]
                session["registration_staff_username"] = staff["username"]

                return redirect(url_for("registration_dashboard"))

            flash("Invalid username or password.")

        except Exception as error:

            print("Registration Login Error:", error)
            flash("Something went wrong. Please try again.")

        finally:

            cursor.close()
            connection.close()

    return render_template("registration_login.html")


# ==========================================
# STOP MAIN CAMERA
# ==========================================

@app.route("/stop-camera", methods=["POST"])
def stop_camera():

    close_camera()

    return jsonify({
        "success": True,
        "message": "Camera stopped."
    })


# ==========================================
# LIVE CAMERA VIDEO
# ==========================================

@app.route("/video-feed")
def video_feed():

    return Response(
        generate_frames(),
        mimetype="multipart/x-mixed-replace; boundary=frame"
    )


# ==========================================
# GET CURRENT RECOGNITION STATUS
# ==========================================

@app.route("/current-student")
def current_student():

    return jsonify(get_current_student())


# ==========================================
# RECORD ENTRY OR EXIT
# ==========================================

@app.route("/record-movement", methods=["POST"])
def record_student_movement():

    data = request.get_json(silent=True) or {}

    movement_type = data.get("movement_type")

    success, message = save_movement(movement_type)

    return jsonify({
        "success": success,
        "message": message
    })


# ==========================================
# REGISTRATION STAFF DASHBOARD
# ==========================================

@app.route("/registration-dashboard")
@registration_login_required
def registration_dashboard():

    close_camera()

    return render_template(
        "registration_dashboard.html",
        staff_username=session.get("registration_staff_username")
    )


# ==========================================
# REGISTRATION STAFF LOGOUT
# ==========================================

@app.route("/registration-logout")
@registration_login_required
def registration_logout():

    close_camera()
    session.clear()

    return redirect(url_for("registration_login"))


# ==========================================
# STUDENT REGISTRATION
# ==========================================

@app.route("/register-student", methods=["GET", "POST"])
@registration_login_required
def register_student():

    close_camera()

    if request.method == "POST":

        roll_number = request.form.get("roll_number", "").strip()
        student_name = request.form.get("student_name", "").strip()
        department = request.form.get("department", "").strip()
        face_image = request.form.get("face_image", "")

        if not all([
            roll_number,
            student_name,
            department,
            face_image
        ]):

            flash("Please complete all details and capture a face.")
            return redirect(url_for("register_student"))

        # DECODE CAMERA IMAGE

        try:

            if "," not in face_image:
                raise ValueError("Invalid image format.")

            image_data = face_image.split(",", 1)[1]

            image_bytes = base64.b64decode(
                image_data,
                validate=True
            )

            if len(image_bytes) > 5 * 1024 * 1024:
                raise ValueError("Image is too large.")

            image_array = np.frombuffer(
                image_bytes,
                dtype=np.uint8
            )

            frame = cv2.imdecode(
                image_array,
                cv2.IMREAD_COLOR
            )

            if frame is None:
                raise ValueError("Could not read image.")

        except Exception:

            flash("Invalid captured image. Please capture again.")
            return redirect(url_for("register_student"))

        # DETECT EXACTLY ONE FACE

        face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades +
            "haarcascade_frontalface_default.xml"
        )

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

        if len(faces) != 1:

            flash(
                "Please capture an image with exactly one clear face."
            )
            return redirect(url_for("register_student"))

        x, y, w, h = faces[0]

        face = gray[y:y+h, x:x+w]

        safe_roll = re.sub(
            r"[^A-Za-z0-9_-]",
            "_",
            roll_number
        )

        safe_name = re.sub(
            r"[^A-Za-z0-9_-]",
            "_",
            student_name
        )

        project_folder = os.path.dirname(
            os.path.abspath(__file__)
        )

        folder = os.path.join(
            project_folder,
            "registered_faces"
        )

        os.makedirs(folder, exist_ok=True)

        filename = f"{safe_roll}_{safe_name}.jpg"
        final_path = os.path.join(folder, filename)

        temporary_path = os.path.join(
            folder,
            f"{safe_roll}_capture.tmp.jpg"
        )

        if not cv2.imwrite(temporary_path, face):

            flash("Could not save the face image.")
            return redirect(url_for("register_student"))

        connection = create_connection()

        if connection is None:

            if os.path.exists(temporary_path):
                os.remove(temporary_path)

            flash("Database connection failed.")
            return redirect(url_for("register_student"))

        cursor = connection.cursor()

        try:

            cursor.execute(
                """
                SELECT student_id
                FROM students
                WHERE roll_number = %s
                """,
                (roll_number,)
            )

            existing_student = cursor.fetchone()

            if existing_student:

                cursor.execute(
                    """
                    UPDATE students
                    SET student_name = %s,
                        department = %s,
                        is_active = 1
                    WHERE roll_number = %s
                    """,
                    (
                        student_name,
                        department,
                        roll_number
                    )
                )

            else:

                cursor.execute(
                    """
                    INSERT INTO students
                    (roll_number, student_name, department)
                    VALUES (%s, %s, %s)
                    """,
                    (
                        roll_number,
                        student_name,
                        department
                    )
                )

            backup_path = None

            if os.path.exists(final_path):

                backup_path = final_path + ".bak"
                os.replace(final_path, backup_path)

            try:

                os.replace(
                    temporary_path,
                    final_path
                )

                connection.commit()

                if backup_path and os.path.exists(backup_path):
                    os.remove(backup_path)

            except Exception:

                connection.rollback()

                if os.path.exists(final_path):
                    os.remove(final_path)

                if backup_path and os.path.exists(backup_path):
                    os.replace(backup_path, final_path)

                raise

            flash("Student registration completed successfully!")
            return redirect(url_for("registration_dashboard"))

        except Exception as error:

            connection.rollback()
            print("Student Registration Error:", error)

            if os.path.exists(temporary_path):
                os.remove(temporary_path)

            flash("Registration failed. Please check the details.")

        finally:

            cursor.close()
            connection.close()

    return render_template("register_student.html")


# ==========================================
# VIEW REGISTERED STUDENTS
# ==========================================

@app.route("/registered-students")
@registration_login_required
def registered_students():

    close_camera()

    connection = create_connection()

    if connection is None:
        return "Database connection failed."

    cursor = connection.cursor(dictionary=True)

    try:

        cursor.execute(
            """
            SELECT
                student_id,
                roll_number,
                student_name,
                department,
                created_at,
                is_active
            FROM students
            ORDER BY is_active DESC, student_name
            """
        )

        students = cursor.fetchall()

        return render_template(
            "registered_students.html",
            students=students
        )

    except Exception as error:

        print("Registered Students Error:", error)
        return "Unable to load student records."

    finally:

        cursor.close()
        connection.close()


# ==========================================
# TRAIN FACE RECOGNITION MODEL
# ==========================================

@app.route("/train-face-model", methods=["POST"])
@registration_login_required
def train_face_model():

    close_camera()

    try:

        project_folder = os.path.dirname(
            os.path.abspath(__file__)
        )

        training_script = os.path.join(
            project_folder,
            "train_sface.py"
        )

        result = subprocess.run(
            [sys.executable, training_script],
            cwd=project_folder,
            capture_output=True,
            text=True,
            timeout=180
        )

        if result.returncode == 0:

            print("Training Output:")
            print(result.stdout)

            try:
                reload_student_embeddings()
                flash("Face model trained successfully!")

            except Exception as error:
                print("Model Reload Error:", error)
                flash(
                    "Training completed, but the new model "
                    "could not be loaded. Check the terminal."
                )

        else:

            print("Training Error:")
            print(result.stderr)

            flash(
                "Face model training failed. "
                "Check the VS Code terminal."
            )

    except subprocess.TimeoutExpired:

        flash("Training took too long. Please try again.")

    except Exception as error:

        print("Training Error:", error)
        flash("Unable to train the face model.")

    return redirect(url_for("registration_dashboard"))


# ==========================================
# EDIT STUDENT DETAILS
# ==========================================

@app.route(
    "/edit-student/<int:student_id>",
    methods=["GET", "POST"]
)
@registration_login_required
def edit_student(student_id):

    close_camera()

    connection = create_connection()

    if connection is None:
        return "Database connection failed."

    cursor = connection.cursor(dictionary=True)

    try:

        if request.method == "POST":

            roll_number = request.form.get(
                "roll_number", ""
            ).strip()

            student_name = request.form.get(
                "student_name", ""
            ).strip()

            department = request.form.get(
                "department", ""
            ).strip()

            if not all([
                roll_number,
                student_name,
                department
            ]):

                flash("Please fill in all student details.")

                return redirect(url_for(
                    "edit_student",
                    student_id=student_id
                ))

            cursor.execute(
                """
                SELECT student_id
                FROM students
                WHERE student_id = %s AND is_active = 1
                """,
                (student_id,)
            )

            if cursor.fetchone() is None:

                flash("Active student not found.")
                return redirect(url_for("registered_students"))

            cursor.execute(
                """
                SELECT student_id
                FROM students
                WHERE roll_number = %s
                  AND student_id != %s
                """,
                (roll_number, student_id)
            )

            if cursor.fetchone():

                flash(
                    "This roll number already belongs "
                    "to another student."
                )

                return redirect(url_for(
                    "edit_student",
                    student_id=student_id
                ))

            cursor.execute(
                """
                UPDATE students
                SET roll_number = %s,
                    student_name = %s,
                    department = %s
                WHERE student_id = %s
                  AND is_active = 1
                """,
                (
                    roll_number,
                    student_name,
                    department,
                    student_id
                )
            )

            connection.commit()

            flash("Student details updated successfully!")
            return redirect(url_for("registered_students"))

        cursor.execute(
            """
            SELECT
                student_id,
                roll_number,
                student_name,
                department
            FROM students
            WHERE student_id = %s AND is_active = 1
            """,
            (student_id,)
        )

        student = cursor.fetchone()

        if student is None:

            flash("Active student not found.")
            return redirect(url_for("registered_students"))

        return render_template(
            "edit_student.html",
            student=student
        )

    except Exception as error:

        connection.rollback()
        print("Edit Student Error:", error)

        flash("Unable to update student details.")
        return redirect(url_for("registered_students"))

    finally:

        cursor.close()
        connection.close()


# ==========================================
# DEACTIVATE STUDENT
# ==========================================

@app.route(
    "/deactivate-student/<int:student_id>",
    methods=["POST"]
)
@registration_login_required
def deactivate_student(student_id):

    close_camera()

    connection = create_connection()

    if connection is None:

        flash("Database connection failed.")
        return redirect(url_for("registered_students"))

    cursor = connection.cursor()

    try:

        cursor.execute(
            """
            UPDATE students
            SET is_active = 0
            WHERE student_id = %s
              AND is_active = 1
            """,
            (student_id,)
        )

        if cursor.rowcount == 0:

            connection.rollback()
            flash("Student not found or already inactive.")

        else:

            connection.commit()

            flash(
                "Student deactivated successfully. "
                "Movement history has been preserved."
            )

    except Exception as error:

        connection.rollback()
        print("Deactivate Student Error:", error)

        flash("Unable to deactivate student.")

    finally:

        cursor.close()
        connection.close()

    return redirect(url_for("registered_students"))


# ==========================================
# ACTIVATE STUDENT
# ==========================================

@app.route(
    "/activate-student/<int:student_id>",
    methods=["POST"]
)
@registration_login_required
def activate_student(student_id):

    close_camera()

    connection = create_connection()

    if connection is None:

        flash("Database connection failed.")
        return redirect(url_for("registered_students"))

    cursor = connection.cursor()

    try:

        cursor.execute(
            """
            UPDATE students
            SET is_active = 1
            WHERE student_id = %s
              AND is_active = 0
            """,
            (student_id,)
        )

        if cursor.rowcount == 0:

            connection.rollback()
            flash("Student not found or already active.")

        else:

            connection.commit()
            flash("Student activated successfully!")

    except Exception as error:

        connection.rollback()
        print("Activate Student Error:", error)

        flash("Unable to activate student.")

    finally:

        cursor.close()
        connection.close()

    return redirect(url_for("registered_students"))


# ==========================================
# DELETE INDIVIDUAL STUDENT - WARDEN ONLY
# ==========================================

@app.route(
    "/delete-student/<int:student_id>",
    methods=["POST"]
)
@login_required
def delete_student(student_id):

    # Stop the camera before changing recognition data
    close_camera()

    connection = create_connection()

    if connection is None:

        flash("Database connection failed. Student was not deleted.")
        return redirect(url_for("dashboard"))

    cursor = connection.cursor(dictionary=True)

    # PHASE 1: DELETE DATABASE RECORDS

    try:

        cursor.execute(
            """
            SELECT student_id, roll_number, student_name
            FROM students
            WHERE student_id = %s
            FOR UPDATE
            """,
            (student_id,)
        )

        student = cursor.fetchone()

        if student is None:

            connection.rollback()
            flash("Student not found.")
            return redirect(url_for("dashboard"))

        roll_number = str(student["roll_number"])
        student_name = str(student["student_name"])

        # Delete only the selected student's movement history
        cursor.execute(
            """
            DELETE FROM movement_records
            WHERE student_id = %s
            """,
            (student_id,)
        )

        # Delete only the selected student's details
        cursor.execute(
            """
            DELETE FROM students
            WHERE student_id = %s
            """,
            (student_id,)
        )

        connection.commit()

        print(
            "Deleted database records for:",
            student_name,
            roll_number
        )

    except Exception as error:

        connection.rollback()

        print("Student Database Deletion Error:", error)

        flash(
            "Unable to delete student from the database. "
            "No database changes were saved."
        )

        return redirect(url_for("dashboard"))

    finally:

        cursor.close()
        connection.close()

    # PHASE 2: DELETE THE SELECTED STUDENT'S FACE PHOTOS

    project_folder = os.path.dirname(
        os.path.abspath(__file__)
    )

    faces_folder = os.path.join(
        project_folder,
        "registered_faces"
    )

    safe_roll = re.sub(
        r"[^A-Za-z0-9_-]",
        "_",
        roll_number
    )

    photos_deleted = True

    try:

        if os.path.isdir(faces_folder):

            for filename in os.listdir(faces_folder):

                if (
                    filename.lower().startswith(
                        safe_roll.lower() + "_"
                    )
                    and filename.lower().endswith(
                        (".jpg", ".jpeg", ".png")
                    )
                ):

                    file_path = os.path.join(
                        faces_folder,
                        filename
                    )

                    try:

                        os.remove(file_path)
                        print("Deleted face photo:", filename)

                    except OSError as error:

                        photos_deleted = False
                        print("Photo Deletion Error:", error)

    except Exception as error:

        photos_deleted = False
        print("Face Folder Error:", error)

    # PHASE 3: CLEAR OLD IN-MEMORY RECOGNITION DATA

    try:

        clear_student_embeddings()

    except Exception as error:

        print("Clear Embeddings Error:", error)

        flash(
            "Student database record was deleted, but recognition "
            "data could not be cleared. Please restart the application."
        )

        return redirect(url_for("dashboard"))

    # PHASE 4: REBUILD MODEL USING REMAINING ACTIVE STUDENTS

    training_script = os.path.join(
        project_folder,
        "train_sface.py"
    )

    try:

        result = subprocess.run(
            [sys.executable, training_script],
            cwd=project_folder,
            capture_output=True,
            text=True,
            timeout=180
        )

        print("Face Model Training Output:")
        print(result.stdout)

        if result.returncode == 0:

            try:

                reload_student_embeddings()

                if photos_deleted:

                    flash(
                        f"{student_name} and their movement history "
                        "were permanently deleted successfully."
                    )

                else:

                    flash(
                        f"{student_name} was deleted from the database, "
                        "but some face photos could not be removed. "
                        "Check the terminal."
                    )

            except Exception as error:

                print("Face Model Reload Error:", error)

                clear_student_embeddings()

                flash(
                    f"{student_name} was deleted, but the new face "
                    "model could not be loaded. Recognition is "
                    "temporarily unavailable until the model is fixed."
                )

        else:

            print("Face Model Training Error:")
            print(result.stderr)

            clear_student_embeddings()

            flash(
                f"{student_name} was deleted, but face model "
                "retraining failed. Recognition is temporarily "
                "unavailable until the model is rebuilt."
            )

    except subprocess.TimeoutExpired:

        clear_student_embeddings()

        flash(
            f"{student_name} was deleted, but face model training "
            "timed out. Recognition is temporarily unavailable."
        )

    except Exception as error:

        print("Delete Student Model Error:", error)

        clear_student_embeddings()

        flash(
            f"{student_name} was deleted, but the face model "
            "could not be rebuilt. Check the terminal."
        )

    return redirect(url_for("dashboard"))


# ==========================================
# RUN FLASK APPLICATION
# ==========================================

if __name__ == "__main__":

    app.run(
        debug=True,
        use_reloader=False,
        host="127.0.0.1",
        port=5000
    )
