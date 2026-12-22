
from werkzeug.security import generate_password_hash
from database import create_connection
import getpass

username = input("Enter Registration Staff Username: ").strip()
password = getpass.getpass("Enter Registration Staff Password: ")
confirm_password = getpass.getpass("Confirm Password: ")

if not username or not password:
    print("Username and password cannot be empty.")

elif password != confirm_password:
    print("Passwords do not match.")

else:
    connection = create_connection()

    if connection is None:
        print("Database connection failed!")

    else:
        cursor = connection.cursor()

        try:
            password_hash = generate_password_hash(password)

            cursor.execute("""
                INSERT INTO registration_staff
                (username, password_hash)
                VALUES (%s, %s)
            """, (username, password_hash))

            connection.commit()
            print("Registration Staff Account Created Successfully!")

        except Exception as error:
            connection.rollback()
            print("Error:", error)

        finally:
            cursor.close()
            connection.close()
