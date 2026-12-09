# Project Analysis: `C:\Users\HP\Desktop\amsalu`

**Analysis Date**: 2026-11-28  
**Target Project Root**: `C:\Users\HP\Desktop\amsalu`  
**Verification Status**: **CONFIRMED** — `C:\Users\HP\Desktop\amsalu` is the **AI Human Recognition, Attendance and Occupancy Monitoring System** project.

---

## 1. Executive Summary & Findings

1. **Is `amsalu` the Human Recognition project?**  
   **Yes.** `C:\Users\HP\Desktop\amsalu` contains the original AI Human Recognition, Attendance and Occupancy Monitoring System (`AI_Human_Recognition_System/`), its SQLite database (`database/system.db`), enrolled face dataset (`face_database/Emp001/`), trained OpenCV LBPH recognizer (`models/face_trainer.yml`), and YOLOv8 weights (`yolov8n.pt`), originally created on `2026-11-06`–`2026-11-07`, with initial occupancy-tracking additions from `2026-11-23`.

2. **Was previous work performed in the wrong project?**  
   **Yes.** Extensive development, bug fixing, verification, reporting, script creation, and production deployment setup were performed in `C:\Users\HP\Desktop\amsalu2` instead of `C:\Users\HP\Desktop\amsalu`.  
   - `C:\Users\HP\Desktop\amsalu2` is originally the **Habesha Marketplace** web application (React + Vite + Tailwind CSS + Supabase, defined in `amsalu.md`, `SPEC.md`, `package.json`, `src/`, and `supabase/`).  
   - From `2026-11-23` through `2026-11-28`, work on `AI_Human_Recognition_System` (including `PROJECT_ANALYSIS.md`, `BUG_REPORT.md`, `IMPROVEMENT_PLAN.md`, Phases 1–3, Pilot Validation, Database Migration, `run_production.ps1`, `.venv/`, `scripts/`, and `reports/`) was carried out inside `C:\Users\HP\Desktop\amsalu2`.  
   - Even `C:\Users\HP\Desktop\amsalu\AI_Human_Recognition_System\reports\occupancy_count_verification.txt` (generated `2026-11-23 20:55:25`) records:  
     `Database Path: C:\Users\HP\Desktop\amsalu2\AI_Human_Recognition_System\database\test_verification.db`.

3. **Compliance Constraints Observed**  
   - No files were copied from `amsalu2`.  
   - `amsalu2` was not modified or deleted.  
   - No code fixes have been implemented in `amsalu` yet; this document is analysis only.

---

## 2. Complete Folder Structure of `C:\Users\HP\Desktop\amsalu`

Every directory and file currently present in `C:\Users\HP\Desktop\amsalu`:

```text
C:\Users\HP\Desktop\amsalu\
├── PROJECT_ANALYSIS_AMSALU.md                                 # This analysis report
├── yolov8n.pt                                                 # 6,549,796 bytes | 2026-11-06 09:31:16 | Root YOLOv8 Nano weights
├── database\
│   ├── system.db                                              # 20,480 bytes    | 2026-11-07 09:32:49 | SQLite DB (employees, attendance)
│   ├── create_attendance_table.py                             # 322 bytes       | 2026-11-06 13:48:24 | Legacy attendance table creator
│   ├── view_employees.py                                      # 249 bytes       | 2026-11-06 11:17:06 | Legacy CLI employee viewer
│   └── database\
│       └── view_attendance.py                                 # 248 bytes       | 2026-11-06 14:03:33 | Legacy CLI attendance viewer
├── face_database\
│   └── Emp001\
│       └── face1.jpg ... face20.jpg                           # 20 images       | 2026-11-06 11:34–11:35 | Enrolled face samples (Emp001)
├── models\
│   └── face_trainer.yml                                       # 4,302,629 bytes | 2026-11-06 11:53:34 | Trained LBPH recognizer weights
└── AI_Human_Recognition_System\
    ├── main.py                                                # 12,307 bytes    | 2026-11-23 20:54:20 | Main Tkinter application entry point
    ├── occupancy_tracker.py                                   # 25,854 bytes    | 2026-11-23 20:53:25 | YOLOv8 + ByteTrack + LBPH + crossing engine
    ├── test_occupancy_system.py                               # 17,723 bytes    | 2026-11-23 20:55:02 | 9-test occupancy verification suite
    ├── yolov8n.pt                                             # 6,549,796 bytes | 2026-11-06 08:50:14 | App-local YOLOv8 Nano weights
    ├── database\
    │   └── db_manager.py                                      # 10,330 bytes    | 2026-11-23 20:42:05 | DatabaseManager class & SQLite schema
    ├── face_database\                                         # (Empty)         | 2026-11-06 08:04:37
    ├── logs\                                                  # (Empty)         | 2026-11-06 08:10:14
    ├── models\
    │   └── recognition\
    │       ├── employee_lookup.py                             # 497 bytes       | 2026-11-06 11:42:23 | CLI interactive employee lookup
    │       ├── get_employee.py                                # 375 bytes       | 2026-11-06 13:46:51 | CLI hardcoded Emp001 lookup
    │       ├── real_time_recognition.py                       # 3,685 bytes     | 2026-11-06 14:40:40 | Standalone webcam LBPH + attendance script
    │       ├── test_face_detector.py                          # 1,743 bytes     | 2026-11-06 13:41:10 | Standalone Haar + LBPH webcam test
    │       └── train_model.py                                 # 1,047 bytes     | 2026-11-06 11:53:27 | Trains LBPH model from face_database/
    ├── registration\
    │   ├── capture_face.py                                    # 857 bytes       | 2026-11-06 11:20:34 | Webcam face capture (20 frames on SPACE)
    │   ├── face_recognition_test.py                           # 1,479 bytes     | 2026-11-06 13:16:50 | Webcam face recognition test
    │   └── register_employee.py                               # 2,074 bytes     | 2026-11-06 11:05:55 | Tkinter employee registration form
    ├── reports\
    │   ├── attendance_report.py                               # 695 bytes       | 2026-11-07 09:46:08 | Minimal Tkinter attendance table viewer
    │   ├── occupancy_count_verification.txt                   # 4,814 bytes     | 2026-11-23 20:55:25 | Generated occupancy verification report
    │   └── occupancy_report_gui.py                            # 7,845 bytes     | 2026-11-23 20:53:46 | Tkinter occupancy log & CSV export GUI
    └── videos\                                                # (Empty)         | 2026-11-06 08:11:13
```

---

## 3. Core Component Identification

### 3.1 Main Application Entry Point
- **`AI_Human_Recognition_System\main.py`** (393 lines)
  - Launches the Tkinter GUI (`AI Human Recognition System - Occupancy & Attendance`, `1420x940`).
  - Instantiates `OccupancyTracker()` from `occupancy_tracker.py`.
  - Provides 6 dashboard metric cards (`CURRENT OCCUPANCY`, `KNOWN PERSONS`, `UNKNOWN PERSONS`, `TOTAL ENTRIES`, `TOTAL EXITS`, `PEAK OCCUPANCY`).
  - Provides 7 action buttons:
    - `Open Video` (`open_video`)
    - `Start Webcam` (`start_webcam`, `cv2.VideoCapture(0)`)
    - `Stop Video` (`stop_video`)
    - `Register Employee` (spawns `registration/register_employee.py` via `subprocess.Popen`)
    - `Attendance Report` (spawns `reports/attendance_report.py` via `subprocess.Popen`)
    - `Occupancy Log` (calls `open_occupancy_report(parent=root, db_path=tracker.db.db_path)`)
    - `Reset Counts` (`tracker.reset_counts()`)

### 3.2 Database Files & Management Layer
- **`database\system.db`** (root SQLite database, `20,480` bytes)
  - Current tables observed in `C:\Users\HP\Desktop\amsalu\database\system.db`:
    - `employees` (`1` row): `('Emp001', 'Hzkiel Ahmed Ebrahim', 'ICT', 'student')`
    - `attendance` (`3` rows): `(1, 'Emp001', '2026-11-06', '14:27:04')`, `(2, 'Emp001', '2026-11-06', '14:40:48')`, `(3, 'Emp001', '2026-11-07', '09:32:49')`
    - `sqlite_sequence` (`1` row)
  - Note: `occupancy_events` and `occupancy_daily_summary` tables do **not** yet exist in `database\system.db`, and `AI_Human_Recognition_System\database\system.db` does **not** exist yet.
- **`AI_Human_Recognition_System\database\db_manager.py`** (`DatabaseManager`, 261 lines)
  - Defines schema creation for `employees`, `attendance`, `occupancy_events`, and `occupancy_daily_summary` plus indexes.
  - Resolves DB path via `OCCUPANCY_DB_PATH` env var, then `os.path.exists("database/system.db")` (CWD-dependent), else `DEFAULT_DB_PATH` (`AI_Human_Recognition_System/database/system.db`).
- **Legacy DB Utility Scripts** (in root `database/`):
  - `database\create_attendance_table.py`
  - `database\view_employees.py`
  - `database\database\view_attendance.py`

### 3.3 Models & Recognition Files
- **Object Detection / Tracking Weights**:
  - `AI_Human_Recognition_System\yolov8n.pt` (6,549,796 bytes)
  - `yolov8n.pt` (root duplicate, 6,549,796 bytes)
  - Used by `OccupancyTracker` via `ultralytics.YOLO(...)` with `tracker="bytetrack.yaml"` and `classes=[0]`.
- **Face Recognition Weights & Training Data**:
  - `models\face_trainer.yml` (4,302,629 bytes — OpenCV LBPH trained model; note `AI_Human_Recognition_System\models\face_trainer.yml` does not exist, so `occupancy_tracker.py` falls back to `../models/face_trainer.yml`).
  - `face_database\Emp001\face1.jpg` ... `face20.jpg` (20 grayscale/color face captures; `AI_Human_Recognition_System\face_database\` is empty).
  - Note: `label_map.json` does **not** exist anywhere in `amsalu`.
- **Recognition & Training Scripts** (`AI_Human_Recognition_System\models\recognition\`):
  - `train_model.py` — Trains `cv2.face.LBPHFaceRecognizer_create()` from `face_database/` and saves `models/face_trainer.yml` (prints `label_map` to stdout only, does not save to JSON/DB).
  - `real_time_recognition.py` — Standalone webcam Haar Cascade + LBPH attendance script.
  - `test_face_detector.py` — Standalone Haar Cascade + LBPH test script.
  - `get_employee.py` — Hardcoded `Emp001` SQLite lookup utility.
  - `employee_lookup.py` — CLI `input()` SQLite lookup utility.

### 3.4 Reports & Verification Outputs
- **`AI_Human_Recognition_System\reports\occupancy_report_gui.py`** (193 lines)
  - Tkinter `OccupancyReportWindow` displaying 6 summary cards, `Event Type` (`ALL`, `ENTRY`, `EXIT`) and `Person Type` (`ALL`, `KNOWN`, `UNKNOWN`) combobox filters, `Treeview` event log, `Refresh Data`, and `Export CSV`.
- **`AI_Human_Recognition_System\reports\attendance_report.py`** (38 lines)
  - Minimal Tkinter `Treeview` executing `SELECT * FROM attendance` against relative path `"database/system.db"` (no `employees` join, no search, no date filter, no refresh, no CSV export).
- **`AI_Human_Recognition_System\reports\occupancy_count_verification.txt`** (84 lines)
  - Verification log from `2026-11-23 20:55:25` (references `amsalu2` test DB path).
- **`AI_Human_Recognition_System\test_occupancy_system.py`** (388 lines)
  - Automated 9-test verification suite for `OccupancyTracker` and `DatabaseManager`.

### 3.5 Configuration Files
- **Dedicated configuration files**: **None present** in `C:\Users\HP\Desktop\amsalu` (no `settings.yaml`, `.env`, `.ini`, `.json`, or `config/` directory exists).
- **Environment & In-Code Configuration currently used**:
  - `OCCUPANCY_DB_PATH` environment variable (checked in `AI_Human_Recognition_System\database\db_manager.py:11`).
  - `YOLO_CONFIG_DIR` environment variable defaulted to `..\config` in `AI_Human_Recognition_System\occupancy_tracker.py:17` (target `config\` directory does not yet exist).
  - Hardcoded parameters in `AI_Human_Recognition_System\occupancy_tracker.py`:
    - `tracker="bytetrack.yaml"` (Ultralytics built-in tracker config, line 247)
    - Entry line at `y = int(height * 0.42)`, exit line at `y = int(height * 0.58)` (lines 159–161)
    - `crossing_cooldown_seconds = 2.0` (line 130)
    - Stale track cleanup timeout `30.0` seconds (line 316)
    - LBPH recognition confidence threshold `< 150` and hardcoded `emp_id = "Emp001"` (lines 216–220).

---

## 4. Current State & Known Bugs Observed in `C:\Users\HP\Desktop\amsalu`

Direct inspection of the source files in `C:\Users\HP\Desktop\amsalu` confirms that the bugs previously diagnosed and fixed only in `amsalu2` are **still present** in `amsalu`:

1. **`face_checked = True` permanent lockout** (`occupancy_tracker.py:286, 293`):  
   `face_checked` is set to `True` on the track's very first frame, so line 293 (`if track.person_type == "UNKNOWN" and not track.face_checked:`) never executes on subsequent frames.
2. **Hardcoded `emp_id = "Emp001"`** (`occupancy_tracker.py:217-220`):  
   `_attempt_face_recognition()` ignores the LBPH `label` and always assigns `"Emp001"` (`"Hzkiel Ahmed Ebrahim"`).
3. **Missing `label_map.json` persistence** (`models/recognition/train_model.py:23, 56-61`):  
   `label_map` is printed to stdout and discarded instead of being saved to `models/label_map.json`.
4. **No retroactive attendance marking on late recognition** (`occupancy_tracker.py:297-309`):  
   Late recognition updates `unknown_inside` / `known_inside`, but never calls `self.db.mark_attendance(...)` or updates `occupancy_events`.
5. **Dropped detections when `box.id is None`** (`occupancy_tracker.py:265-266`):  
   Unassigned ByteTrack detections are skipped via `continue` with no spatial IoU fallback.
6. **Hardcoded relative paths & split root/subfolder layout**:  
   `registration/register_employee.py`, `registration/capture_face.py`, `registration/face_recognition_test.py`, `models/recognition/train_model.py`, `models/recognition/real_time_recognition.py`, `models/recognition/test_face_detector.py`, `models/recognition/get_employee.py`, `models/recognition/employee_lookup.py`, `reports/attendance_report.py`, and root `database/*.py` all use relative paths (`"database/system.db"`, `"models/face_trainer.yml"`, `"face_database"`). Additionally, `face_database/` and `models/` reside at root `amsalu\` rather than `AI_Human_Recognition_System\`, and `database/system.db` exists only at root `amsalu\database\system.db` without `occupancy_*` tables.
7. **Minimal `attendance_report.py`** (`reports/attendance_report.py`, 38 lines):  
   Lacks `employees` table join (Name, Department, Position), search bar, date filter, summary KPIs, refresh button, and CSV export.
8. **Disconnected `register_employee.py`** (`registration/register_employee.py`, 100 lines):  
   Does not auto-generate Employee IDs, does not launch face capture, and does not trigger model retraining.
9. **Single-frame LBPH prediction without CLAHE or majority-vote smoothing** (`occupancy_tracker.py:203-220`):  
   Uses `cv2.equalizeHist` and single-frame `conf < 150` without rolling prediction smoothing.
10. **No virtual environment or runtime config/cache setup in `amsalu`**:  
    No `.venv`, no `config/settings.yaml`, no local `temp/` or `torchinductor/` directories, no `run_production.ps1`, and `main.py` lacks simulated-video/fallback handling, FPS/latency monitoring, security alerts, or management dashboard.

---

## 5. Work That Must Be Redone in `C:\Users\HP\Desktop\amsalu`

All fixes, enhancements, configurations, and tests must be implemented and verified **freshly and directly inside `C:\Users\HP\Desktop\amsalu`** (without copying files from `amsalu2`):

1. **Workspace & Environment Setup in `amsalu`**
   - Set up/verify Python virtual environment and dependencies (`ultralytics`, `opencv-contrib-python`, `pillow`, `numpy`, `pyyaml`, etc.) for `C:\Users\HP\Desktop\amsalu`.
   - Establish `AI_Human_Recognition_System\config\` (`settings.yaml`, `Ultralytics\`, `temp\`, `torchinductor\`) and consolidate/resolve paths cleanly between root `database\system.db`, `face_database\`, `models\`, and `AI_Human_Recognition_System\`.
   - Ensure `OCCUPANCY_DB_PATH` / production DB handling, WAL mode, and backup support are properly configured for `amsalu`.

2. **Core Bug Fixes (Detection, Face Recognition, Occupancy, Database)**
   - Fix `occupancy_tracker.py`: multi-frame face recognition retry window, dynamic `label_map.json` lookup, CLAHE preprocessing & majority-vote smoothing, spatial IoU fallback for `box.id is None`, retroactive attendance logging on late recognition, and hysteresis/hovering anti-duplicate boundary crossing guards.
   - Fix `train_model.py`: persist `models/label_map.json` alongside `face_trainer.yml` and resolve paths relative to project/app root.
   - Fix `db_manager.py` and path resolution across all scripts (`registration/`, `models/recognition/`, `reports/`) so running from either `amsalu\` or `amsalu\AI_Human_Recognition_System\` accesses the exact same database, models, and face dataset.

3. **Feature & UI/Reporting Implementations**
   - Upgrade `registration/register_employee.py` (auto Employee ID, integrated webcam face capture, automated model retraining).
   - Upgrade `reports/attendance_report.py` (employee joins, late/absent analytics, search, date filters, CSV export).
   - Enhance `reports/occupancy_report_gui.py`, add security alerts / unknown-visitor snapshot review, and add management analytics dashboard.
   - Enhance `main.py` (FPS/track status banner, capacity alerts, responsive feed/failover handling).
   - Create production launcher (`run_production.ps1`) and updated documentation/guides scoped strictly to `C:\Users\HP\Desktop\amsalu`.

4. **End-to-End Testing & Verification in `amsalu`**
   - Fix `test_occupancy_system.py` report output paths to target `C:\Users\HP\Desktop\amsalu\AI_Human_Recognition_System\reports\`.
   - Re-run all verification suites (unit, regression, face recognition, multi-person crossing, database persistence/WAL, security hardening, live/simulated camera validation, and endurance tests) inside `C:\Users\HP\Desktop\amsalu` and generate fresh verification reports.
