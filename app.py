"""
AI Human Recognition System - Hardened Production Flask Application
===================================================================
Production web console integrating:
- Initial administrator provisioning (/setup) with zero hardcoded credentials
- Forced password change on first login (/change-password) & strong password policy
- Role-Based Access Control (Administrator, Security Officer, Viewer)
- Comprehensive audit logging (audit_logs table) for all user actions
- Face enrollment biometric quality checks (blur, lighting, single-face validation)
- Passive anti-spoofing detection & SPOOF_ATTEMPT security alerting
- Automated SQLite BackupScheduler & System Health / Recovery dashboard
"""

import csv
from datetime import datetime, timedelta
from functools import wraps
import io
import logging
from logging.handlers import RotatingFileHandler
import os
import re
import secrets
import shutil
import socket
import sys
import tempfile
import threading
import time
from urllib.parse import urlparse

import cv2
import numpy as np
import psutil
from flask import (
    Flask,
    Response,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    send_from_directory,
    session,
    url_for,
)
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

# ---------------------------------------------------------------------------
# Project Paths & Isolated Runtime Environment (before ML/YOLO imports)
# ---------------------------------------------------------------------------
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

CONFIG_DIR = os.path.join(PROJECT_ROOT, "config")
TEMP_DIR = os.path.join(CONFIG_DIR, "temp")
INDUCTOR_DIR = os.path.join(CONFIG_DIR, "torchinductor")
for _d in (TEMP_DIR, INDUCTOR_DIR):
    try:
        os.makedirs(_d, exist_ok=True)
    except OSError:
        pass

os.environ.setdefault("TORCHINDUCTOR_CACHE_DIR", INDUCTOR_DIR)
os.environ.setdefault("YOLO_CONFIG_DIR", CONFIG_DIR)
try:
    _probe = os.path.join(TEMP_DIR, ".write_probe")
    with open(_probe, "w", encoding="utf-8") as _pf:
        _pf.write("ok")
    os.remove(_probe)
    os.environ.setdefault("TEMP", TEMP_DIR)
    os.environ.setdefault("TMP", TEMP_DIR)
    tempfile.tempdir = os.environ["TEMP"]
except OSError:
    pass

from database.backup_manager import BackupManager, BackupScheduler
from database.db_manager import (
    DatabaseManager,
    DuplicatePersonError,
    get_face_database_dir,
    get_face_trainer_path,
    get_label_map_path,
    load_settings,
)
from models.recognition.face_quality import evaluate_face_image_quality
from models.recognition.train_model import train_face_model

# ---------------------------------------------------------------------------
# Configuration, Roles & Flask Initialization
# ---------------------------------------------------------------------------
SETTINGS = load_settings()
LATE_THRESHOLD = SETTINGS.get("attendance", {}).get("late_threshold", "09:00:00")
CAPACITY_LIMIT = int(SETTINGS.get("security", {}).get("capacity_limit", 50))
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

ROLE_ADMIN = "Administrator"
ROLE_SECURITY = "Security Officer"
ROLE_VIEWER = "Viewer"
VALID_ROLES = (ROLE_ADMIN, ROLE_SECURITY, ROLE_VIEWER)


def _load_or_create_secret_key():
    """Return secret key from env or persist a generated key inside config/."""
    env_key = os.environ.get("FLASK_SECRET_KEY")
    if env_key:
        return env_key
    key_file = os.path.join(CONFIG_DIR, ".flask_secret")
    if os.path.exists(key_file):
        try:
            with open(key_file, "r", encoding="utf-8") as f:
                existing = f.read().strip()
                if existing:
                    return existing
        except OSError:
            pass
    generated = secrets.token_hex(32)
    try:
        with open(key_file, "w", encoding="utf-8") as f:
            f.write(generated)
    except OSError:
        pass
    return generated


app = Flask(__name__, template_folder="templates", static_folder="static")
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
app.secret_key = _load_or_create_secret_key()
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=7)
app.config["MAX_CONTENT_LENGTH"] = 32 * 1024 * 1024
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
FORCE_HTTPS = os.environ.get("FORCE_HTTPS", "0").lower() in ("1", "true", "yes")
CLOUD_DASHBOARD_ONLY = os.environ.get("CLOUD_DASHBOARD_ONLY", "0").lower() in ("1", "true", "yes")
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("SESSION_COOKIE_SECURE", "1" if FORCE_HTTPS else "0").lower() in ("1", "true", "yes")

# Structured Cloud & File Logging
_log_level = getattr(logging, os.environ.get("LOG_LEVEL", SETTINGS.get("system", {}).get("log_level", "INFO")).upper(), logging.INFO)
_log_fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
_stream_handler = logging.StreamHandler(sys.stdout)
_stream_handler.setFormatter(_log_fmt)
app.logger.setLevel(_log_level)
if not app.logger.handlers:
    app.logger.addHandler(_stream_handler)
try:
    _log_dir = os.path.join(PROJECT_ROOT, "logs")
    os.makedirs(_log_dir, exist_ok=True)
    _file_handler = RotatingFileHandler(os.path.join(_log_dir, "app.log"), maxBytes=5 * 1024 * 1024, backupCount=5)
    _file_handler.setFormatter(_log_fmt)
    app.logger.addHandler(_file_handler)
except OSError:
    pass

db = DatabaseManager()
backup_manager = BackupManager(
    db_path=None if db.is_postgres else db.db_path,
    database_url=db.database_url if db.is_postgres else None,
    retention_days=SETTINGS.get("backup", {}).get("retention_days", 30),
    max_backups=SETTINGS.get("backup", {}).get("max_backups", 50),
)
backup_scheduler = BackupScheduler(
    backup_manager=backup_manager,
    interval_hours=SETTINGS.get("backup", {}).get("interval_hours", 24),
    check_interval_sec=int(os.environ.get("BACKUP_CHECK_INTERVAL_SEC", "300")),
)
if SETTINGS.get("backup", {}).get("auto_backup_enabled", True):
    try:
        backup_scheduler.start()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# User Provisioning, Password Policy & RBAC Helpers
# ---------------------------------------------------------------------------
def init_auth_users():
    """Initialize app_users schema and optional env-bootstrapped admin (no default passwords)."""
    with db.get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS app_users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT DEFAULT 'Viewer',
                must_change_password INTEGER DEFAULT 0,
                last_login TEXT,
                password_updated_at TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

    cols = db.get_table_columns("app_users")
    with db.get_connection() as conn:
        for col_name, ddl in (
            ("must_change_password", "ALTER TABLE app_users ADD COLUMN must_change_password INTEGER DEFAULT 0"),
            ("last_login", "ALTER TABLE app_users ADD COLUMN last_login TEXT"),
            ("password_updated_at", "ALTER TABLE app_users ADD COLUMN password_updated_at TEXT"),
        ):
            if col_name not in cols:
                conn.execute(ddl)

        count = conn.execute("SELECT COUNT(*) FROM app_users").fetchone()[0]
        if count == 0:
            env_user = os.environ.get("BOOTSTRAP_ADMIN_USERNAME", "").strip()
            env_pass = os.environ.get("BOOTSTRAP_ADMIN_PASSWORD", "")
            if env_user and env_pass:
                force_change = 0 if os.environ.get("BOOTSTRAP_FORCE_CHANGE", "1") == "0" else 1
                conn.execute(
                    """
                    INSERT INTO app_users (username, password_hash, role, must_change_password)
                    VALUES (?, ?, ?, ?)
                    """,
                    (env_user, generate_password_hash(env_pass), ROLE_ADMIN, force_change),
                )


init_auth_users()


def _has_any_users():
    with db.get_connection() as conn:
        return conn.execute("SELECT COUNT(*) FROM app_users").fetchone()[0] > 0


def _validate_password_strength(password):
    """Enforce production password complexity rules."""
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not re.search(r"[A-Z]", password):
        return False, "Password must include at least one uppercase letter."
    if not re.search(r"[a-z]", password):
        return False, "Password must include at least one lowercase letter."
    if not re.search(r"\d", password):
        return False, "Password must include at least one digit."
    return True, "OK"


def _audit(action, target="", details="", status="SUCCESS", username=None, role=None):
    """Record user or security action in the SQLite audit_logs table."""
    try:
        actor = username or session.get("username", "anonymous")
        actor_role = role or session.get("role", "Unauthenticated")
        ip_addr = request.headers.get("X-Forwarded-For", request.remote_addr or "")
        db.record_audit_log(
            username=actor,
            role=actor_role,
            action=action,
            target=target,
            details=details,
            ip_address=ip_addr,
            status=status,
        )
    except Exception:
        pass


def login_required(view_func):
    """Protect authenticated routes and redirect unauthenticated requests to login/setup."""

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            if not _has_any_users():
                return redirect(url_for("setup"))
            flash("Please sign in to access the console.", "warning")
            return redirect(url_for("login", next=request.path))
        return view_func(*args, **kwargs)

    return wrapped


def role_required(*allowed_roles):
    """Enforce role-based access control and audit denied attempts."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            role = session.get("role")
            if role not in allowed_roles:
                _audit(
                    "ACCESS_DENIED",
                    target=request.path,
                    details=f"Role '{role}' attempted action requiring {allowed_roles}",
                    status="DENIED",
                )
                if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                    return jsonify({"ok": False, "error": "Insufficient role permissions."}), 403
                return (
                    render_template(
                        "403.html",
                        required_roles=", ".join(allowed_roles),
                        current_role=role or "None",
                    ),
                    403,
                )
            return view_func(*args, **kwargs)

        return wrapped

    return decorator


_CLIENTS_LOCK = threading.Lock()
_ACTIVE_CLIENTS = {}


def _classify_device(user_agent):
    ua = (user_agent or "").lower()
    if "ipad" in ua or "tablet" in ua or ("android" in ua and "mobile" not in ua):
        return "Tablet"
    if "android" in ua or "iphone" in ua or "mobile" in ua:
        return "Phone"
    if "windows" in ua or "macintosh" in ua or "x11" in ua:
        return "PC"
    return "Client"


def _record_connected_client():
    if request.endpoint in ("static", "favicon"):
        return
    ip = (request.headers.get("X-Forwarded-For") or request.remote_addr or "127.0.0.1").split(",")[0].strip()
    dev_type = _classify_device(request.headers.get("User-Agent", ""))
    now = time.time()
    with _CLIENTS_LOCK:
        _ACTIVE_CLIENTS[(ip, dev_type)] = now


def _get_connected_clients(window_sec=300):
    now = time.time()
    cutoff = now - window_sec
    devices = []
    with _CLIENTS_LOCK:
        stale = [k for k, ts in _ACTIVE_CLIENTS.items() if ts < cutoff]
        for k in stale:
            del _ACTIVE_CLIENTS[k]
        for (ip, dev_type), ts in sorted(_ACTIVE_CLIENTS.items(), key=lambda x: x[1], reverse=True):
            devices.append(
                {
                    "ip": ip,
                    "device_type": dev_type,
                    "last_seen_sec": max(0, int(now - ts)),
                }
            )
    return {"count": len(devices), "devices": devices}


def _get_network_status():
    bind_host = os.environ.get("FLASK_HOST", "0.0.0.0")
    port = int(os.environ.get("FLASK_PORT", "5000"))
    interfaces = []
    stats_map = psutil.net_if_stats()
    for iface, addrs in psutil.net_if_addrs().items():
        st = stats_map.get(iface)
        if not st or not st.isup:
            continue
        for addr in addrs:
            if addr.family == socket.AF_INET:
                ip = addr.address
                if ip == "127.0.0.1" or ip.startswith("169.254."):
                    continue
                interfaces.append(
                    {
                        "name": iface,
                        "ip": ip,
                        "url": f"http://{ip}:{port}",
                    }
                )

    wifi_first = [i for i in interfaces if "wi-fi" in i["name"].lower() or "wlan" in i["name"].lower()]
    primary = wifi_first[0] if wifi_first else (interfaces[0] if interfaces else None)
    clients = _get_connected_clients()
    return {
        "online": True,
        "bind_host": bind_host,
        "port": port,
        "lan_enabled": bind_host in ("0.0.0.0", "::"),
        "local_url": f"http://127.0.0.1:{port}",
        "lan_ip": primary["ip"] if primary else None,
        "lan_url": primary["url"] if primary else None,
        "interfaces": interfaces,
        "connected_devices": clients["count"],
        "device_list": clients["devices"],
    }


@app.before_request
def enforce_first_login_password_change():
    """Enforce HTTPS behind proxy when enabled, track clients, and force first-login password rotation."""
    if FORCE_HTTPS and request.endpoint != "health":
        host_only = (request.host or "").split(":")[0].lower()
        if request.scheme == "http" and host_only not in ("127.0.0.1", "localhost"):
            return redirect(request.url.replace("http://", "https://", 1), code=301)

    _record_connected_client()
    if "user_id" in session and session.get("must_change_password"):
        allowed = {"change_password", "logout", "static", "health", "favicon"}
        if request.endpoint not in allowed:
            return redirect(url_for("change_password"))
    return None


def _is_safe_redirect(target):
    """Validate that a post-login redirect target is a relative local path."""
    if not target:
        return False
    parsed = urlparse(target)
    return not parsed.scheme and not parsed.netloc and target.startswith("/")


# ---------------------------------------------------------------------------
# Live Camera & AI Tracker Stream Manager
# ---------------------------------------------------------------------------
class SimulatedCamera:
    """Fallback simulated camera feed when physical webcam hardware is unavailable."""

    def __init__(self, width=1040, height=560):
        self.width = int(width)
        self.height = int(height)
        self.is_open = True
        self.person_y = -40
        self.dir_y = 3
        self.pw, self.ph = 180, 280
        self.sprite = np.full((self.ph, self.pw, 3), 35, dtype=np.uint8)
        fh_face = int(self.ph * 0.45)

        face_dir = get_face_database_dir()
        face_img = None
        if os.path.isdir(face_dir):
            for emp_folder in sorted(os.listdir(face_dir)):
                emp_path = os.path.join(face_dir, emp_folder)
                if not os.path.isdir(emp_path):
                    continue
                for fname in sorted(os.listdir(emp_path)):
                    if os.path.splitext(fname)[1].lower() in ALLOWED_IMAGE_EXTENSIONS:
                        face_img = cv2.imread(os.path.join(emp_path, fname))
                        if face_img is not None:
                            break
                if face_img is not None:
                    break

        if face_img is not None:
            self.sprite[0:fh_face, 0:self.pw] = cv2.resize(face_img, (self.pw, fh_face))
        else:
            cv2.circle(self.sprite, (self.pw // 2, fh_face // 2), 35, (190, 210, 230), -1)
        cv2.rectangle(self.sprite, (15, fh_face), (self.pw - 15, self.ph - 50), (160, 110, 50), -1)

    def isOpened(self):
        return self.is_open

    def read(self):
        if not self.is_open:
            return False, None
        frame = np.full((self.height, self.width, 3), 28, dtype=np.uint8)
        self.person_y += self.dir_y
        if self.person_y > 180:
            self.dir_y = -3
        elif self.person_y < -40:
            self.dir_y = 3

        px = self.width // 2 - self.pw // 2
        py = int(self.person_y)
        y1, y2 = max(0, py), min(self.height, py + self.ph)
        x1, x2 = max(0, px), min(self.width, px + self.pw)
        if y2 > y1 and x2 > x1:
            sy1 = max(0, -py)
            frame[y1:y2, x1:x2] = self.sprite[sy1 : sy1 + (y2 - y1), 0 : (x2 - x1)]

        cv2.putText(
            frame,
            f"CAM-SIMULATED [FAILOVER] {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            (28, 36),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (16, 185, 129),
            2,
        )
        return True, frame

    def release(self):
        self.is_open = False


class VideoStreamManager:
    """Thread-safe camera capture and OccupancyTracker frame pipeline for /video_feed."""

    def __init__(self):
        cam_cfg = SETTINGS.get("camera", {})
        env_cam = os.environ.get("CAMERA_SOURCE", "").strip()
        self.custom_source = env_cam if env_cam and not env_cam.lstrip("-").isdigit() else None
        self.primary_index = int(env_cam) if env_cam.lstrip("-").isdigit() else int(cam_cfg.get("primary_index", 0))
        self.fallback_index = int(cam_cfg.get("fallback_index", 1))
        self.width = int(cam_cfg.get("frame_width", 1040))
        self.height = int(cam_cfg.get("frame_height", 560))
        self.enable_sim_fallback = bool(cam_cfg.get("enable_simulated_fallback", True))

        self._lock = threading.Lock()
        self._cap = None
        self._active_index = self.primary_index
        self._using_simulated = False
        self._offline_alert_logged = False
        self._tracker = None
        self._tracker_attempted = False

    def _get_tracker(self):
        if CLOUD_DASHBOARD_ONLY:
            return None
        if self._tracker is None and not self._tracker_attempted:
            self._tracker_attempted = True
            try:
                from occupancy_tracker import OccupancyTracker

                self._tracker = OccupancyTracker(
                    db_path=db.db_path,
                    capacity_limit=CAPACITY_LIMIT,
                )
            except Exception:
                self._tracker = None
        return self._tracker

    def reload_face_model(self):
        with self._lock:
            if self._tracker is not None and hasattr(self._tracker, "_init_face_recognizer"):
                try:
                    self._tracker._init_face_recognizer()
                except Exception:
                    pass

    def _open_capture(self, requested_index=None):
        target = self.primary_index if requested_index is None else int(requested_index)
        candidates = [self.custom_source] if self.custom_source and requested_index is None else []
        candidates.append(target)
        if self.fallback_index not in candidates:
            candidates.append(self.fallback_index)

        if self._cap is not None:
            try:
                self._cap.release()
            except Exception:
                pass
            self._cap = None

        for idx in candidates:
            if isinstance(idx, int) and os.name == "nt":
                cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)
            else:
                cap = cv2.VideoCapture(idx)
            if cap is not None and cap.isOpened():
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
                self._cap = cap
                self._active_index = idx
                self._using_simulated = False
                self._offline_alert_logged = False
                return
            if cap is not None:
                cap.release()

        if self.enable_sim_fallback:
            self._cap = SimulatedCamera(width=self.width, height=self.height)
            self._active_index = target
            self._using_simulated = True
            if not self._offline_alert_logged:
                self._offline_alert_logged = True
                try:
                    db.record_security_alert(
                        alert_type="CAMERA_OFFLINE",
                        severity="HIGH",
                        message=f"Hardware camera #{target} offline — switched to simulated failover stream",
                        details=f"Attempted camera indices: {candidates}",
                    )
                except Exception:
                    pass

    def get_camera_list(self):
        cam_online = (not CLOUD_DASHBOARD_ONLY) and (not self._using_simulated or self.enable_sim_fallback)
        return [
            {
                "index": self.primary_index,
                "name": f"Cam #{self.primary_index} - Main Entrance" + (" (Edge Sync)" if CLOUD_DASHBOARD_ONLY else ""),
                "online": cam_online,
            },
            {
                "index": self.fallback_index,
                "name": f"Cam #{self.fallback_index} - Fallback Gate" + (" (Edge Sync)" if CLOUD_DASHBOARD_ONLY else ""),
                "online": cam_online,
            },
        ]

    def is_camera_online(self):
        if CLOUD_DASHBOARD_ONLY:
            return False
        return self._cap is not None or self.enable_sim_fallback

    def get_latest_detection(self):
        tracker = self._tracker
        if tracker is not None and hasattr(tracker, "get_latest_recognized_employee"):
            try:
                return tracker.get_latest_recognized_employee()
            except Exception:
                return None
        return None

    @staticmethod
    def _render_cloud_standby_frame():
        frame = np.full((360, 640, 3), 24, dtype=np.uint8)
        cv2.rectangle(frame, (18, 18), (622, 342), (59, 130, 246), 2)
        cv2.putText(frame, "VISIONGUARD AI - CLOUD DASHBOARD MODE", (42, 78), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (255, 255, 255), 2)
        cv2.putText(frame, "YOLOv8 + Camera Inference: Local Edge Host", (42, 138), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (16, 185, 129), 2)
        cv2.putText(frame, "Cloud Server: Flask + Waitress + PostgreSQL", (42, 182), cv2.FONT_HERSHEY_SIMPLEX, 0.56, (148, 163, 184), 1)
        cv2.putText(frame, f"UTC/Local Sync Ready | {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", (42, 245), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (96, 165, 250), 1)
        cv2.putText(frame, "Run edge_sync.py or main.py locally to stream events", (42, 295), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (203, 213, 225), 1)
        return frame

    def generate_mjpeg(self, camera_index=None):
        if CLOUD_DASHBOARD_ONLY:
            while True:
                frame = self._render_cloud_standby_frame()
                encoded_ok, buffer = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 75])
                if encoded_ok:
                    yield (
                        b"--frame\r\n"
                        b"Content-Type: image/jpeg\r\n\r\n" + buffer.tobytes() + b"\r\n"
                    )
                time.sleep(1.0)

        with self._lock:
            if self._cap is None or (camera_index is not None and int(camera_index) != self._active_index):
                self._open_capture(requested_index=camera_index)

        while True:
            with self._lock:
                if self._cap is None or not self._cap.isOpened():
                    self._open_capture(requested_index=camera_index)
                ok, frame = self._cap.read() if self._cap is not None else (False, None)

            if not ok or frame is None:
                time.sleep(0.1)
                continue

            if frame.shape[1] != self.width or frame.shape[0] != self.height:
                frame = cv2.resize(frame, (self.width, self.height))

            tracker = self._get_tracker()
            if tracker is not None:
                try:
                    frame, _ = tracker.process_frame(frame)
                except Exception:
                    pass

            encoded_ok, buffer = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
            if not encoded_ok:
                continue

            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n" + buffer.tobytes() + b"\r\n"
            )
            time.sleep(0.04)


stream_manager = VideoStreamManager()


# ---------------------------------------------------------------------------
# Shared Helpers (Face Enrollment Quality, Retraining, Snapshots, Metrics)
# ---------------------------------------------------------------------------
def _list_employee_face_files(employee_id):
    folder = os.path.join(get_face_database_dir(), str(employee_id))
    if not os.path.isdir(folder):
        return []
    return [
        f
        for f in sorted(os.listdir(folder))
        if os.path.splitext(f)[1].lower() in ALLOWED_IMAGE_EXTENSIONS
    ]


def _save_uploaded_faces(employee_id, file_storages, enforce_quality=True):
    """
    Validate biometric quality and save uploaded face images to face_database/<employee_id>.
    Returns (saved_count, rejected_reasons: list[str]).
    """
    folder = os.path.join(get_face_database_dir(), str(employee_id))
    os.makedirs(folder, exist_ok=True)
    saved_count = 0
    rejected = []
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")

    for idx, storage in enumerate(file_storages or [], start=1):
        if not storage or not storage.filename:
            continue
        clean_name = secure_filename(storage.filename)
        ext = os.path.splitext(clean_name)[1].lower()
        if ext not in ALLOWED_IMAGE_EXTENSIONS:
            rejected.append(f"{clean_name}: unsupported file type")
            continue

        raw_bytes = storage.read()
        if enforce_quality:
            q_ok, q_info = evaluate_face_image_quality(raw_bytes)
            if not q_ok:
                rejected.append(f"{clean_name}: {q_info.get('reason', 'Failed quality check')}")
                continue

        dest_name = f"face_{ts}_{idx:02d}{ext}"
        with open(os.path.join(folder, dest_name), "wb") as out_f:
            out_f.write(raw_bytes)
        saved_count += 1

    return saved_count, rejected


def _safe_retrain_face_model():
    """Retrain LBPH recognizer safely without crashing HTTP handlers on I/O errors."""
    try:
        ok, msg = train_face_model()
        if ok:
            stream_manager.reload_face_model()
        return ok, msg
    except Exception as exc:
        return False, str(exc)


def _build_snapshot_url(snapshot_path):
    if not snapshot_path:
        return ""
    norm = str(snapshot_path).replace("\\", "/").lstrip("/")
    if ".." in norm:
        return ""
    prefix = "reports/pending_snapshots/"
    rel = norm[len(prefix) :] if norm.startswith(prefix) else os.path.basename(norm)
    return url_for("serve_snapshot", filename=rel)


def _compute_hourly_occupancy_stats(events):
    hours = [f"{h:02d}:00" for h in range(8, 18)]
    entry_map = {h: 0 for h in hours}
    exit_map = {h: 0 for h in hours}
    occ_map = {h: 0 for h in hours}

    for ev in reversed(events or []):
        time_str = str(ev.get("time", ""))
        hour_key = f"{time_str[:2]}:00" if len(time_str) >= 2 else None
        if hour_key not in entry_map:
            continue
        if str(ev.get("event_type", "")).upper() == "ENTRY":
            entry_map[hour_key] += 1
        elif str(ev.get("event_type", "")).upper() == "EXIT":
            exit_map[hour_key] += 1
        occ_map[hour_key] = int(ev.get("current_occupancy", 0) or 0)

    last_occ = 0
    for h in hours:
        if occ_map[h] == 0 and (entry_map[h] == 0 and exit_map[h] == 0):
            occ_map[h] = last_occ
        else:
            last_occ = occ_map[h]

    return {
        "labels": hours,
        "entries": [entry_map[h] for h in hours],
        "exits": [exit_map[h] for h in hours],
        "occupancy": [occ_map[h] for h in hours],
    }


def _get_departments(employees_list):
    return sorted(
        {
            (emp.get("department") or "").strip()
            for emp in employees_list
            if (emp.get("department") or "").strip()
        }
    )


def _to_confidence_pct(raw_conf, person_type="KNOWN"):
    """Convert raw LBPH distance (lower is better, < threshold) to a 0-100% match score."""
    if str(person_type or "UNKNOWN").upper() != "KNOWN":
        return 0.0
    threshold = float(SETTINGS.get("recognition", {}).get("confidence_threshold", 150.0) or 150.0)
    val = float(raw_conf or 0.0)
    if val <= 0.0:
        return 100.0
    pct = (1.0 - (val / threshold)) * 100.0
    return round(max(0.0, min(100.0, pct)), 1)


@app.context_processor
def inject_global_template_context():
    """Populate top navbar notifications, system health, RBAC helpers, and config on every page."""
    try:
        active_alerts = db.get_security_alerts(status="ACTIVE", limit=50)
    except Exception:
        active_alerts = []

    role = session.get("role", ROLE_VIEWER)
    return {
        "active_alert_count": len(active_alerts),
        "recent_alerts": active_alerts[:5],
        "system_status": {"camera_online": stream_manager.is_camera_online()},
        "recognition_config": SETTINGS.get("recognition", {}),
        "current_year": datetime.now().year,
        "current_role": role,
        "can_manage_employees": role == ROLE_ADMIN,
        "can_manage_alerts": role in (ROLE_ADMIN, ROLE_SECURITY),
        "can_view_system_health": role in (ROLE_ADMIN, ROLE_SECURITY),
        "can_admin_system": role == ROLE_ADMIN,
    }


# ---------------------------------------------------------------------------
# Initial Setup, Forced Password Change & Authentication Routes
# ---------------------------------------------------------------------------
@app.route("/favicon.ico")
def favicon():
    """Serve an inline SVG shield icon so browsers never log 404 on /favicon.ico."""
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        '<rect width="64" height="64" rx="14" fill="#1d4ed8"/>'
        '<path d="M32 12l16 6v14c0 10.5-6.8 19.8-16 22-9.2-2.2-16-11.5-16-22V18l16-6z" '
        'fill="none" stroke="#ffffff" stroke-width="4"/></svg>'
    )
    return Response(svg, mimetype="image/svg+xml")


@app.route("/")
def index():
    if not _has_any_users():
        return redirect(url_for("setup"))
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/setup", methods=["GET", "POST"])
def setup():
    """One-time initial Administrator provisioning when no users exist in SQLite."""
    if _has_any_users():
        flash("System setup is already completed. Please sign in.", "info")
        return redirect(url_for("login"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if len(username) < 3:
            flash("Administrator username must be at least 3 characters.", "danger")
            return render_template("setup.html")

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("setup.html")

        strong_ok, msg = _validate_password_strength(password)
        if not strong_ok:
            flash(msg, "danger")
            return render_template("setup.html")

        with db.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO app_users (username, password_hash, role, must_change_password, password_updated_at)
                VALUES (?, ?, ?, 0, ?)
                """,
                (
                    username,
                    generate_password_hash(password),
                    ROLE_ADMIN,
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )

        _audit(
            "INITIAL_SETUP",
            target=username,
            details="Provisioned initial Administrator account",
            username=username,
            role=ROLE_ADMIN,
        )
        flash("Administrator account created. You may now sign in.", "success")
        return redirect(url_for("login"))

    return render_template("setup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if not _has_any_users():
        return redirect(url_for("setup"))

    if "user_id" in session:
        if session.get("must_change_password"):
            return redirect(url_for("change_password"))
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        remember_me = request.form.get("remember_me") in ("1", "true", "on", "yes")

        with db.get_connection() as conn:
            user = conn.execute(
                "SELECT * FROM app_users WHERE LOWER(username) = LOWER(?)",
                (username,),
            ).fetchone()

        if user and check_password_hash(user["password_hash"], password):
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            with db.get_connection() as conn:
                conn.execute(
                    "UPDATE app_users SET last_login = ? WHERE id = ?",
                    (now_str, user["id"]),
                )

            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]
            session["must_change_password"] = bool(user["must_change_password"])
            session.permanent = remember_me

            _audit(
                "LOGIN_SUCCESS",
                target=user["username"],
                details=f"Role={user['role']}, remember_me={remember_me}",
                username=user["username"],
                role=user["role"],
            )

            if session["must_change_password"]:
                flash("Password update required before accessing the console.", "warning")
                return redirect(url_for("change_password"))

            next_url = request.args.get("next") or request.form.get("next")
            if _is_safe_redirect(next_url):
                return redirect(next_url)
            return redirect(url_for("dashboard"))

        _audit(
            "LOGIN_FAILED",
            target=username or "unknown",
            details="Invalid credentials submitted",
            status="FAILED",
            username=username or "anonymous",
            role="Unauthenticated",
        )
        flash("Invalid username or password.", "danger")

    return render_template("login.html")


@app.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():
    """Enforce first-login or voluntary password updates with complexity validation."""
    if request.method == "POST":
        current_pw = request.form.get("current_password", "")
        new_pw = request.form.get("new_password", "")
        confirm_pw = request.form.get("confirm_password", "")

        with db.get_connection() as conn:
            user = conn.execute(
                "SELECT * FROM app_users WHERE id = ?",
                (session["user_id"],),
            ).fetchone()

        if not user or not check_password_hash(user["password_hash"], current_pw):
            _audit("PASSWORD_CHANGE_FAILED", target=session.get("username", ""), status="FAILED")
            flash("Current password is incorrect.", "danger")
            return render_template("change_password.html", forced=bool(session.get("must_change_password")))

        if new_pw != confirm_pw:
            flash("New password and confirmation do not match.", "danger")
            return render_template("change_password.html", forced=bool(session.get("must_change_password")))

        if current_pw == new_pw:
            flash("New password must be different from your current password.", "danger")
            return render_template("change_password.html", forced=bool(session.get("must_change_password")))

        strong_ok, msg = _validate_password_strength(new_pw)
        if not strong_ok:
            flash(msg, "danger")
            return render_template("change_password.html", forced=bool(session.get("must_change_password")))

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with db.get_connection() as conn:
            conn.execute(
                """
                UPDATE app_users
                SET password_hash = ?, must_change_password = 0, password_updated_at = ?
                WHERE id = ?
                """,
                (generate_password_hash(new_pw), now_str, user["id"]),
            )

        session["must_change_password"] = False
        _audit("PASSWORD_CHANGED", target=user["username"], details="Password updated successfully")
        flash("Your password has been updated.", "success")
        return redirect(url_for("dashboard"))

    return render_template("change_password.html", forced=bool(session.get("must_change_password")))


@app.route("/logout")
def logout():
    if "username" in session:
        _audit("LOGOUT", target=session.get("username", ""))
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# Dashboard Route
# ---------------------------------------------------------------------------
@app.route("/dashboard")
@login_required
def dashboard():
    today = datetime.now().strftime("%Y-%m-%d")
    kpis = db.get_management_kpis(date_str=today, late_threshold=LATE_THRESHOLD)
    cameras = stream_manager.get_camera_list()
    kpis["active_cameras"] = sum(1 for c in cameras if c["online"])
    kpis["total_cameras"] = len(cameras)
    kpis["unknown_faces"] = kpis.get("unknown_inside", 0)

    recent_attendance = db.get_attendance_records(
        date_str=today,
        late_threshold=LATE_THRESHOLD,
    )[:10]

    return render_template(
        "dashboard.html",
        kpis=kpis,
        recent_attendance=recent_attendance,
        cameras=cameras,
        camera_stream_url=url_for("video_feed"),
        network_status=_get_network_status(),
    )


@app.route("/api/network-status")
@login_required
def api_network_status():
    """Return live LAN URLs, bind status, and active connected device count."""
    return jsonify(_get_network_status())


# ---------------------------------------------------------------------------
# Employee Management & Face Enrollment Routes
# ---------------------------------------------------------------------------
@app.route("/employees")
@login_required
def employees():
    search_query = request.args.get("search", "").strip()
    raw_employees = db.get_all_employees()
    enriched = []
    for emp in raw_employees:
        face_files = _list_employee_face_files(emp["employee_id"])
        item = dict(emp)
        item["face_count"] = len(face_files)
        item["photo_url"] = (
            url_for("employee_face_photo", employee_id=emp["employee_id"])
            if face_files
            else None
        )
        enriched.append(item)

    return render_template(
        "employees.html",
        employees=enriched,
        departments=_get_departments(enriched),
        next_employee_id=db.generate_next_employee_id(),
        search_query=search_query,
    )


@app.route("/employees/add", methods=["POST"])
@login_required
@role_required(ROLE_ADMIN)
def add_employee():
    employee_id = request.form.get("employee_id", "").strip() or None
    name = request.form.get("name", "").strip()
    department = request.form.get("department", "").strip()
    position = request.form.get("position", "").strip()
    face_files = request.files.getlist("face_images")

    try:
        created = db.register_employee(
            name=name,
            department=department,
            position=position,
            employee_id=employee_id,
        )
        saved_count, rejected = _save_uploaded_faces(created["employee_id"], face_files)
        if rejected:
            flash("Some uploaded photos failed quality checks: " + "; ".join(rejected), "warning")

        if saved_count > 0:
            ok, msg = _safe_retrain_face_model()
            if ok:
                flash(
                    f"Added {created['name']} ({created['employee_id']}) with {saved_count} quality-verified face image(s) and retrained model.",
                    "success",
                )
            else:
                flash(
                    f"Added {created['name']} ({created['employee_id']}) with {saved_count} image(s), training note: {msg}",
                    "warning",
                )
        else:
            flash(f"Employee {created['name']} ({created['employee_id']}) registered successfully.", "success")

        _audit(
            "EMPLOYEE_CREATED",
            target=created["employee_id"],
            details=f"name={created['name']}, faces_saved={saved_count}, rejected={len(rejected)}",
        )
    except DuplicatePersonError as exc:
        _audit("EMPLOYEE_CREATE_DUPLICATE", target=name, details=str(exc), status="FAILED")
        flash(str(exc), "warning")
    except ValueError as exc:
        _audit("EMPLOYEE_CREATE_ERROR", target=name, details=str(exc), status="FAILED")
        flash(str(exc), "danger")

    return redirect(url_for("employees"))


@app.route("/employees/<employee_id>/edit", methods=["POST"])
@login_required
@role_required(ROLE_ADMIN)
def edit_employee(employee_id):
    name = request.form.get("name", "").strip()
    department = request.form.get("department", "").strip()
    position = request.form.get("position", "").strip()

    try:
        updated = db.update_employee(
            employee_id=employee_id,
            name=name,
            department=department,
            position=position,
        )
        _audit(
            "EMPLOYEE_UPDATED",
            target=updated["employee_id"],
            details=f"name={updated['name']}, dept={updated['department']}",
        )
        flash(f"Updated profile for {updated['name']} ({updated['employee_id']}).", "success")
    except ValueError as exc:
        _audit("EMPLOYEE_UPDATE_ERROR", target=employee_id, details=str(exc), status="FAILED")
        flash(str(exc), "danger")

    return redirect(url_for("employees"))


@app.route("/employees/<employee_id>/delete", methods=["POST"])
@login_required
@role_required(ROLE_ADMIN)
def delete_employee(employee_id):
    clean_id = (employee_id or "").strip()
    if not clean_id:
        flash("Employee ID is required.", "danger")
        return redirect(url_for("employees"))

    with db.get_connection() as conn:
        existing = conn.execute(
            "SELECT employee_id, name FROM employees WHERE LOWER(employee_id) = LOWER(?)",
            (clean_id,),
        ).fetchone()
        if not existing:
            flash(f"Employee '{clean_id}' not found.", "warning")
            return redirect(url_for("employees"))
        canonical_id = existing["employee_id"]
        emp_name = existing["name"]
        conn.execute("DELETE FROM employees WHERE employee_id = ?", (canonical_id,))

    face_root = os.path.abspath(get_face_database_dir())
    emp_folder = os.path.abspath(os.path.join(face_root, canonical_id))
    if emp_folder.startswith(face_root + os.sep) and os.path.isdir(emp_folder):
        shutil.rmtree(emp_folder, ignore_errors=True)

    _safe_retrain_face_model()
    _audit("EMPLOYEE_DELETED", target=canonical_id, details=f"Deleted {emp_name}")
    flash(f"Deleted employee {emp_name} ({canonical_id}).", "info")
    return redirect(url_for("employees"))


@app.route("/employees/upload-faces", methods=["POST"], defaults={"employee_id": None})
@app.route("/employees/<employee_id>/upload-faces", methods=["POST"])
@login_required
@role_required(ROLE_ADMIN)
def upload_face_images(employee_id=None):
    target_id = (employee_id or request.form.get("employee_id", "")).strip()
    if not target_id or not db.employee_exists(target_id):
        flash("Please select a valid registered employee.", "danger")
        return redirect(url_for("employees"))

    face_files = request.files.getlist("face_images")
    saved_count, rejected = _save_uploaded_faces(target_id, face_files)
    if rejected:
        flash("Rejected low-quality face image(s): " + "; ".join(rejected), "warning")
    if saved_count == 0:
        _audit("FACE_UPLOAD_REJECTED", target=target_id, details="; ".join(rejected), status="FAILED")
        flash("No valid high-quality face images were accepted.", "danger")
        return redirect(url_for("employees"))

    retrain = request.form.get("retrain_model") in ("1", "true", "on", "yes")
    if retrain:
        ok, msg = _safe_retrain_face_model()
        if ok:
            flash(f"Uploaded {saved_count} quality-verified face image(s) for {target_id} and retrained recognizer.", "success")
        else:
            flash(f"Uploaded {saved_count} image(s) for {target_id}, training note: {msg}", "warning")
    else:
        flash(f"Uploaded {saved_count} quality-verified face image(s) for {target_id}.", "success")

    _audit(
        "FACE_IMAGES_UPLOADED",
        target=target_id,
        details=f"saved={saved_count}, rejected={len(rejected)}, retrain={retrain}",
    )
    return redirect(url_for("employees"))


@app.route("/employee-photo/<employee_id>")
@login_required
def employee_face_photo(employee_id):
    face_root = os.path.abspath(get_face_database_dir())
    emp_folder = os.path.abspath(os.path.join(face_root, secure_filename(employee_id)))
    if not emp_folder.startswith(face_root + os.sep) or not os.path.isdir(emp_folder):
        abort(404)
    files = _list_employee_face_files(secure_filename(employee_id))
    if not files:
        abort(404)
    return send_from_directory(emp_folder, files[0])


# ---------------------------------------------------------------------------
# Attendance & Excel Export Routes
# ---------------------------------------------------------------------------
@app.route("/attendance")
@login_required
def attendance():
    today = datetime.now().strftime("%Y-%m-%d")
    selected_date = request.args.get("date", today).strip()
    search_query = request.args.get("search", "").strip()
    selected_department = request.args.get("department", "ALL").strip() or "ALL"
    selected_status = request.args.get("status", "ALL").strip() or "ALL"

    summary_date = today if not selected_date or selected_date.upper() == "ALL" else selected_date
    attendance_summary = db.get_daily_attendance_summary(
        date_str=summary_date,
        late_threshold=LATE_THRESHOLD,
    )
    records = db.get_attendance_records(
        date_str=selected_date or "ALL",
        search_query=search_query,
        department=selected_department,
        status_filter=selected_status,
        late_threshold=LATE_THRESHOLD,
    )
    all_emps = db.get_all_employees()

    return render_template(
        "attendance.html",
        attendance_summary=attendance_summary,
        attendance_records=records,
        departments=_get_departments(all_emps),
        selected_date=selected_date,
        selected_department=selected_department,
        selected_status=selected_status,
        search_query=search_query,
        late_threshold=LATE_THRESHOLD,
    )


@app.route("/attendance/export/excel")
@login_required
def export_attendance_excel():
    today = datetime.now().strftime("%Y-%m-%d")
    selected_date = request.args.get("date", today).strip() or "ALL"
    search_query = request.args.get("search", "").strip()
    selected_department = request.args.get("department", "ALL").strip() or "ALL"
    selected_status = request.args.get("status", "ALL").strip() or "ALL"

    records = db.get_attendance_records(
        date_str=selected_date,
        search_query=search_query,
        department=selected_department,
        status_filter=selected_status,
        late_threshold=LATE_THRESHOLD,
    )

    headers = [
        "Employee ID",
        "Employee Name",
        "Department",
        "Position",
        "Date",
        "Check-In Time",
        "Late Minutes",
        "Status",
    ]
    rows_data = [
        [
            rec.get("employee_id", ""),
            rec.get("name", ""),
            rec.get("department", "") or "Unassigned",
            rec.get("position", "") or "Staff",
            rec.get("date", ""),
            rec.get("time", ""),
            int(rec.get("late_minutes", 0) or 0),
            rec.get("status", ""),
        ]
        for rec in records
    ]

    output = io.BytesIO()
    try:
        import xlsxwriter

        wb = xlsxwriter.Workbook(output, {"in_memory": True})
        ws = wb.add_worksheet("Daily Attendance")
        header_fmt = wb.add_format(
            {"bold": True, "font_color": "#FFFFFF", "bg_color": "#1E3A8A", "align": "center", "valign": "vcenter"}
        )
        for col_idx, title in enumerate(headers):
            ws.write(0, col_idx, title, header_fmt)
        for row_idx, row_vals in enumerate(rows_data, start=1):
            for col_idx, val in enumerate(row_vals):
                ws.write(row_idx, col_idx, val)
        for col_idx, title in enumerate(headers):
            max_len = max([len(str(title))] + [len(str(r[col_idx])) for r in rows_data])
            ws.set_column(col_idx, col_idx, min(max_len + 4, 36))
        wb.close()
    except ImportError:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill

        wb = Workbook()
        ws = wb.active
        ws.title = "Daily Attendance"
        ws.append(headers)
        header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
        for row_vals in rows_data:
            ws.append(row_vals)
        for col in ws.columns:
            max_len = max(len(str(c.value or "")) for c in col)
            ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 36)
        wb.save(output)

    output.seek(0)
    _audit(
        "ATTENDANCE_EXPORTED",
        target=selected_date,
        details=f"Exported {len(rows_data)} attendance record(s) to Excel",
    )

    fname_date = selected_date if selected_date.upper() != "ALL" else "all_dates"
    return send_file(
        output,
        as_attachment=True,
        download_name=f"attendance_report_{fname_date}.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


# ---------------------------------------------------------------------------
# Health Probe, Recognition, Video Feed & Occupancy Routes
# ---------------------------------------------------------------------------
@app.route("/health")
def health():
    """Deployment readiness & liveness probe endpoint."""
    try:
        emp_count = len(db.get_all_employees())
        db_ok = True
    except Exception:
        emp_count = 0
        db_ok = False
    return jsonify(
        {
            "status": "ok" if db_ok else "degraded",
            "database": db_ok,
            "db_backend": db.backend_name,
            "ai_mode": "cloud_dashboard_edge_sync" if CLOUD_DASHBOARD_ONLY else "local_yolo",
            "cloud_dashboard_only": CLOUD_DASHBOARD_ONLY,
            "employees": emp_count,
            "camera_online": stream_manager.is_camera_online(),
            "backup_scheduler": backup_scheduler.get_status().get("running", False),
            "timestamp": datetime.now().isoformat(timespec="seconds"),
        }
    ), (200 if db_ok else 503)


def _verify_edge_api_key():
    configured_key = (os.environ.get("EDGE_API_KEY") or "").strip()
    if not configured_key:
        return False, "EDGE_API_KEY is not configured on the cloud server."
    provided = (
        request.headers.get("X-Edge-Api-Key")
        or request.headers.get("Authorization", "").removeprefix("Bearer ")
    ).strip()
    if not provided or not secrets.compare_digest(provided, configured_key):
        return False, "Invalid or missing Edge API key."
    return True, "OK"


@app.route("/api/edge/sync", methods=["POST"])
def edge_sync():
    """Ingest attendance, occupancy events, summary, and security alerts from a local YOLOv8 edge host."""
    ok, msg = _verify_edge_api_key()
    if not ok:
        return jsonify({"ok": False, "error": msg}), 401

    payload = request.get_json(silent=True) or {}
    counts = {"occupancy_events": 0, "attendance": 0, "security_alerts": 0, "daily_summary": 0}

    for ev in payload.get("occupancy_events") or []:
        db.record_occupancy_event(
            track_id=ev.get("track_id", 0),
            person_type=ev.get("person_type", "UNKNOWN"),
            person_id=ev.get("person_id", "UNKNOWN"),
            person_name=ev.get("person_name", "Unknown Person"),
            event_type=ev.get("event_type", "ENTRY"),
            current_occupancy=ev.get("current_occupancy", 0),
            confidence=ev.get("confidence", 0.0),
            date_str=ev.get("date"),
            time_str=ev.get("time"),
        )
        counts["occupancy_events"] += 1

    for att in payload.get("attendance") or []:
        if att.get("employee_id"):
            db.mark_attendance(
                employee_id=att["employee_id"],
                date_str=att.get("date"),
                time_str=att.get("time"),
            )
            counts["attendance"] += 1

    for alert in payload.get("security_alerts") or []:
        db.record_security_alert(
            alert_type=alert.get("alert_type", "EDGE_ALERT"),
            severity=alert.get("severity", "MEDIUM"),
            message=alert.get("message", "Security alert from edge node"),
            track_id=alert.get("track_id"),
            details=alert.get("details", ""),
            date_str=alert.get("date"),
            time_str=alert.get("time"),
        )
        counts["security_alerts"] += 1

    summary = payload.get("daily_summary")
    if isinstance(summary, dict) and summary:
        db.update_daily_summary(
            total_entries=summary.get("total_entries", 0),
            total_exits=summary.get("total_exits", 0),
            peak_occupancy=summary.get("peak_occupancy", 0),
            current_occupancy=summary.get("current_occupancy", 0),
            known_inside=summary.get("known_inside", 0),
            unknown_inside=summary.get("unknown_inside", 0),
            date_str=summary.get("date"),
        )
        counts["daily_summary"] = 1

    return jsonify({"ok": True, "synced": counts, "timestamp": datetime.now().isoformat(timespec="seconds")})


@app.route("/recognition")
@login_required
def recognition():
    raw_events = db.get_recognition_events(limit=200)
    events = []
    for ev in raw_events:
        item = dict(ev)
        item["confidence"] = _to_confidence_pct(item.get("confidence", 0.0), item.get("person_type", "UNKNOWN"))
        events.append(item)

    live_det = stream_manager.get_latest_detection()
    current_detection = events[0] if events else {}
    if live_det:
        p_type = "KNOWN" if live_det.get("employee_id") else "UNKNOWN"
        current_detection = {
            "person_id": live_det.get("employee_id", "UNKNOWN"),
            "person_name": live_det.get("name", "Unknown Person"),
            "department": live_det.get("department", ""),
            "position": live_det.get("position", ""),
            "person_type": p_type,
            "confidence": _to_confidence_pct(live_det.get("confidence", 0.0), p_type),
            "event_type": "ENTRY",
            "time": datetime.now().strftime("%H:%M:%S"),
            "track_id": live_det.get("track_id", "-"),
        }

    return render_template(
        "recognition.html",
        recognition_events=events,
        current_detection=current_detection,
        cameras=stream_manager.get_camera_list(),
        camera_stream_url=url_for("video_feed"),
    )


@app.route("/video_feed")
@login_required
def video_feed():
    cam_param = request.args.get("camera")
    cam_index = int(cam_param) if cam_param is not None and cam_param.lstrip("-").isdigit() else None
    return Response(
        stream_manager.generate_mjpeg(camera_index=cam_index),
        mimetype="multipart/x-mixed-replace; boundary=frame",
    )


@app.route("/api/recognition/analyze-frame", methods=["POST"])
@login_required
def analyze_browser_frame():
    """Analyze a single JPEG/PNG frame uploaded from a remote browser webcam in cloud deployments."""
    file_storage = request.files.get("frame")
    if not file_storage:
        return jsonify({"ok": False, "error": "Missing frame image"}), 400
    arr = np.frombuffer(file_storage.read(), dtype=np.uint8)
    frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if frame is None or frame.size == 0:
        return jsonify({"ok": False, "error": "Invalid frame image"}), 400
    tracker = stream_manager._get_tracker()
    if tracker is None:
        return jsonify({"ok": False, "error": "Tracker unavailable"}), 503
    _, events = tracker.process_frame(frame)
    latest = stream_manager.get_latest_detection()
    return jsonify({"ok": True, "events": events, "latest_detection": latest})


@app.route("/occupancy")
@login_required
def occupancy():
    today = datetime.now().strftime("%Y-%m-%d")
    selected_date = request.args.get("date", today).strip() or today
    occupancy_summary = db.get_daily_summary(date_str=selected_date)
    raw_events = db.get_recent_events(limit=150, date_str=selected_date)
    occupancy_events = []
    for ev in raw_events:
        item = dict(ev)
        item["confidence"] = _to_confidence_pct(item.get("confidence", 0.0), item.get("person_type", "UNKNOWN"))
        occupancy_events.append(item)
    hourly_stats = _compute_hourly_occupancy_stats(occupancy_events)

    return render_template(
        "occupancy.html",
        occupancy_summary=occupancy_summary,
        occupancy_events=occupancy_events,
        hourly_stats=hourly_stats,
        capacity_limit=CAPACITY_LIMIT,
    )


# ---------------------------------------------------------------------------
# Security Alerts & Snapshot Serving Routes
# ---------------------------------------------------------------------------
@app.route("/security-alerts")
@login_required
def security_alerts():
    alerts = db.get_security_alerts(limit=300)
    enriched_alerts = []
    stats = {"unknown_person": 0, "camera_offline": 0, "multiple_id": 0, "spoof_attempt": 0, "active": 0}

    for alert in alerts:
        item = dict(alert)
        item["snapshot_url"] = _build_snapshot_url(item.get("snapshot_path"))
        enriched_alerts.append(item)

        a_type = str(item.get("alert_type", "")).upper()
        if a_type == "UNKNOWN_PERSON":
            stats["unknown_person"] += 1
        elif a_type == "CAMERA_OFFLINE":
            stats["camera_offline"] += 1
        elif "MULTIPLE" in a_type:
            stats["multiple_id"] += 1
        elif "SPOOF" in a_type:
            stats["spoof_attempt"] += 1
        if str(item.get("status", "")).upper() == "ACTIVE":
            stats["active"] += 1

    return render_template(
        "security_alerts.html",
        alerts=enriched_alerts,
        alert_stats=stats,
        cameras=stream_manager.get_camera_list(),
    )


@app.route("/security-alerts/<int:alert_id>/acknowledge", methods=["POST"])
@login_required
@role_required(ROLE_ADMIN, ROLE_SECURITY)
def acknowledge_alert(alert_id):
    actor = session.get("username", "Security Admin")
    updated = db.acknowledge_security_alert(alert_id, acknowledged_by=actor)
    _audit(
        "ALERT_ACKNOWLEDGED",
        target=f"alert#{alert_id}",
        status="SUCCESS" if updated else "FAILED",
    )
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"ok": bool(updated), "status": "ACKNOWLEDGED"}), (200 if updated else 404)
    flash("Security alert acknowledged." if updated else "Alert not found.", "success" if updated else "warning")
    return redirect(url_for("security_alerts"))


@app.route("/security-alerts/<int:alert_id>/dismiss", methods=["POST"])
@login_required
@role_required(ROLE_ADMIN, ROLE_SECURITY)
def dismiss_alert(alert_id):
    actor = session.get("username", "Security Admin")
    updated = db.dismiss_security_alert(alert_id, acknowledged_by=actor)
    _audit(
        "ALERT_DISMISSED",
        target=f"alert#{alert_id}",
        status="SUCCESS" if updated else "FAILED",
    )
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"ok": bool(updated), "status": "DISMISSED"}), (200 if updated else 404)
    flash("Security alert dismissed." if updated else "Alert not found.", "info" if updated else "warning")
    return redirect(url_for("security_alerts"))


@app.route("/snapshots/<path:filename>")
@login_required
def serve_snapshot(filename):
    snap_dir = os.path.abspath(os.path.join(PROJECT_ROOT, "reports", "pending_snapshots"))
    target = os.path.abspath(os.path.join(snap_dir, filename))
    if not target.startswith(snap_dir + os.sep) or not os.path.isfile(target):
        abort(404)
    rel = os.path.relpath(target, snap_dir)
    return send_from_directory(snap_dir, rel)


# ---------------------------------------------------------------------------
# System Health Dashboard, Backup Scheduler, User Management & Audit Logs
# ---------------------------------------------------------------------------
@app.route("/system-health")
@login_required
@role_required(ROLE_ADMIN, ROLE_SECURITY)
def system_health():
    vm = psutil.virtual_memory()
    disk = psutil.disk_usage(PROJECT_ROOT)
    proc_mem_mb = round(psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024), 1)
    cpu_pct = round(psutil.cpu_percent(interval=0.1), 1)

    if db.is_postgres:
        db_display_path = "PostgreSQL (DATABASE_URL)"
        try:
            with db.get_connection() as conn:
                sz = conn.execute("SELECT pg_database_size(current_database()) / 1024.0").fetchone()[0]
                db_size_kb = round(float(sz or 0.0), 1)
        except Exception:
            db_size_kb = 0.0
    else:
        db_display_path = db.db_path
        db_size_kb = round(os.path.getsize(db.db_path) / 1024.0, 1) if os.path.exists(db.db_path) else 0.0
    table_counts = db.get_system_table_counts()
    yolo_path = os.path.join(PROJECT_ROOT, "yolov8n.pt")
    trainer_path = get_face_trainer_path()
    label_map_path = get_label_map_path()

    with db.get_connection() as conn:
        users = [
            dict(r)
            for r in conn.execute(
                "SELECT id, username, role, must_change_password, last_login, created_at FROM app_users ORDER BY id ASC"
            ).fetchall()
        ]

    audit_action = request.args.get("audit_action", "ALL").strip()
    audit_user = request.args.get("audit_user", "").strip()
    audit_logs = db.get_audit_logs(
        action=audit_action or "ALL",
        username=audit_user or None,
        limit=150,
    )

    health_metrics = {
        "cpu_pct": cpu_pct,
        "ram_pct": round(vm.percent, 1),
        "ram_used_gb": round(vm.used / (1024 ** 3), 2),
        "ram_total_gb": round(vm.total / (1024 ** 3), 2),
        "process_mem_mb": proc_mem_mb,
        "disk_pct": round(disk.percent, 1),
        "disk_free_gb": round(disk.free / (1024 ** 3), 2),
        "db_path": db_display_path,
        "db_backend": db.backend_name,
        "db_size_kb": db_size_kb,
        "table_counts": table_counts,
        "models": {
            "yolo_present": os.path.exists(yolo_path),
            "lbph_present": os.path.exists(trainer_path),
            "label_map_present": os.path.exists(label_map_path),
        },
        "cameras": stream_manager.get_camera_list(),
    }

    return render_template(
        "system_health.html",
        health=health_metrics,
        scheduler=backup_scheduler.get_status(),
        users=users,
        valid_roles=VALID_ROLES,
        audit_logs=audit_logs,
        audit_action=audit_action,
        audit_user=audit_user,
    )


@app.route("/system-health/backup-now", methods=["POST"])
@login_required
@role_required(ROLE_ADMIN)
def trigger_backup():
    res = backup_scheduler.trigger_now(tag="manual")
    ok = res.get("status") == "SUCCESS"
    _audit(
        "BACKUP_CREATED",
        target=os.path.basename(res.get("backup_path") or ""),
        details=f"status={res.get('status')}, size={res.get('size_bytes', 0)}",
        status="SUCCESS" if ok else "FAILED",
    )
    flash(
        f"Database backup created: {os.path.basename(res['backup_path'])}" if ok else f"Backup failed: {res.get('error')}",
        "success" if ok else "danger",
    )
    return redirect(url_for("system_health"))


@app.route("/system-health/restore", methods=["POST"])
@login_required
@role_required(ROLE_ADMIN)
def restore_backup():
    filename = secure_filename(request.form.get("backup_filename", "").strip())
    if not filename:
        flash("Please choose a valid backup file to restore.", "warning")
        return redirect(url_for("system_health"))

    backup_dir = os.path.abspath(backup_manager.backup_dir)
    target_path = os.path.abspath(os.path.join(backup_dir, filename))
    if not target_path.startswith(backup_dir + os.sep) or not os.path.isfile(target_path):
        flash("Selected backup file was not found.", "danger")
        return redirect(url_for("system_health"))

    res = backup_manager.restore_database(target_path)
    ok = res.get("status") == "SUCCESS"
    _audit(
        "BACKUP_RESTORED",
        target=filename,
        details=f"safety_backup={os.path.basename(res.get('safety_backup') or '')}",
        status="SUCCESS" if ok else "FAILED",
    )
    flash(
        f"Database restored from {filename}." if ok else f"Restore failed: {res.get('error')}",
        "success" if ok else "danger",
    )
    return redirect(url_for("system_health"))


@app.route("/system-health/backup/<filename>/download")
@login_required
@role_required(ROLE_ADMIN)
def download_backup(filename):
    safe_name = secure_filename(filename)
    backup_dir = os.path.abspath(backup_manager.backup_dir)
    target = os.path.abspath(os.path.join(backup_dir, safe_name))
    if not target.startswith(backup_dir + os.sep) or not os.path.isfile(target):
        abort(404)
    _audit("BACKUP_DOWNLOADED", target=safe_name)
    return send_from_directory(backup_dir, safe_name, as_attachment=True)


@app.route("/system-health/users/create", methods=["POST"])
@login_required
@role_required(ROLE_ADMIN)
def create_user():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    role = request.form.get("role", ROLE_VIEWER).strip()

    if len(username) < 3:
        flash("Username must be at least 3 characters.", "danger")
        return redirect(url_for("system_health"))
    if role not in VALID_ROLES:
        flash("Invalid role selected.", "danger")
        return redirect(url_for("system_health"))

    strong_ok, msg = _validate_password_strength(password)
    if not strong_ok:
        flash(msg, "danger")
        return redirect(url_for("system_health"))

    try:
        with db.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO app_users (username, password_hash, role, must_change_password)
                VALUES (?, ?, ?, 1)
                """,
                (username, generate_password_hash(password), role),
            )
        _audit("USER_CREATED", target=username, details=f"role={role}, force_password_change=True")
        flash(f"User '{username}' ({role}) created. Password change will be required on first login.", "success")
    except Exception as exc:
        _audit("USER_CREATE_ERROR", target=username, details=str(exc), status="FAILED")
        flash(f"Could not create user: {exc}", "danger")

    return redirect(url_for("system_health"))


@app.route("/system-health/users/<int:user_id>/reset-password", methods=["POST"])
@login_required
@role_required(ROLE_ADMIN)
def reset_user_password(user_id):
    temp_password = request.form.get("temp_password", "")
    strong_ok, msg = _validate_password_strength(temp_password)
    if not strong_ok:
        flash(msg, "danger")
        return redirect(url_for("system_health"))

    with db.get_connection() as conn:
        user = conn.execute("SELECT username FROM app_users WHERE id = ?", (user_id,)).fetchone()
        if not user:
            flash("User not found.", "warning")
            return redirect(url_for("system_health"))
        conn.execute(
            "UPDATE app_users SET password_hash = ?, must_change_password = 1 WHERE id = ?",
            (generate_password_hash(temp_password), user_id),
        )

    _audit("USER_PASSWORD_RESET", target=user["username"], details="Forced change on next login")
    flash(f"Temporary password set for '{user['username']}'. Password change will be required on next login.", "success")
    return redirect(url_for("system_health"))


@app.route("/system-health/audit-logs/export")
@login_required
@role_required(ROLE_ADMIN)
def export_audit_logs():
    logs = db.get_audit_logs(limit=1000)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Date", "Time", "Username", "Role", "Action", "Target", "Status", "IP Address", "Details"])
    for row in logs:
        writer.writerow([
            row.get("id", ""),
            row.get("date", ""),
            row.get("time", ""),
            row.get("username", ""),
            row.get("role", ""),
            row.get("action", ""),
            row.get("target", ""),
            row.get("status", ""),
            row.get("ip_address", ""),
            row.get("details", ""),
        ])
    _audit("AUDIT_LOGS_EXPORTED", details=f"Exported {len(logs)} audit entries")
    mem = io.BytesIO(output.getvalue().encode("utf-8"))
    return send_file(
        mem,
        as_attachment=True,
        download_name=f"audit_logs_{datetime.now().strftime('%Y%m%d')}.csv",
        mimetype="text/csv",
    )


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    host = os.environ.get("FLASK_HOST", "127.0.0.1")
    port = int(os.environ.get("FLASK_PORT", "5000"))
    debug_mode = os.environ.get("FLASK_DEBUG", "false").lower() in ("1", "true", "yes")
    app.run(host=host, port=port, debug=debug_mode, threaded=True)
