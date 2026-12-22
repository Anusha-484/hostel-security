
from database import create_connection
from datetime import datetime

def record_unknown_alert(recognition_distance=None):
    connection = create_connection()

    if connection is None:
        print("Alert database connection failed!")
        return False

    cursor = connection.cursor()

    try:
        now = datetime.now()

        cursor.execute(
            """
            INSERT INTO unknown_person_alerts
            (alert_date, alert_time, recognition_distance, alert_message)
            VALUES (%s, %s, %s, %s)
            """,
            (
                now.date(),
                now.time(),
                recognition_distance,
                "Unknown person detected by face recognition"
            )
        )

        connection.commit()
        print("Unknown person alert saved successfully!")
        return True

    except Exception as error:
        connection.rollback()
        print("Alert Error:", error)
        return False

    finally:
        cursor.close()
        connection.close()


if __name__ == "__main__":
    record_unknown_alert()
