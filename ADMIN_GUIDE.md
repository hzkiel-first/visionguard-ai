# Administrator Guide — AI Human Recognition System (`amsalu`)

**Active Project Root**: `C:\Users\HP\Desktop\Amsalu\AI_Human_Recognition_System`

---

## 1. Production Configuration (`config/settings.yaml`)
All core operational thresholds are managed in `config\settings.yaml`:
- `camera.primary_index` / `fallback_index`: Hardware camera indices (`0`, `1`) with automatic `SimulatedCamera` failover.
- `recognition.confidence_threshold`: LBPH distance threshold (`150.0`) and `vote_threshold` (`2` agreeing frames).
- `occupancy.yolo_conf` (`0.35`), `hysteresis_px` (`6`), `min_displacement_px` (`4`), `crossing_cooldown_sec` (`2.0`).
- `attendance.late_threshold`: Arrival cutoff (`09:00:00`) used for late-arrival detection and late-minutes calculation.
- `security.capacity_limit`: Facility capacity limit (`50`) with warning alerts starting at 80% (`capacity_warning_ratio: 0.80`).
- `backup`: Automated daily backups (`interval_hours: 24`, `retention_days: 30`, `max_backups: 50`).

## 2. Launching in Production
Run from `C:\Users\HP\Desktop\Amsalu\AI_Human_Recognition_System`:
```powershell
.\run_production.ps1
```
The launcher:
1. Creates local `config\temp`, `config\torchinductor`, `database\backups`, and `reports\pending_snapshots`.
2. Sets `TEMP`, `TMP`, `TORCHINDUCTOR_CACHE_DIR`, and `YOLO_CONFIG_DIR` to project-local directories.
3. Executes pre-flight checks (`settings.yaml`, `yolov8n.pt`, `face_trainer.yml`, `label_map.json`, `DatabaseManager`).
4. Runs `BackupManager.auto_backup_if_due()`.
5. Starts `main.py`.

## 3. Database Backup & Recovery (`backup_manager.py`)
- **Manual Backup**:
  ```powershell
  python .\database\backup_manager.py
  ```
- **Verification**: `BackupManager.verify_backup(path)` executes `PRAGMA integrity_check` and confirms all 6 tables (`employees`, `attendance`, `occupancy_events`, `occupancy_daily_summary`, `pending_snapshots`, `security_alerts`) exist.
- **Restore**: `BackupManager.restore_database(backup_path)` verifies the backup, saves a `pre_restore` safety backup of the current database, and atomically restores via SQLite's online `backup()` API.

## 4. Security Alerts & Management KPIs
- Click **Security Alerts** on the main dashboard to review `UNKNOWN_PERSON` and `CAPACITY_WARNING` alerts, view pending visitor snapshots, and acknowledge or dismiss alerts.
- Click **Management KPI** to view institution-wide attendance rate %, present/absent counts, live occupancy, and department-level attendance breakdown.
