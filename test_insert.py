from database import create_connection

connection = create_connection()

if connection:
    cursor = connection.cursor()

    try:
        cursor.execute("""
            INSERT INTO students
            (roll_number, student_name)
            VALUES (%s, %s)
        """, ("TEST001", "Test Student"))

        connection.commit()

        print("Student inserted successfully!")
        print("New student ID:", cursor.lastrowid)

    except Exception as error:
        connection.rollback()
        print("Insert Error:", error)

    finally:
        cursor.close()
        connection.close()

else:
    print("Database connection failed!")