import os
import sys

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT_ROOT = APP_DIR
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

from database.db_manager import DatabaseManager

db = DatabaseManager()
with db.get_connection() as conn:
    cursor = conn.cursor()
    rows = cursor.execute(
        "SELECT * FROM employees"
    ).fetchall()

print("\nRegistered Employees:\n")

for row in rows:
    print(tuple(row))