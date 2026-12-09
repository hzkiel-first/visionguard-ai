# `amsalu` Baseline Status Report

**Report Date**: 2026-11-28  
**Active Project Root**: `C:\Users\HP\Desktop\amsalu`  
**Reference Analysis**: `C:\Users\HP\Desktop\amsalu\PROJECT_ANALYSIS_AMSALU.md`  
**Scope**: Baseline audit of `C:\Users\HP\Desktop\amsalu` only (`amsalu2` ignored completely).

---

## 1. Architecture & Component Baseline

### 1.1 Current Application Entry Point
- **Primary GUI Entry Point**: `C:\Users\HP\Desktop\amsalu\AI_Human_Recognition_System\main.py` (393 lines, last modified `2026-11-23 20:54:20`)
  - Initializes a global `OccupancyTracker()` instance at import/startup (`main.py:30`).
  - Builds a Tkinter dashboard (`1420x940`) featuring:
    - 6 live metric cards (`CURRENT OCCUPANCY`, `KNOWN PERSONS`, `UNKNOWN PERSONS`, `TOTAL ENTRIES`, `TOTAL EXITS`, `PEAK OCCUPANCY`).
    - 7 action buttons: `Open Video`, `Start Webcam` (`cv2.VideoCapture(0)`), `Stop Video`, `Register Employee`, `Attendance Report`, `Occupancy Log`, and `Reset Counts`.
    - Video/webcam rendering loop (`play_video()`, scheduled every `30 ms` via `video_label.after(30, play_video)`), resizing annotated frames to `1040x560`.
    - Latest boundary crossing & recognized person panel (`Person / Track ID`, `Name`, `Event Status`, `Timestamp`).
  - Sub-module launching:
    - `Register Employee` spawns `registration/register_employee.py` via `subprocess.Popen([sys.executable, reg_script], cwd=CURRENT_DIR)`.
    - `Attendance Report` spawns `reports/attendance_report.py` via `subprocess.Popen([sys.executable, att_script], cwd=CURRENT_DIR)`.
    - `Occupancy Log` opens `open_occupancy_report(parent=root, db_path=tracker.db.db_path)` from `reports/occupancy_report_gui.py`.
- **Legacy Standalone Entry Point**: `AI_Human_Recognition_System\models\recognition\real_time_recognition.py` (190 lines, `2026-11-06 14:40:40`) — standalone OpenCV webcam face recognition & attendance script.

### 1.2 Database Configuration
- **Database Manager**: `C:\Users\HP\Desktop\amsalu\AI_Human_Recognition_System\database\db_manager.py` (261 lines, `2026-11-23 20:42:05`)
  - Path resolution in `get_db_path()`:
    1. Checks `os.environ.get("OCCUPANCY_DB_PATH")`.
    2. Checks `os.path.exists("database/system.db")` relative to the current working directory (`CWD`).
    3. Falls back to `DEFAULT_DB_PATH` (`AI_Human_Recognition_System\database\system.db`).
  - Connection handling: `DatabaseManager.get_connection()` calls `sqlite3.connect(self.db_path, timeout=10.0)` with `conn.row_factory = sqlite3.Row`.
    - Does **not** configure `PRAGMA journal_mode=WAL`.
    - Does **not** manage `TEMP`/`TMP` or production paths outside the workspace.
    - No `backup_manager.py` exists.
  - Schema defined in `DatabaseManager.init_db()`:
    - `employees` (`employee_id` PK, `name`, `department`, `position`)
    - `attendance` (`id` PK, `employee_id`, `date`, `time`)
    - `occupancy_events` (`id` PK, `track_id`, `person_type`, `person_id`, `person_name`, `event_type`, `timestamp`, `date`, `time`, `current_occupancy`, `confidence`)
    - `occupancy_daily_summary` (`date` PK, `total_entries`, `total_exits`, `peak_occupancy`, `current_occupancy`, `known_inside`, `unknown_inside`, `last_updated`)
    - Indexes: `idx_occ_events_date`, `idx_occ_events_type`, `idx_occ_events_track`, `idx_attendance_date`.
- **SQLite Database File on Disk**:
  - `C:\Users\HP\Desktop\amsalu\database\system.db` (`20,480` bytes, `2026-11-07 09:32:49`).
  - Contains only `employees` (`1` row: `Emp001 | Hzkiel Ahmed Ebrahim | ICT | student`), `attendance` (`3` rows), and `sqlite_sequence`.
  - `occupancy_events` and `occupancy_daily_summary` do **not** yet exist in `C:\Users\HP\Desktop\amsalu\database\system.db`, and `AI_Human_Recognition_System\database\system.db` does **not** exist yet.
- **Hardcoded Direct Connections**:
  - `registration\register_employee.py`, `reports\attendance_report.py`, `models\recognition\real_time_recognition.py`, `models\recognition\get_employee.py`, `models\recognition\employee_lookup.py`, and root `database\*.py` bypass `db_manager.py` and call `sqlite3.connect("database/system.db")` directly using relative paths.

### 1.3 Face Recognition Implementation
- **Integrated Recognition Pipeline** (`AI_Human_Recognition_System\occupancy_tracker.py`, lines 132–152, 182–225, 280–309):
  - `_init_face_recognizer()` initializes `cv2.face.LBPHFaceRecognizer_create()`, searches `AI_Human_Recognition_System\models\face_trainer.yml` then `..\models\face_trainer.yml` (resolving to `C:\Users\HP\Desktop\amsalu\models\face_trainer.yml`, `4,302,629` bytes), and loads `haarcascade_frontalface_default.xml` from `cv2.data.haarcascades`.
  - `_attempt_face_recognition(frame, bbox)` extracts the upper `45%` of the person bounding box, converts to grayscale, applies `cv2.equalizeHist(gray)`, detects faces (`scaleFactor=1.1, minNeighbors=4, minSize=(40, 40)`), resizes ROIs to `(200, 200)`, and calls `self.face_recognizer.predict(face_roi)`.
  - **Current Limitations / Bugs**:
    - `emp_id = "Emp001"` is hardcoded when `conf < 150` (`occupancy_tracker.py:217`); the predicted integer `label` is ignored and no `label_map.json` exists.
    - `self.tracks[track_id].face_checked = True` is set immediately on the first frame (`occupancy_tracker.py:286`), disabling the retry check on line 293 and permanently locking missed faces as `UNKNOWN`.
    - Uses `cv2.equalizeHist` instead of CLAHE and single-frame prediction without rolling majority voting.
    - Late-recognition upgrades (lines 297–303) adjust `unknown_inside`/`known_inside` but never call `self.db.mark_attendance()`.
- **Model Training & Dataset**:
  - Dataset: `C:\Users\HP\Desktop\amsalu\face_database\Emp001\face1.jpg` ... `face20.jpg` (20 images; `AI_Human_Recognition_System\face_database\` is empty).
  - Trainer: `AI_Human_Recognition_System\models\recognition\train_model.py` reads relative `"face_database"`, saves `"models/face_trainer.yml"`, and prints `label_map` to stdout without persisting `label_map.json`.
- **Registration & Capture Scripts**:
  - `registration\register_employee.py` (Tkinter form inserting into `employees` and creating `face_database/{employee_id}` without auto-ID, face capture, or retraining).
  - `registration\capture_face.py` (standalone OpenCV SPACE-key capture saving 20 frames).
  - `registration\face_recognition_test.py` and `models\recognition\test_face_detector.py` (standalone webcam tests).

### 1.4 YOLO Implementation
- **Model Weights**:
  - `C:\Users\HP\Desktop\amsalu\AI_Human_Recognition_System\yolov8n.pt` (`6,549,796` bytes, `2026-11-06 08:50:14`).
  - `C:\Users\HP\Desktop\amsalu\yolov8n.pt` (root duplicate, `6,549,796` bytes, `2026-11-06 09:31:16`).
- **Runtime Configuration & Inference** (`AI_Human_Recognition_System\occupancy_tracker.py`):
  - `os.environ.setdefault("YOLO_CONFIG_DIR", os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "config")))` (`line 17`; target `config\` directory does not yet exist in `amsalu`).
  - `self.model = YOLO(self.yolo_model_path)` (`line 95`), defaulting to `AI_Human_Recognition_System\yolov8n.pt`.
  - Tracking invocation (`lines 244–250`):
    ```python
    results = self.model.track(
        source=frame,
        persist=True,
        tracker="bytetrack.yaml",
        classes=[0],
        verbose=False
    )
    ```
  - **Current Limitation**: Boxes with `box.id is None` are immediately skipped via `continue` (`lines 265–266`) with no spatial IoU fallback.

### 1.5 Occupancy Tracking Implementation
- **Core Engine**: `C:\Users\HP\Desktop\amsalu\AI_Human_Recognition_System\occupancy_tracker.py` (`TrackState` + `OccupancyTracker`, 615 lines, `2026-11-23 20:53:25`).
  - Uses bottom-center bounding box point `((x1 + x2) // 2, y2)` for floor-plane boundary crossing.
  - Default horizontal lines set in `set_default_boundaries(width, height)`:
    - `entry_line`: `y = int(height * 0.42)`
    - `exit_line`: `y = int(height * 0.58)`
  - Crossing geometry uses `ccw()`, `intersect()`, and `signed_line_side()`.
  - Anti-duplicate protections:
    - `TrackState` flags (`state`, `has_entered`, `has_exited`, `last_crossing_time`).
    - `crossing_cooldown_seconds = 2.0`.
    - Zero lower bound (`max(0, ...)` on `known_inside`, `unknown_inside`, `current_occupancy`).
  - Stale tracks removed after `30.0` seconds unseen.
  - Visual HUD (`draw_dashboard_overlay()`): draws Entry/Exit lines, yellow trajectory tails, color-coded bounding boxes, 6-metric top HUD banner, and temporary crossing notification banner.
- **Occupancy Reporting & Verification**:
  - `AI_Human_Recognition_System\reports\occupancy_report_gui.py` (193 lines) — Tkinter `OccupancyReportWindow` with 6 summary cards, Event/Person filters, `Refresh Data`, and `Export CSV`.
  - `AI_Human_Recognition_System\test_occupancy_system.py` (388 lines) — 9-test verification suite (`Baseline`, `Known Entry`, `Unknown Entry`, `Multi-Person Entry`, `Duplicate Prevention`, `Exit Crossing`, `Exit Duplicate Prevention`, `DB Persistence`, `HUD Rendering`).

---

## 2. Milestone & Fix Status Assessment in `C:\Users\HP\Desktop\amsalu`

| Milestone / Flag | Status in `amsalu` | Verification Evidence in `C:\Users\HP\Desktop\amsalu` |
| :--- | :---: | :--- |
| **`DATABASE_WRITE_FIXED`** | **NOT APPLIED** | `db_manager.py` lacks WAL mode (`PRAGMA journal_mode=WAL`), `ManagedConnection`, runtime `TEMP`/`TMP` configuration, and `backup_manager.py`. Legacy scripts (`register_employee.py`, `attendance_report.py`, `real_time_recognition.py`, etc.) still hardcode relative `"database/system.db"`. Root `database\system.db` (`2026-11-07`) has not been migrated/initialized with `occupancy_*` tables, and `AI_Human_Recognition_System\database\system.db` does not exist. |
| **`EMPLOYEE_REGISTRATION_FIXED`** | **NOT APPLIED** | `registration\register_employee.py` (`2026-11-06`, 100 lines) requires manual Employee ID input, uses relative `"database/system.db"` and `"face_database/{employee_id}"`, and does not trigger face capture or LBPH model retraining. |
| **`PHASE1_COMPLETED`** | **NOT APPLIED** | `occupancy_tracker.py` (`2026-11-23`) still skips `box.id is None` without spatial IoU recovery, sets `face_checked = True` on frame 1 (permanent `UNKNOWN` lockout), hardcodes `emp_id = "Emp001"`, uses `equalizeHist` instead of CLAHE, lacks rolling majority voting, and skips `mark_attendance()` on late recognition. `train_model.py` does not save `label_map.json`. No `config\settings.yaml` or `phase1_improvements_report.txt` exists. |
| **`PHASE2_COMPLETED`** | **NOT APPLIED** | `reports\attendance_report.py` (`2026-11-07`, 38 lines) lacks `employees` SQL join, late/absent analytics, search/date filters, and CSV export. Missing `security_alerts_gui.py`, `management_dashboard.py`, `pending_snapshots` & `security_alerts` DB schemas/flows, and `phase2_improvements_report.txt`. |
| **`PHASE3_COMPLETED`** | **NOT APPLIED** | Missing `database\backup_manager.py`, `config\` (`settings.yaml`, `temp\`, `torchinductor\`), `validate_live_camera.py`, `.venv\`, `run_production.ps1`, deployment/admin/user/troubleshooting guides, and `phase3_deployment_readiness_report.txt`. |

---

## 3. Baseline Conclusion

`C:\Users\HP\Desktop\amsalu` is currently at the **pre-fix baseline state** (`2026-11-06`–`2026-11-07` core files + `2026-11-23` initial occupancy tracking module). None of `DATABASE_WRITE_FIXED`, `EMPLOYEE_REGISTRATION_FIXED`, `PHASE1_COMPLETED`, `PHASE2_COMPLETED`, or `PHASE3_COMPLETED` have been applied in `C:\Users\HP\Desktop\amsalu` yet.
