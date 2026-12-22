
from database import create_connection
from datetime import datetime


def get_student_id(student_name):

    connection = create_connection()

    if connection is None:
        return None

    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            SELECT student_id
            FROM students
            WHERE LOWER(student_name) = LOWER(%s)
            """,
            (student_name,)
        )

        result = cursor.fetchone()

        if result:
            return result[0]

        print("Student not found in MySQL:", student_name)
        return None

    except Exception as error:
        print("Student Search Error:", error)
        return None

    finally:
        cursor.close()
        connection.close()


def get_student_status(student_id, cursor):

    cursor.execute(
        """
        SELECT movement_type
        FROM movement_records
        WHERE student_id = %s
        ORDER BY record_id DESC
        LIMIT 1
        """,
        (student_id,)
    )

    result = cursor.fetchone()

    if result is None:
        return "Inside"

    if result[0] == "Exit":
        return "Outside"

    return "Inside"


def record_movement(student_name, movement_type):

    if movement_type not in ("Entry", "Exit"):
        print("Invalid movement type.")
        return False

    student_id = get_student_id(student_name)

    if student_id is None:
        return False

    connection = create_connection()

    if connection is None:
        return False

    cursor = connection.cursor()

    try:

        current_status = get_student_status(
            student_id, cursor
        )

        if movement_type == "Exit" and current_status == "Outside":
            print("Rejected: Student is already outside.")
            return False

        if movement_type == "Entry" and current_status == "Inside":
            print("Rejected: Student is already inside.")
            return False

        now = datetime.now()

        cursor.execute(
            """
            INSERT INTO movement_records
            (student_id, movement_type, movement_date, movement_time)
            VALUES (%s, %s, %s, %s)
            """,
            (
                student_id,
                movement_type,
                now.date(),
                now.time()
            )
        )

        connection.commit()

        print(
            f"{student_name} - {movement_type} saved in MySQL successfully!"
        )

        return True

    except Exception as error:
        connection.rollback()
        print("Movement Error:", error)
        return False

    finally:
        cursor.close()
        connection.close()


if __name__ == "__main__":
    print("Database Operations Module Ready!")
