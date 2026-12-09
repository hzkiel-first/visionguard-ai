# Gap Analysis: `C:\Users\HP\Desktop\amsalu`

**Analysis Date**: 2026-11-28  
**Active Project**: `C:\Users\HP\Desktop\amsalu`  
**Runtime Validation Report**: `reports/amsalu_runtime_validation.txt`  
**Status**: Pre-fix baseline verified; **no fixes applied yet**.

---

## 1. Summary Matrix of Missing Fixes & Phases

| Workstream | Current State in `amsalu` | Status |
| :--- | :--- | :---: |
| **`DATABASE_WRITE_FIXED`** | Basic `sqlite3.connect` (`journal_mode=delete`); relative paths in sub-scripts; `attendance_report.py` crashes when launched from `main.py`; no WAL/temp/production DB handling. | **MISSING** |
| **`EMPLOYEE_REGISTRATION_FIXED`** | Basic 100-line Tkinter form; manual ID entry; relative DB/face paths; disconnected from face capture and model training. | **MISSING** |
| **`PHASE1` Improvements** | Drops `box.id is None`; single-frame `face_checked=True` lockout; hardcoded `Emp001`; no `label_map.json`; no CLAHE or majority voting; no retroactive attendance logging; no hovering hysteresis. | **MISSING** |
| **`PHASE2` Improvements** | Minimal 38-line `attendance_report.py`; no late/absent analytics or CSV export; no `security_alerts_gui.py` or `management_dashboard.py`; no unknown-visitor pending snapshot workflow. | **MISSING** |
| **`PHASE3` Improvements** | No `backup_manager.py`; no `config/settings.yaml`; no `torchinductor`/`temp` isolation; no live/simulated camera validation harness; no `run_production.ps1`; no `.venv` or operational guides. | **MISSING** |

---

## 2. Detailed Gap Breakdown

### 2.1 `DATABASE_WRITE_FIXED` (Missing)
**Observed in `amsalu`:**
- `AI_Human_Recognition_System\database\db_manager.py`:
  - `get_connection()` opens `sqlite3.connect(self.db_path, timeout=10.0)` without setting `PRAGMA journal_mode=WAL`, `synchronous=NORMAL`, or `busy_timeout`. Runtime validation confirmed `journal_mode = delete`.
  - No `ManagedConnection` lifecycle/context hardening and no `configure_runtime_environment()` to configure writable `TEMP`/`TMP`/`OCCUPANCY_DB_PATH` paths outside restricted directories.
  - `get_db_path()` relies on CWD (`os.path.exists("database/system.db")`), causing split DB targets depending on whether scripts run from `amsalu\` vs `amsalu\AI_Human_Recognition_System\`.
- **Runtime Bug Confirmed**:
  - `AI_Human_Recognition_System\main.py:46-50` launches `reports\attendance_report.py` with `cwd=CURRENT_DIR` (`AI_Human_Recognition_System\`).
  - `reports\attendance_report.py:26` executes `sqlite3.connect("database/system.db")`, creating an empty `AI_Human_Recognition_System\database\system.db` and crashing with `sqlite3.OperationalError: no such table: attendance`.
  - `registration\register_employee.py:21`, `models\recognition\real_time_recognition.py:17`, `get_employee.py:5`, `employee_lookup.py:5`, `train_model.py:5`, and root `database\*.py` share the same relative-path vulnerability.
- No `database\backup_manager.py` or `database\backups\` exists.

### 2.2 `EMPLOYEE_REGISTRATION_FIXED` (Missing)
**Observed in `amsalu`:**
- `AI_Human_Recognition_System\registration\register_employee.py` (100 lines, `2026-11-06`):
  - Requires manual entry of `Employee ID` (`id_entry = tk.Entry(...)`) with no auto-generation (`EMP0001`, etc.) or duplicate-prevention lookup helper.
  - Connects directly to relative `"database/system.db"` and creates relative `f"face_database/{employee_id}"` (failing/fragmenting when invoked from `main.py` with `cwd=AI_Human_Recognition_System\`).
  - Does not integrate webcam face capture (`capture_face.py` is a separate CLI script) and does not trigger `train_model.py` or reload the recognizer after enrollment.

### 2.3 `PHASE1` Improvements (Missing)
*(Multi-Person Detection, Face Recognition Accuracy, Occupancy Counting)*
**Observed in `amsalu`:**
1. **Detection & Tracking (`occupancy_tracker.py`)**:
   - Lines `265-266`: `if box.id is None: continue` drops valid detections before ByteTrack confirms an ID; no spatial IoU association fallback exists.
2. **Face Recognition (`occupancy_tracker.py` & `models\recognition\train_model.py`)**:
   - Line `286`: sets `self.tracks[track_id].face_checked = True` on the very first frame, causing line `293` (`if track.person_type == "UNKNOWN" and not track.face_checked:`) to permanently skip retries on subsequent frames.
   - Line `217`: hardcodes `emp_id = "Emp001"` (and fallback `"Hzkiel Ahmed Ebrahim"`), completely ignoring the LBPH integer `label`.
   - `train_model.py`: never writes `models/label_map.json`; `occupancy_tracker.py` has no dynamic label-map loader.
   - Line `204`: uses `cv2.equalizeHist(gray)` instead of CLAHE (`cv2.createCLAHE`), and runtime validation on `face_database\Emp001\face1.jpg` detected `0` faces under current cascade/preprocessing settings.
   - No multi-frame rolling majority voting to eliminate single-frame identity flicker.
3. **Attendance & Occupancy State Machine (`occupancy_tracker.py`)**:
   - Lines `297-303`: late recognition upgrades update `unknown_inside`/`known_inside`, but never call `self.db.mark_attendance()` or update the prior `occupancy_events` row.
   - `_evaluate_crossing()` uses a 2-state (`OUTSIDE`/`INSIDE`) check with cooldown; lacks hysteresis displacement thresholds / 4-state transit guards and DB reconciliation checks.

### 2.4 `PHASE2` Improvements (Missing)
*(Attendance Analytics, Reporting Modernization, UI/UX, Security Alerts, Management Dashboard)*
**Observed in `amsalu`:**
- **Attendance Reporting (`reports\attendance_report.py`)**:
  - Still 38 lines executing `SELECT * FROM attendance`; lacks `employees` join (Name, Department, Position), late arrival / absent tracking, search bar, date filter, refresh button, summary KPIs, and CSV export.
- **Occupancy Reporting (`reports\occupancy_report_gui.py`)**:
  - Lacks date-range filtering, hourly aggregation, average duration / footfall summary cards, and auto-named export enhancements.
- **Security Alerts & Unknown Visitor Monitoring**:
  - Missing `reports\security_alerts_gui.py`, `security_alerts` and `pending_snapshots` database tables/queries, capacity threshold warning/alert banners (80% / 100%), and unknown-visitor snapshot capture (`reports\pending_snapshots\`).
- **Management Dashboard & UI/UX**:
  - Missing `reports\management_dashboard.py` (KPI aggregation, department attendance rates, hourly occupancy trend, executive export).
  - `main.py` lacks FPS / camera latency / active-tracks performance banner, camera-unavailable simulated fallback, and modal/non-blocking sub-view integration.

### 2.5 `PHASE3` Improvements (Missing)
*(Hardening, Config, Validation, Production Packaging)*
**Observed in `amsalu`:**
- **Configuration & Runtime Isolation**:
  - No `AI_Human_Recognition_System\config\settings.yaml`.
  - No local `config\temp\` or `config\torchinductor\` directories.
  - No dedicated `.venv` inside `C:\Users\HP\Desktop\amsalu` (relied on system Python during runtime validation).
- **Testing & Hardening**:
  - No `validate_live_camera.py`, no security/input-sanitization hardening suite, no performance/endurance benchmark suite, and `test_occupancy_system.py:357` still contains a hardcoded legacy path reference.
- **Backup, Launcher & Documentation**:
  - No `database\backup_manager.py`.
  - No `run_production.ps1` launcher.
  - No `INSTALLATION_GUIDE.md`, `ADMIN_GUIDE.md`, `USER_GUIDE.md`, or `TROUBLESHOOTING_GUIDE.md` in `amsalu`.
