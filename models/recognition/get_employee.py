import os
import sys

APP_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

from database.db_manager import DatabaseManager


def get_employee(employee_id):

    db = DatabaseManager()
    with db.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM employees WHERE employee_id=?",
            (employee_id,)
        )
        employee = cursor.fetchone()

    return tuple(employee) if employee else None


employee = get_employee("Emp001")

print(employee)