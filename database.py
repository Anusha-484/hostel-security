
import mysql.connector
from mysql.connector import Error


def create_connection():

    try:
        connection = mysql.connector.connect(
            host="localhost",
            user="root",
            password="Anusha@123456",
            database="hostel_security_db",
            port=3306
        )

        if connection.is_connected():
            print("MySQL Database Connected Successfully!")
            return connection

    except Error as e:
        print("Database Connection Error:", e)

    return None


# Test database connection
if __name__ == "__main__":

    connection = create_connection()

    if connection:
        print("Hostel Security Database is Ready!")

        connection.close()
        print("Database Connection Closed.")
