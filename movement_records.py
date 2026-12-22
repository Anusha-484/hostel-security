
import csv
import os
from datetime import datetime

FILE_NAME = "movement_records.csv"

# Create CSV file if it does not exist
if not os.path.exists(FILE_NAME):
    with open(FILE_NAME, "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow([
            "Student Name",
            "Movement Type",
            "Date",
            "Time"
        ])


def get_student_status(student_name):

    status = "Inside"

    if not os.path.exists(FILE_NAME):
        return status

    with open(FILE_NAME, "r", newline="") as file:
        reader = csv.DictReader(file)

        for row in reader:
            if row["Student Name"] == student_name:
                if row["Movement Type"] == "Exit":
                    status = "Outside"
                elif row["Movement Type"] == "Entry":
                    status = "Inside"

    return status


def record_movement(student_name, movement_type):

    current_status = get_student_status(student_name)

    if movement_type == "Exit" and current_status == "Outside":
        print("Rejected: Student is already outside.")
        return False

    if movement_type == "Entry" and current_status == "Inside":
        print("Rejected: Student is already inside.")
        return False

    now = datetime.now()

    date = now.strftime("%d-%m-%Y")
    time = now.strftime("%I:%M:%S %p")

    with open(FILE_NAME, "a", newline="") as file:
        writer = csv.writer(file)
        writer.writerow([
            student_name,
            movement_type,
            date,
            time
        ])

    print(
        student_name,
        "-",
        movement_type,
        "recorded at",
        time
    )

    return True
