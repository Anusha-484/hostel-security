
from werkzeug.security import generate_password_hash
from database import create_connection
import getpass

username = input("Enter Warden Username: ").strip()
new_password = getpass.getpass("Enter New Password: ")
confirm_password = getpass.getpass("Confirm New Password: ")

if not new_password:
    print("Password cannot be empty.")
    raise SystemExit

if new_password != confirm_password:
    print("Passwords do not match!")
    raise SystemExit

connection = create_connection()

if connection is None:
    raise SystemExit("Database connection failed.")

cursor = connection.cursor()

try:
    password_hash = generate_password_hash(new_password)

    cursor.execute(
        """
        UPDATE warden
        SET password_hash = %s
        WHERE username = %s
        """,
        (password_hash, username)
    )

    connection.commit()

    if cursor.rowcount == 1:
        print("Warden password changed successfully!")
    else:
        print("Warden username not found.")

except Exception as error:
    connection.rollback()
    print("Error:", error)

finally:
    cursor.close()
    connection.close()
