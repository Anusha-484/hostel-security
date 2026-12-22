
from werkzeug.security import generate_password_hash
from database import create_connection
import getpass

username = input("Enter Warden Username: ").strip()
password = getpass.getpass("Enter Warden Password: ")

if not username or not password:
    print("Username and password are required.")
    raise SystemExit

password_hash = generate_password_hash(password)

connection = create_connection()

if connection is None:
    raise SystemExit("Database connection failed.")

cursor = connection.cursor()

try:
    cursor.execute(
        """
        INSERT INTO warden (username, password_hash)
        VALUES (%s, %s)
        """,
        (username, password_hash)
    )

    connection.commit()
    print("Warden account created successfully!")

except Exception as error:
    connection.rollback()
    print("Error:", error)

finally:
    cursor.close()
    connection.close()
