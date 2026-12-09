# Troubleshooting Guide — AI Human Recognition System (`amsalu`)

---

## 1. Database Write or Lock Errors (`attempt to write a readonly database`)
- **Cause**: CWD mismatch or concurrent SQLite connections without WAL mode.
- **Resolution**:
  - Always use `DatabaseManager()` from `database\db_manager.py` (which enforces `PRAGMA journal_mode = WAL`, `PRAGMA busy_timeout = 10000`, and deterministic connection closing via `ManagedConnection`).
  - Run `.\run_production.ps1 -ValidateOnly` to verify database accessibility and integrity.

## 2. Torch Inductor or Ultralytics Temp Permission Errors
- **Cause**: Restricted OS `%TEMP%` or `%APPDATA%` directories.
- **Resolution**: Launch with `.\run_production.ps1`, which routes `TEMP`, `TMP`, `TORCHINDUCTOR_CACHE_DIR`, and `YOLO_CONFIG_DIR` into `C:\Users\HP\Desktop\Amsalu\AI_Human_Recognition_System\config\`.

## 3. Hardware Camera Unavailable
- **Symptom**: Webcam index `0` or `1` is disconnected or in use.
- **Behavior**: `ReliableCameraStream` automatically engages `SimulatedCamera` failover so the dashboard and tracker continue operating without crashing.

## 4. Unrecognized Enrolled Employee / Low-Light Issues
- **Checks**:
  1. Ensure `face_database\<EmployeeID>` contains clear face images.
  2. Run `python .\models\recognition\train_model.py` to regenerate both `models\face_trainer.yml` and `models\label_map.json`.
  3. Verify `models\label_map.json` contains the employee ID mapping.

## 5. Restoring a Corrupted Database
1. Inspect available backups in `C:\Users\HP\Desktop\Amsalu\AI_Human_Recognition_System\database\backups\`.
2. Verify and restore using Python:
   ```python
   from database.backup_manager import BackupManager
   bm = BackupManager()
   backups = bm.list_backups()
   print(bm.restore_database(backups[0]))
   ```
