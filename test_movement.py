
from database import create_connection
from datetime import datetime

connection = create_connection()

if connection is None:
    print("Database connection failed!")
    raise SystemExit

cursor = connection.cursor()

try:
    # Check which database is connected
    cursor.execute("SELECT DATABASE()")
    print("Connected Database:", cursor.fetchone()[0])

    # Display registered students
    cursor.execute(
        "SELECT student_id, roll_number, student_name FROM students"
    )

    print("\nREGISTERED STUDENTS:")
    for student in cursor.fetchall():
        print(student)

    # Insert a test movement for Prathyaksha
    cursor.execute(
        "SELECT student_id FROM students WHERE roll_number = %s",
        ("s012",)
    )

    student = cursor.fetchone()

    if student is None:
        print("\nStudent s012 not found!")
    else:
        now = datetime.now()

        cursor.execute(
            """
            INSERT INTO movement_records
            (student_id, movement_type, movement_date, movement_time)
            VALUES (%s, %s, %s, %s)
            """,
            (student[0], "Exit", now.date(), now.time())
        )

        connection.commit()
        print("\nTEST MOVEMENT INSERTED SUCCESSFULLY!")

    # Display all movement records
    cursor.execute("SELECT * FROM movement_records")
    print("\nMOVEMENT RECORDS:")

    for record in cursor.fetchall():
        print(record)

except Exception as error:
    connection.rollback()
    print("ERROR:", error)

finally:
    cursor.close()
    connection.close()
