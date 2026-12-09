import os
import re
import sqlite3
from datetime import datetime

# Canonical project and application directory paths (CWD-independent)
APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT_ROOT = APP_DIR

ROOT_DB_PATH = os.path.join(APP_DIR, "database", "system.db")
DEFAULT_DB_PATH = ROOT_DB_PATH


def get_app_dir():
    """Return the absolute path to AI_Human_Recognition_System."""
    return APP_DIR


def get_project_root():
    """Return the absolute path to the project root (AI_Human_Recognition_System)."""
    return PROJECT_ROOT


def get_db_path():
    """Return the absolute path to the SQLite database regardless of CWD."""
    env_path = os.environ.get("OCCUPANCY_DB_PATH")
    if env_path:
        return os.path.abspath(env_path)

    return DEFAULT_DB_PATH


def get_database_url():
    """Return PostgreSQL connection URL from DATABASE_URL env var if configured."""
    url = (os.environ.get("DATABASE_URL") or "").strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    return url


def get_face_database_dir():
    """Return the canonical absolute path to face_database directory."""
    return os.path.join(APP_DIR, "face_database")


def get_face_trainer_path():
    """Return the canonical absolute path to models/face_trainer.yml."""
    return os.path.join(APP_DIR, "models", "face_trainer.yml")


def get_label_map_path():
    """Return the canonical absolute path to models/label_map.json alongside face_trainer.yml."""
    return os.path.join(os.path.dirname(get_face_trainer_path()), "label_map.json")


def get_settings_path():
    """Return path to config/settings.yaml."""
    return os.path.join(APP_DIR, "config", "settings.yaml")


def load_settings():
    """Load configuration from config/settings.yaml with safe defaults."""
    defaults = {
        "system": {"deployment_mode": "PRODUCTION"},
        "camera": {"primary_index": 0, "fallback_index": 1, "frame_width": 1040, "frame_height": 560},
        "security": {"capacity_limit": 50},
        "attendance": {"late_threshold": "09:00:00"},
        "backup": {"auto_backup_enabled": True, "interval_hours": 24},
    }
    cfg_path = get_settings_path()
    if os.path.exists(cfg_path):
        try:
            import yaml
            with open(cfg_path, "r", encoding="utf-8") as f:
                loaded = yaml.safe_load(f) or {}
            if isinstance(loaded, dict):
                for k, v in loaded.items():
                    if isinstance(v, dict) and isinstance(defaults.get(k), dict):
                        defaults[k].update(v)
                    else:
                        defaults[k] = v
        except Exception:
            pass
    return defaults


class DuplicatePersonError(ValueError):
    """Raised when registering a person who already matches an existing employee record."""

    def __init__(self, message, matches=None, is_exact_match=False):
        super().__init__(message)
        self.matches = list(matches or [])
        self.is_exact_match = bool(is_exact_match)


class HybridRow(dict):
    """Row mapping supporting both column-name lookup (row['col']) and positional index (row[0])."""

    def __init__(self, pairs):
        super().__init__(pairs)
        self._values = [v for _, v in pairs]

    def __getitem__(self, key):
        if isinstance(key, int):
            return self._values[key]
        return super().__getitem__(key)


def _replace_qmarks_with_percent_s(sql):
    """Convert SQLite '?' parameter placeholders to PostgreSQL '%s' outside string literals."""
    out = []
    in_single = False
    i = 0
    while i < len(sql):
        ch = sql[i]
        if ch == "'":
            in_single = not in_single
            out.append(ch)
        elif ch == "?" and not in_single:
            out.append("%s")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def _translate_sql_for_postgres(sql):
    """Translate SQLite DDL/DML syntax in DatabaseManager to valid PostgreSQL SQL."""
    stripped = sql.strip()
    upper = stripped.upper()
    if upper.startswith("PRAGMA "):
        return "SELECT 1", False
    if upper == "BEGIN IMMEDIATE":
        return "BEGIN", False

    pg_sql = re.sub(
        r"INTEGER\s+PRIMARY\s+KEY\s+AUTOINCREMENT",
        "SERIAL PRIMARY KEY",
        sql,
        flags=re.IGNORECASE,
    )
    pg_sql = re.sub(r"\bDATETIME\b", "TIMESTAMP", pg_sql, flags=re.IGNORECASE)
    pg_sql = _replace_qmarks_with_percent_s(pg_sql)

    wants_id = False
    if upper.startswith("INSERT INTO ") and "RETURNING " not in upper and "ON CONFLICT" not in upper:
        tbl_match = re.match(r"INSERT\s+INTO\s+([a-zA-Z0-9_]+)", stripped, flags=re.IGNORECASE)
        if tbl_match and tbl_match.group(1).lower() in {
            "attendance",
            "occupancy_events",
            "pending_snapshots",
            "security_alerts",
            "audit_logs",
            "app_users",
        }:
            pg_sql = pg_sql.rstrip().rstrip(";") + " RETURNING id"
            wants_id = True
    return pg_sql, wants_id


class PostgresCursorWrapper:
    """Adapter around psycopg2 cursor providing sqlite3-compatible fetch/lastrowid semantics."""

    def __init__(self, raw_cursor):
        self._cur = raw_cursor
        self.lastrowid = None

    def execute(self, sql, params=()):
        pg_sql, wants_id = _translate_sql_for_postgres(sql)
        if params:
            self._cur.execute(pg_sql, params)
        else:
            self._cur.execute(pg_sql)
        if wants_id:
            row = self._cur.fetchone()
            self.lastrowid = row[0] if row is not None else None
        else:
            self.lastrowid = None
        return self

    def _wrap_row(self, row):
        if row is None or not self._cur.description:
            return row
        cols = [d[0] for d in self._cur.description]
        return HybridRow(list(zip(cols, row)))

    def fetchone(self):
        return self._wrap_row(self._cur.fetchone())

    def fetchall(self):
        rows = self._cur.fetchall()
        if not rows or not self._cur.description:
            return rows
        cols = [d[0] for d in self._cur.description]
        return [HybridRow(list(zip(cols, r))) for r in rows]

    @property
    def rowcount(self):
        return self._cur.rowcount

    def __getattr__(self, name):
        return getattr(self._cur, name)


class PostgresConnectionWrapper:
    """Adapter around psycopg2 connection exposing sqlite3-compatible execute()/cursor()."""

    def __init__(self, raw_conn):
        self._conn = raw_conn

    def cursor(self):
        return PostgresCursorWrapper(self._conn.cursor())

    def execute(self, sql, params=()):
        cur = self.cursor()
        cur.execute(sql, params)
        return cur

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()


class ManagedConnection:
    """
    Context manager around SQLite or PostgreSQL connections that guarantees
    commit/rollback + connection close.
    """

    def __init__(self, conn):
        self._conn = conn

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        try:
            if exc_type is None:
                self._conn.commit()
            else:
                self._conn.rollback()
        finally:
            self._conn.close()
        return False

    def __getattr__(self, name):
        return getattr(self._conn, name)


class DatabaseManager:
    """Manages database connection and queries for occupancy, attendance, and employees."""

    def __init__(self, db_path=None, database_url=None):
        self.database_url = (database_url or get_database_url()) if db_path is None else ""
        self.is_postgres = bool(
            self.database_url and self.database_url.startswith("postgresql://")
        )
        self.backend_name = "PostgreSQL" if self.is_postgres else "SQLite"
        self.db_path = os.path.abspath(db_path) if db_path else get_db_path()
        if not self.is_postgres:
            os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self.init_db()

    def get_connection(self):
        """Create and return a configured database connection (PostgreSQL or SQLite WAL)."""
        if self.is_postgres:
            import psycopg2

            raw_conn = psycopg2.connect(self.database_url, connect_timeout=15)
            return ManagedConnection(PostgresConnectionWrapper(raw_conn))

        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 10000;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.execute("PRAGMA foreign_keys = ON;")
        return ManagedConnection(conn)

    def get_table_columns(self, table_name):
        """Return column names for a table across both SQLite and PostgreSQL."""
        clean_tbl = re.sub(r"[^a-zA-Z0-9_]", "", str(table_name))
        with self.get_connection() as conn:
            if self.is_postgres:
                rows = conn.execute(
                    "SELECT column_name FROM information_schema.columns WHERE table_name = ?",
                    (clean_tbl,),
                ).fetchall()
                return {r[0] for r in rows}
            rows = conn.execute(f"PRAGMA table_info({clean_tbl})").fetchall()
            return {r[1] for r in rows}

    def init_db(self):
        """Initialize all required tables and indexes."""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # 1. Employees table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS employees (
                employee_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                department TEXT,
                position TEXT
            )
            """)

            # 2. Attendance table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                employee_id TEXT NOT NULL,
                date TEXT NOT NULL,
                time TEXT NOT NULL
            )
            """)

            # 3. Occupancy Events table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS occupancy_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                track_id INTEGER NOT NULL,
                person_type TEXT NOT NULL,       -- 'KNOWN' or 'UNKNOWN'
                person_id TEXT DEFAULT 'UNKNOWN',-- Employee/Student ID if known
                person_name TEXT DEFAULT 'Unknown Person',
                event_type TEXT NOT NULL,        -- 'ENTRY' or 'EXIT'
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                date TEXT NOT NULL,
                time TEXT NOT NULL,
                current_occupancy INTEGER NOT NULL,
                confidence REAL DEFAULT 0.0
            )
            """)

            # 4. Occupancy Daily Summary table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS occupancy_daily_summary (
                date TEXT PRIMARY KEY,
                total_entries INTEGER DEFAULT 0,
                total_exits INTEGER DEFAULT 0,
                peak_occupancy INTEGER DEFAULT 0,
                current_occupancy INTEGER DEFAULT 0,
                known_inside INTEGER DEFAULT 0,
                unknown_inside INTEGER DEFAULT 0,
                last_updated DATETIME DEFAULT CURRENT_TIMESTAMP
            )
            """)

            # 5. Pending Snapshots table (for unknown persons)
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS pending_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                track_id INTEGER NOT NULL,
                snapshot_path TEXT NOT NULL,
                status TEXT DEFAULT 'PENDING',
                date TEXT NOT NULL,
                time TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
            """)

            # 6. Security Alerts table (unknown visitors, capacity thresholds, incidents)
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS security_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                alert_type TEXT NOT NULL,
                severity TEXT NOT NULL,
                message TEXT NOT NULL,
                track_id INTEGER,
                details TEXT,
                snapshot_path TEXT,
                status TEXT DEFAULT 'ACTIVE',
                acknowledged_by TEXT,
                acknowledged_at TEXT,
                date TEXT NOT NULL,
                time TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
            """)

            # 7. Audit Logs table (all user & administrative actions)
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                role TEXT DEFAULT 'Unknown',
                action TEXT NOT NULL,
                target TEXT DEFAULT '',
                details TEXT DEFAULT '',
                ip_address TEXT DEFAULT '',
                status TEXT DEFAULT 'SUCCESS',
                date TEXT NOT NULL,
                time TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
            """)

            # Indexes for high performance queries
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_occ_events_date ON occupancy_events(date)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_occ_events_type ON occupancy_events(event_type)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_occ_events_track ON occupancy_events(track_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_attendance_date ON attendance(date, employee_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_pending_snap_status ON pending_snapshots(status)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_security_alerts_date ON security_alerts(date)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_security_alerts_type ON security_alerts(alert_type)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_security_alerts_status ON security_alerts(status)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_audit_logs_date ON audit_logs(date)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_audit_logs_action ON audit_logs(action)")

            conn.commit()

    def get_employee(self, employee_id):
        """Look up employee by ID."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM employees WHERE employee_id = ?", (employee_id,))
            row = cursor.fetchone()
            if row:
                return dict(row)
            return None

    def employee_exists(self, employee_id):
        """Return True if an employee ID already exists (case-insensitive)."""
        if not employee_id:
            return False
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM employees WHERE LOWER(employee_id) = LOWER(?)",
                (employee_id.strip(),)
            ).fetchone()
            return row is not None

    def _next_employee_id_from_conn(self, conn, prefix="Emp", width=3, face_db_dir=None):
        """Compute the next sequential employee ID from DB rows and optional face folders."""
        max_num = 0
        rows = conn.execute("SELECT employee_id FROM employees").fetchall()
        for row in rows:
            match = re.search(r"(\d+)$", str(row[0]))
            if match:
                max_num = max(max_num, int(match.group(1)))

        scan_dir = face_db_dir
        if scan_dir is None and self.db_path == ROOT_DB_PATH:
            scan_dir = get_face_database_dir()

        if scan_dir and os.path.isdir(scan_dir):
            for entry in os.listdir(scan_dir):
                if os.path.isdir(os.path.join(scan_dir, entry)):
                    match = re.search(r"(\d+)$", entry)
                    if match:
                        max_num = max(max_num, int(match.group(1)))

        return f"{prefix}{max_num + 1:0{width}d}"

    def generate_next_employee_id(self, prefix="Emp", width=3, face_db_dir=None):
        """Generate the next available sequential employee ID (e.g., Emp001, Emp002)."""
        with self.get_connection() as conn:
            return self._next_employee_id_from_conn(
                conn, prefix=prefix, width=width, face_db_dir=face_db_dir
            )

    @staticmethod
    def _normalize_text(value):
        """Normalize text for duplicate-person comparison (case-folded, collapsed spaces)."""
        return " ".join(str(value or "").strip().lower().split())

    def find_matching_employees(self, name, department="", position=""):
        """
        Return existing employee records matching normalized name, annotated with
        'exact_profile_match' (True when department & position also match or are omitted).
        """
        norm_name = self._normalize_text(name)
        if not norm_name:
            return []
        norm_dept = self._normalize_text(department)
        norm_pos = self._normalize_text(position)

        with self.get_connection() as conn:
            rows = conn.execute("SELECT * FROM employees ORDER BY employee_id ASC").fetchall()

        matches = []
        for row in rows:
            item = dict(row)
            if self._normalize_text(item.get("name")) != norm_name:
                continue
            row_dept = self._normalize_text(item.get("department"))
            row_pos = self._normalize_text(item.get("position"))
            exact_profile = (
                (norm_dept == row_dept and norm_pos == row_pos)
                or (not norm_dept and not norm_pos)
            )
            item["exact_profile_match"] = exact_profile
            matches.append(item)
        return matches

    def update_employee(self, employee_id, name=None, department=None, position=None, face_db_dir=None):
        """Update an existing employee record instead of creating a duplicate ID."""
        clean_id = (employee_id or "").strip()
        if not clean_id:
            raise ValueError("Employee ID is required to update an employee.")

        target_face_root = face_db_dir or get_face_database_dir()

        with self.get_connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute(
                "SELECT * FROM employees WHERE LOWER(employee_id) = LOWER(?)",
                (clean_id,),
            ).fetchone()
            if not existing:
                raise ValueError(f"Employee ID '{clean_id}' not found.")

            canonical_id = existing["employee_id"]
            new_name = existing["name"] if name is None else str(name).strip()
            new_dept = existing["department"] if department is None else str(department).strip()
            new_pos = existing["position"] if position is None else str(position).strip()
            if not new_name:
                raise ValueError("Employee name is required.")

            conn.execute(
                """
                UPDATE employees
                SET name = ?, department = ?, position = ?
                WHERE employee_id = ?
                """,
                (new_name, new_dept, new_pos, canonical_id),
            )

        face_folder = os.path.join(target_face_root, canonical_id)
        os.makedirs(face_folder, exist_ok=True)
        return {
            "employee_id": canonical_id,
            "name": new_name,
            "department": new_dept,
            "position": new_pos,
            "face_folder": face_folder,
            "updated": True,
        }

    def register_employee(
        self,
        name,
        department="",
        position="",
        employee_id=None,
        face_db_dir=None,
        allow_same_name=False,
    ):
        """
        Register a new employee atomically with automatic ID generation,
        duplicate-ID prevention, duplicate-person prevention, and face folder creation.
        """
        clean_name = " ".join((name or "").split())
        clean_dept = (department or "").strip()
        clean_pos = (position or "").strip()
        if not clean_name:
            raise ValueError("Employee name is required.")

        norm_name = self._normalize_text(clean_name)
        norm_dept = self._normalize_text(clean_dept)
        norm_pos = self._normalize_text(clean_pos)
        target_face_root = face_db_dir or get_face_database_dir()

        with self.get_connection() as conn:
            conn.execute("BEGIN IMMEDIATE")

            existing_rows = conn.execute(
                "SELECT * FROM employees ORDER BY employee_id ASC"
            ).fetchall()
            same_name_matches = []
            exact_matches = []
            for row in existing_rows:
                item = dict(row)
                if self._normalize_text(item.get("name")) != norm_name:
                    continue
                row_dept = self._normalize_text(item.get("department"))
                row_pos = self._normalize_text(item.get("position"))
                is_exact = (
                    (norm_dept == row_dept and norm_pos == row_pos)
                    or (not norm_dept and not norm_pos)
                )
                item["exact_profile_match"] = is_exact
                same_name_matches.append(item)
                if is_exact:
                    exact_matches.append(item)

            if exact_matches:
                first = exact_matches[0]
                raise DuplicatePersonError(
                    f"Person '{clean_name}' already exists as {first['employee_id']} "
                    f"({first.get('department') or '-'} / {first.get('position') or '-'}). "
                    f"Update {first['employee_id']} instead of creating a duplicate ID.",
                    matches=exact_matches,
                    is_exact_match=True,
                )

            if same_name_matches and not allow_same_name:
                existing_ids = ", ".join(m["employee_id"] for m in same_name_matches)
                raise DuplicatePersonError(
                    f"An employee named '{clean_name}' already exists ({existing_ids}). "
                    f"Update the existing employee if this is the same person, or confirm "
                    f"distinct identity (allow_same_name=True) before registering a new ID.",
                    matches=same_name_matches,
                    is_exact_match=False,
                )

            if employee_id is None or not str(employee_id).strip():
                assigned_id = self._next_employee_id_from_conn(
                    conn, face_db_dir=target_face_root if (face_db_dir or self.db_path == ROOT_DB_PATH) else None
                )
            else:
                assigned_id = str(employee_id).strip()
                dup = conn.execute(
                    "SELECT employee_id FROM employees WHERE LOWER(employee_id) = LOWER(?)",
                    (assigned_id,)
                ).fetchone()
                if dup:
                    raise ValueError(f"Employee ID '{assigned_id}' already exists.")

            conn.execute(
                """
                INSERT INTO employees (employee_id, name, department, position)
                VALUES (?, ?, ?, ?)
                """,
                (assigned_id, clean_name, clean_dept, clean_pos)
            )

        face_folder = os.path.join(target_face_root, assigned_id)
        os.makedirs(face_folder, exist_ok=True)

        return {
            "employee_id": assigned_id,
            "name": clean_name,
            "department": clean_dept,
            "position": clean_pos,
            "face_folder": face_folder,
        }

    def mark_attendance(self, employee_id, date_str=None, time_str=None):
        """Record attendance for an employee if not already marked today."""
        now = datetime.now()
        date_str = date_str or now.strftime("%Y-%m-%d")
        time_str = time_str or now.strftime("%H:%M:%S")

        with self.get_connection() as conn:
            cursor = conn.cursor()
            # Check if attendance already recorded for this employee today
            cursor.execute(
                "SELECT id FROM attendance WHERE employee_id = ? AND date = ?",
                (employee_id, date_str)
            )
            existing = cursor.fetchone()
            if existing:
                return False, existing["id"]

            cursor.execute(
                "INSERT INTO attendance (employee_id, date, time) VALUES (?, ?, ?)",
                (employee_id, date_str, time_str)
            )
            conn.commit()
            return True, cursor.lastrowid

    def record_occupancy_event(self, track_id, person_type, person_id, person_name,
                               event_type, current_occupancy, confidence=0.0,
                               date_str=None, time_str=None):
        """
        Record an occupancy event (ENTRY or EXIT) and update daily summary.
        Also marks attendance if an identified employee enters.
        """
        now = datetime.now()
        date_str = date_str or now.strftime("%Y-%m-%d")
        time_str = time_str or now.strftime("%H:%M:%S")

        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Insert occupancy event
            cursor.execute("""
            INSERT INTO occupancy_events (
                track_id, person_type, person_id, person_name,
                event_type, date, time, current_occupancy, confidence
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                int(track_id),
                str(person_type).upper(),
                str(person_id),
                str(person_name),
                str(event_type).upper(),
                date_str,
                time_str,
                int(current_occupancy),
                float(confidence or 0.0)
            ))
            event_id = cursor.lastrowid

            # If known employee entered, record attendance if not marked today
            if str(event_type).upper() == "ENTRY" and str(person_type).upper() == "KNOWN" and person_id and person_id != "UNKNOWN":
                cursor.execute(
                    "SELECT id FROM attendance WHERE employee_id = ? AND date = ?",
                    (person_id, date_str)
                )
                if not cursor.fetchone():
                    cursor.execute(
                        "INSERT INTO attendance (employee_id, date, time) VALUES (?, ?, ?)",
                        (person_id, date_str, time_str)
                    )

            conn.commit()
            return event_id

    def update_daily_summary(self, total_entries, total_exits, peak_occupancy,
                             current_occupancy, known_inside, unknown_inside, date_str=None):
        """Upsert today's cumulative occupancy summary."""
        now = datetime.now()
        date_str = date_str or now.strftime("%Y-%m-%d")

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            INSERT INTO occupancy_daily_summary (
                date, total_entries, total_exits, peak_occupancy,
                current_occupancy, known_inside, unknown_inside, last_updated
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
                total_entries = excluded.total_entries,
                total_exits = excluded.total_exits,
                peak_occupancy = excluded.peak_occupancy,
                current_occupancy = excluded.current_occupancy,
                known_inside = excluded.known_inside,
                unknown_inside = excluded.unknown_inside,
                last_updated = excluded.last_updated
            """, (
                date_str,
                int(total_entries),
                int(total_exits),
                int(peak_occupancy),
                int(current_occupancy),
                int(known_inside),
                int(unknown_inside),
                now.strftime("%Y-%m-%d %H:%M:%S")
            ))
            conn.commit()

    def get_daily_summary(self, date_str=None):
        """Fetch the summary for a specific date (defaults to today)."""
        date_str = date_str or datetime.now().strftime("%Y-%m-%d")
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM occupancy_daily_summary WHERE date = ?", (date_str,))
            row = cursor.fetchone()
            if row:
                return dict(row)
            return {
                "date": date_str,
                "total_entries": 0,
                "total_exits": 0,
                "peak_occupancy": 0,
                "current_occupancy": 0,
                "known_inside": 0,
                "unknown_inside": 0
            }

    def get_recent_events(self, limit=50, date_str=None):
        """Retrieve recent occupancy events."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if date_str:
                cursor.execute("""
                SELECT * FROM occupancy_events
                WHERE date = ?
                ORDER BY id DESC LIMIT ?
                """, (date_str, limit))
            else:
                cursor.execute("""
                SELECT * FROM occupancy_events
                ORDER BY id DESC LIMIT ?
                """, (limit,))
            return [dict(r) for r in cursor.fetchall()]

    def reset_today_counts(self, date_str=None):
        """Reset today's occupancy counters to zero."""
        date_str = date_str or datetime.now().strftime("%Y-%m-%d")
        self.update_daily_summary(0, 0, 0, 0, 0, 0, date_str=date_str)

    def upgrade_entry_event_identity(self, track_id, person_id, person_name, confidence=0.0, date_str=None):
        """
        Retroactively update a track's latest UNKNOWN ENTRY event to KNOWN
        and mark daily attendance for the recognized employee.
        """
        now = datetime.now()
        date_str = date_str or now.strftime("%Y-%m-%d")
        time_str = now.strftime("%H:%M:%S")
        updated = False

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id FROM occupancy_events
                WHERE track_id = ? AND date = ? AND event_type = 'ENTRY' AND person_type = 'UNKNOWN'
                ORDER BY id DESC LIMIT 1
                """,
                (int(track_id), date_str)
            )
            row = cursor.fetchone()
            if row:
                cursor.execute(
                    """
                    UPDATE occupancy_events
                    SET person_type = 'KNOWN',
                        person_id = ?,
                        person_name = ?,
                        confidence = ?
                    WHERE id = ?
                    """,
                    (str(person_id), str(person_name), float(confidence or 0.0), row["id"])
                )
                updated = True

            if person_id and person_id != "UNKNOWN":
                cursor.execute(
                    "SELECT id FROM attendance WHERE employee_id = ? AND date = ?",
                    (str(person_id), date_str)
                )
                if not cursor.fetchone():
                    cursor.execute(
                        "INSERT INTO attendance (employee_id, date, time) VALUES (?, ?, ?)",
                        (str(person_id), date_str, time_str)
                    )

        return updated

    # -------------------------------------------------------------------------
    # PHASE 2: ATTENDANCE ANALYTICS & REPORTING QUERIES
    # -------------------------------------------------------------------------
    def get_all_employees(self):
        """Retrieve list of all registered employees ordered by employee_id."""
        with self.get_connection() as conn:
            rows = conn.execute("SELECT * FROM employees ORDER BY employee_id ASC").fetchall()
            return [dict(r) for r in rows]

    @staticmethod
    def calculate_late_minutes(arrival_time_str, late_threshold="09:00:00"):
        """Return late minutes (>0) when arrival_time_str exceeds late_threshold."""
        try:
            t_arr = datetime.strptime(str(arrival_time_str).strip(), "%H:%M:%S")
            t_thr = datetime.strptime(str(late_threshold).strip(), "%H:%M:%S")
            diff_sec = (t_arr - t_thr).total_seconds()
            return int(diff_sec // 60) if diff_sec > 0 else 0
        except Exception:
            return 0

    def get_attendance_records(
        self,
        date_str=None,
        search_query=None,
        employee_id=None,
        department=None,
        status_filter=None,
        late_threshold="09:00:00",
    ):
        """
        Retrieve enriched attendance records joined with employees, including
        ON TIME / LATE status and late_minutes, or ABSENT employees when status_filter='ABSENT'.
        """
        status_norm = (status_filter or "ALL").strip().upper()
        target_date = date_str if date_str and str(date_str).upper() != "ALL" else None
        q = (search_query or "").strip().lower()
        eid_f = (employee_id or "").strip().lower()
        dept_f = (department or "ALL").strip()

        results = []

        if status_norm != "ABSENT":
            sql = """
            SELECT a.id, a.employee_id, a.date, a.time,
                   COALESCE(e.name, a.employee_id) AS name,
                   COALESCE(e.department, '') AS department,
                   COALESCE(e.position, '') AS position
            FROM attendance a
            LEFT JOIN employees e ON a.employee_id = e.employee_id
            WHERE 1=1
            """
            params = []
            if target_date:
                sql += " AND a.date = ?"
                params.append(target_date)
            sql += " ORDER BY a.date DESC, a.time ASC, a.id DESC"

            with self.get_connection() as conn:
                rows = conn.execute(sql, params).fetchall()

            for r in rows:
                item = dict(r)
                late_mins = self.calculate_late_minutes(item["time"], late_threshold)
                item["late_minutes"] = late_mins
                item["status"] = "LATE" if late_mins > 0 else "ON TIME"
                results.append(item)

        if status_norm in ("ALL", "ABSENT") and target_date and status_norm == "ABSENT":
            for emp in self.get_absent_employees(date_str=target_date):
                results.append({
                    "id": "-",
                    "employee_id": emp["employee_id"],
                    "name": emp.get("name", ""),
                    "department": emp.get("department", ""),
                    "position": emp.get("position", ""),
                    "date": target_date,
                    "time": "--:--:--",
                    "status": "ABSENT",
                    "late_minutes": 0,
                })

        filtered = []
        for item in results:
            if status_norm != "ALL" and item["status"] != status_norm:
                continue
            if dept_f and dept_f.upper() != "ALL" and item["department"].lower() != dept_f.lower():
                continue
            if eid_f and eid_f not in item["employee_id"].lower():
                continue
            if q:
                haystack = " ".join([
                    str(item.get("employee_id", "")),
                    str(item.get("name", "")),
                    str(item.get("department", "")),
                    str(item.get("position", "")),
                    str(item.get("status", "")),
                ]).lower()
                if q not in haystack:
                    continue
            filtered.append(item)

        return filtered

    def get_absent_employees(self, date_str=None):
        """Return registered employees with no attendance record on date_str."""
        date_str = date_str or datetime.now().strftime("%Y-%m-%d")
        with self.get_connection() as conn:
            rows = conn.execute(
                """
                SELECT e.*
                FROM employees e
                WHERE e.employee_id NOT IN (
                    SELECT DISTINCT employee_id FROM attendance WHERE date = ?
                )
                ORDER BY e.employee_id ASC
                """,
                (date_str,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_daily_attendance_summary(self, date_str=None, late_threshold="09:00:00"):
        """Compute daily attendance KPIs: total, present, absent, on_time, late, rate%."""
        date_str = date_str or datetime.now().strftime("%Y-%m-%d")
        employees = self.get_all_employees()
        total_employees = len(employees)

        with self.get_connection() as conn:
            rows = conn.execute(
                """
                SELECT a.employee_id, MIN(a.time) AS first_time
                FROM attendance a
                WHERE a.date = ?
                GROUP BY a.employee_id
                """,
                (date_str,),
            ).fetchall()

        present_map = {r["employee_id"]: r["first_time"] for r in rows}
        present_count = len(present_map)
        on_time_count = 0
        late_count = 0
        for first_t in present_map.values():
            if self.calculate_late_minutes(first_t, late_threshold) > 0:
                late_count += 1
            else:
                on_time_count += 1

        absent_list = [e for e in employees if e["employee_id"] not in present_map]
        absent_count = len(absent_list)
        attendance_rate = round((present_count / total_employees) * 100.0, 2) if total_employees > 0 else 0.0

        return {
            "date": date_str,
            "total_employees": total_employees,
            "present_count": present_count,
            "absent_count": absent_count,
            "on_time_count": on_time_count,
            "late_count": late_count,
            "attendance_rate": attendance_rate,
            "absent_employees": absent_list,
        }

    # -------------------------------------------------------------------------
    # PHASE 2: PENDING SNAPSHOTS & SECURITY ALERTS
    # -------------------------------------------------------------------------
    def record_pending_snapshot(self, track_id, snapshot_path, date_str=None, time_str=None):
        """Record an unverified person snapshot in the pending queue."""
        snap_str = str(snapshot_path).strip()
        if ".." in snap_str:
            raise ValueError("Unsafe snapshot path: Directory traversal not permitted.")

        now = datetime.now()
        date_str = date_str or now.strftime("%Y-%m-%d")
        time_str = time_str or now.strftime("%H:%M:%S")
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO pending_snapshots (track_id, snapshot_path, status, date, time)
                VALUES (?, ?, 'PENDING', ?, ?)
                """,
                (int(track_id), snap_str, date_str, time_str),
            )
            return cursor.lastrowid

    def get_pending_snapshots(self, status="PENDING"):
        """Retrieve pending snapshots filtered by status (or ALL)."""
        with self.get_connection() as conn:
            if status and str(status).upper() != "ALL":
                rows = conn.execute(
                    "SELECT * FROM pending_snapshots WHERE status = ? ORDER BY id DESC",
                    (str(status).upper(),),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM pending_snapshots ORDER BY id DESC").fetchall()
            return [dict(r) for r in rows]

    def resolve_pending_snapshot(self, snapshot_id, new_status="REVIEWED"):
        """Update status of a pending snapshot record."""
        with self.get_connection() as conn:
            conn.execute(
                "UPDATE pending_snapshots SET status = ? WHERE id = ?",
                (str(new_status).upper(), int(snapshot_id)),
            )

    def record_security_alert(
        self,
        alert_type,
        severity,
        message,
        track_id=None,
        details="",
        snapshot_path=None,
        date_str=None,
        time_str=None,
    ):
        """Record a security alert or capacity/unknown-visitor incident."""
        snap_str = str(snapshot_path).strip() if snapshot_path else None
        if snap_str and ".." in snap_str:
            raise ValueError("Unsafe snapshot path in alert.")

        now = datetime.now()
        date_str = date_str or now.strftime("%Y-%m-%d")
        time_str = time_str or now.strftime("%H:%M:%S")

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO security_alerts (
                    alert_type, severity, message, track_id, details,
                    snapshot_path, status, date, time
                ) VALUES (?, ?, ?, ?, ?, ?, 'ACTIVE', ?, ?)
                """,
                (
                    str(alert_type).upper(),
                    str(severity).upper(),
                    str(message).strip()[:200],
                    int(track_id) if track_id is not None else None,
                    str(details or "").strip()[:500],
                    snap_str,
                    date_str,
                    time_str,
                ),
            )
            return cursor.lastrowid

    def get_security_alerts(self, status=None, alert_type=None, date_str=None, limit=200):
        """Retrieve security alerts with optional status/type/date filters."""
        query = "SELECT * FROM security_alerts WHERE 1=1"
        params = []
        if status and str(status).upper() != "ALL":
            query += " AND status = ?"
            params.append(str(status).upper())
        if alert_type and str(alert_type).upper() != "ALL":
            query += " AND alert_type = ?"
            params.append(str(alert_type).upper())
        if date_str and str(date_str).upper() != "ALL":
            query += " AND date = ?"
            params.append(date_str)
        query += " ORDER BY id DESC LIMIT ?"
        params.append(int(limit))

        with self.get_connection() as conn:
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]

    def acknowledge_security_alert(self, alert_id, acknowledged_by="Security Admin", new_status="ACKNOWLEDGED"):
        """Acknowledge or update the status of a security alert."""
        ack_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.get_connection() as conn:
            cursor = conn.execute(
                """
                UPDATE security_alerts
                SET status = ?, acknowledged_by = ?, acknowledged_at = ?
                WHERE id = ?
                """,
                (str(new_status).upper(), str(acknowledged_by).strip(), ack_time, int(alert_id)),
            )
            return cursor.rowcount > 0

    def dismiss_security_alert(self, alert_id, acknowledged_by="Security Admin", new_status="DISMISSED"):
        """Dismiss a security alert."""
        return self.acknowledge_security_alert(alert_id, acknowledged_by=acknowledged_by, new_status=new_status)

    # -------------------------------------------------------------------------
    # PHASE 2: MANAGEMENT KPI & RECOGNITION EVENT REPORTING
    # -------------------------------------------------------------------------
    def get_recognition_events(self, date_str=None, person_type=None, search_query=None, limit=300):
        """Retrieve recognition and occupancy events joined with employee metadata."""
        sql = """
        SELECT o.*,
               COALESCE(e.department, '') AS department,
               COALESCE(e.position, '') AS position
        FROM occupancy_events o
        LEFT JOIN employees e ON o.person_id = e.employee_id
        WHERE 1=1
        """
        params = []
        if date_str and str(date_str).upper() != "ALL":
            sql += " AND o.date = ?"
            params.append(date_str)
        if person_type and str(person_type).upper() != "ALL":
            sql += " AND o.person_type = ?"
            params.append(str(person_type).upper())
        sql += " ORDER BY o.id DESC LIMIT ?"
        params.append(int(limit))

        with self.get_connection() as conn:
            rows = [dict(r) for r in conn.execute(sql, params).fetchall()]

        q = (search_query or "").strip().lower()
        if not q:
            return rows

        return [
            r for r in rows
            if q in " ".join([
                str(r.get("track_id", "")),
                str(r.get("person_id", "")),
                str(r.get("person_name", "")),
                str(r.get("department", "")),
                str(r.get("event_type", "")),
            ]).lower()
        ]

    def get_management_kpis(self, date_str=None, late_threshold="09:00:00"):
        """Aggregate executive management KPIs and department attendance breakdown."""
        date_str = date_str or datetime.now().strftime("%Y-%m-%d")
        att_summary = self.get_daily_attendance_summary(date_str=date_str, late_threshold=late_threshold)
        occ_summary = self.get_daily_summary(date_str=date_str)

        employees = self.get_all_employees()
        with self.get_connection() as conn:
            att_rows = conn.execute(
                """
                SELECT employee_id, MIN(time) AS first_time
                FROM attendance
                WHERE date = ?
                GROUP BY employee_id
                """,
                (date_str,),
            ).fetchall()
            active_alerts = conn.execute(
                "SELECT COUNT(*) FROM security_alerts WHERE status = 'ACTIVE'"
            ).fetchone()[0]
            pending_snaps = conn.execute(
                "SELECT COUNT(*) FROM pending_snapshots WHERE status = 'PENDING'"
            ).fetchone()[0]

        present_map = {r["employee_id"]: r["first_time"] for r in att_rows}
        dept_stats = {}
        for emp in employees:
            dept = (emp.get("department") or "Unassigned").strip() or "Unassigned"
            if dept not in dept_stats:
                dept_stats[dept] = {"total": 0, "present": 0, "absent": 0, "late": 0, "on_time": 0, "attendance_rate": 0.0}
            dept_stats[dept]["total"] += 1
            eid = emp["employee_id"]
            if eid in present_map:
                dept_stats[dept]["present"] += 1
                if self.calculate_late_minutes(present_map[eid], late_threshold) > 0:
                    dept_stats[dept]["late"] += 1
                else:
                    dept_stats[dept]["on_time"] += 1
            else:
                dept_stats[dept]["absent"] += 1

        for dept, st in dept_stats.items():
            st["attendance_rate"] = round((st["present"] / st["total"]) * 100.0, 2) if st["total"] > 0 else 0.0

        return {
            "date": date_str,
            "total_employees": att_summary["total_employees"],
            "present_today": att_summary["present_count"],
            "absent_today": att_summary["absent_count"],
            "on_time_today": att_summary["on_time_count"],
            "late_today": att_summary["late_count"],
            "attendance_rate": att_summary["attendance_rate"],
            "current_occupancy": occ_summary.get("current_occupancy", 0),
            "known_inside": occ_summary.get("known_inside", 0),
            "unknown_inside": occ_summary.get("unknown_inside", 0),
            "total_entries": occ_summary.get("total_entries", 0),
            "total_exits": occ_summary.get("total_exits", 0),
            "peak_occupancy": occ_summary.get("peak_occupancy", 0),
            "active_alerts": active_alerts,
            "pending_snapshots": pending_snaps,
            "department_stats": dept_stats,
        }

    # -------------------------------------------------------------------------
    # PRODUCTION HARDENING: AUDIT LOGGING & SYSTEM TABLE METRICS
    # -------------------------------------------------------------------------
    def record_audit_log(
        self,
        username,
        action,
        role="Unknown",
        target="",
        details="",
        ip_address="",
        status="SUCCESS",
        date_str=None,
        time_str=None,
    ):
        """Persist an immutable audit log entry for a user or system action."""
        now = datetime.now()
        date_str = date_str or now.strftime("%Y-%m-%d")
        time_str = time_str or now.strftime("%H:%M:%S")
        with self.get_connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO audit_logs (
                    username, role, action, target, details, ip_address, status, date, time
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(username or "anonymous").strip()[:100],
                    str(role or "Unknown").strip()[:50],
                    str(action or "").strip().upper()[:80],
                    str(target or "").strip()[:150],
                    str(details or "").strip()[:500],
                    str(ip_address or "").strip()[:64],
                    str(status or "SUCCESS").strip().upper()[:30],
                    date_str,
                    time_str,
                ),
            )
            return cursor.lastrowid

    def get_audit_logs(self, action=None, username=None, date_str=None, limit=300):
        """Retrieve recent audit log records with optional filtering."""
        query = "SELECT * FROM audit_logs WHERE 1=1"
        params = []
        if action and str(action).upper() != "ALL":
            query += " AND action = ?"
            params.append(str(action).upper())
        if username:
            query += " AND LOWER(username) LIKE ?"
            params.append(f"%{str(username).strip().lower()}%")
        if date_str and str(date_str).upper() != "ALL":
            query += " AND date = ?"
            params.append(date_str)
        query += " ORDER BY id DESC LIMIT ?"
        params.append(int(limit))
        with self.get_connection() as conn:
            return [dict(r) for r in conn.execute(query, params).fetchall()]

    def get_system_table_counts(self):
        """Return row counts across core operational tables for system health monitoring."""
        table_names = [
            "employees",
            "attendance",
            "occupancy_events",
            "security_alerts",
            "pending_snapshots",
            "audit_logs",
        ]
        counts = {}
        with self.get_connection() as conn:
            for tbl in table_names:
                try:
                    counts[tbl] = conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
                except Exception:
                    counts[tbl] = 0
            try:
                counts["app_users"] = conn.execute("SELECT COUNT(*) FROM app_users").fetchone()[0]
            except Exception:
                counts["app_users"] = 0
        return counts

# Singleton global instance
db = DatabaseManager()

if __name__ == "__main__":
    print(f"Database initialized at: {db.db_path}")
    summary = db.get_daily_summary()
    print("Today's Occupancy Summary:", summary)
