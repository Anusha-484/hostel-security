print("Test program started!")

from database import create_connection

print("Import successful!")

connection = create_connection()

if connection:
    print("Connection successful!")

    cursor = connection.cursor()

    cursor.execute("SELECT DATABASE()")
    print("Database:", cursor.fetchone())

    cursor.execute("SELECT * FROM students")
    print("Students:", cursor.fetchall())

    cursor.close()
    connection.close()

else:
    print("Database connection failed!")