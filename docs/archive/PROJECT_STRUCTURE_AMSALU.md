# Project Structure Inventory: `C:\Users\HP\Desktop\amsalu`

**Scan Timestamp**: 2026-11-28 19:39:00  
**Active Project Root**: `C:\Users\HP\Desktop\amsalu`  

---

## 1. Key Summary & Metadata

| Property | Value |
| :--- | :--- |
| **Total Folders Count** | `22` subdirectories (`23` including project root) |
| **Total Files Count** | `64` files scanned (`65` including `PROJECT_STRUCTURE_AMSALU.md`) |
| **Empty Folders Count** | `3` |
| **Duplicate File Groups** | `5` exact SHA-256 duplicate pairs (`10` files total) |
| **Backup Files Count** | `0` |
| **Project Entry Point** | **[`AI_Human_Recognition_System/main.py`](file:///C:/Users/HP/Desktop/amsalu/AI_Human_Recognition_System/main.py)** *(Primary Tkinter GUI)*<br>[`AI_Human_Recognition_System/models/recognition/real_time_recognition.py`](file:///C:/Users/HP/Desktop/amsalu/AI_Human_Recognition_System/models/recognition/real_time_recognition.py) *(Legacy standalone CLI/OpenCV)* |
| **Database Location** | **Active Production DB**: [`database/system.db`](file:///C:/Users/HP/Desktop/amsalu/database/system.db) (`49,152` bytes)<br>**Database Manager**: [`AI_Human_Recognition_System/database/db_manager.py`](file:///C:/Users/HP/Desktop/amsalu/AI_Human_Recognition_System/database/db_manager.py)<br>**App-Local Fallback (`DEFAULT_DB_PATH`)**: `AI_Human_Recognition_System/database/system.db` *(MISSING on disk; `get_db_path()` resolves to root `database/system.db`)* |
| **Model Locations** | **YOLOv8 Detection**: [`AI_Human_Recognition_System/yolov8n.pt`](file:///C:/Users/HP/Desktop/amsalu/AI_Human_Recognition_System/yolov8n.pt) (`6,549,796` bytes) + duplicate [`yolov8n.pt`](file:///C:/Users/HP/Desktop/amsalu/yolov8n.pt) (`6,549,796` bytes)<br>**LBPH Face Recognizer**: [`models/face_trainer.yml`](file:///C:/Users/HP/Desktop/amsalu/models/face_trainer.yml) (`4,302,629` bytes) *(App-local `AI_Human_Recognition_System/models/face_trainer.yml` and `label_map.json` are MISSING)* |

---

## 2. Highlighted Core Components

| Component | Path | Status / Notes |
| :--- | :--- | :--- |
| **`main.py`** | `AI_Human_Recognition_System\main.py` (`12,307` bytes) | Primary GUI entry point (393 lines) |
| **`occupancy_tracker.py`** | `AI_Human_Recognition_System\occupancy_tracker.py` (`25,854` bytes) | YOLOv8 + ByteTrack + LBPH + boundary crossing engine (615 lines) |
| **`db_manager.py`** | `AI_Human_Recognition_System\database\db_manager.py` (`16,048` bytes) | CWD-independent `DatabaseManager` & `ManagedConnection` WAL wrapper (415 lines) |
| **`database/`** | `database\` & `AI_Human_Recognition_System\database\` | Root holds `system.db` + helper scripts + nested `database\database\`; app folder holds `db_manager.py` |
| **`models/`** | `models\` & `AI_Human_Recognition_System\models\` | Root holds `face_trainer.yml`; app folder holds `recognition\` scripts (`train_model.py`, etc.) |
| **`face_database/`** | `face_database\` & `AI_Human_Recognition_System\face_database\` | Root holds `Emp001\` (`20` `.jpg` images); app folder is `[EMPTY]` |
| **`reports/`** | `reports\` & `AI_Human_Recognition_System\reports\` | GUI report viewers (`attendance_report.py`, `occupancy_report_gui.py`) + 4 duplicated `.txt` reports |
| **`config/`** | `config\` (`config\Ultralytics\settings.json`) | Ultralytics settings only; `settings.yaml`, `temp\`, and `torchinductor\` are `[MISSING]` |
| **`registration/`** | `AI_Human_Recognition_System\registration\` | `register_employee.py`, `capture_face.py`, `face_recognition_test.py` |

---

## 3. Complete Recursive Tree Structure (`22` Folders, `64` Files)

Legend:
- `[HIGHLIGHT]` — Key architectural file or folder
- `[EMPTY]` — Folder containing zero files and zero subfolders
- `[DUPLICATE]` — Exact byte-for-byte SHA-256 duplicate of another file in the tree
- `[BACKUP]` — Backup file (none present)
- `[MISSING]` — Expected/referenced file or directory absent on disk

```text
amsalu/
├── AMSALU_GAP_ANALYSIS.md                                      (7,398 bytes)
├── AMSALU_STATUS_REPORT.md                                     (11,544 bytes)
├── PROJECT_ANALYSIS_AMSALU.md                                  (17,715 bytes)
├── PROJECT_STRUCTURE_AMSALU.md                                 (this generated inventory)
├── yolov8n.pt                                                  (6,549,796 bytes) [HIGHLIGHT] [DUPLICATE: sha256=f59b3d833e2f]
│
├── AI_Human_Recognition_System/                                [HIGHLIGHT]
│   ├── main.py                                                 (12,307 bytes) [HIGHLIGHT - ENTRY POINT]
│   ├── occupancy_tracker.py                                    (25,854 bytes) [HIGHLIGHT]
│   ├── test_occupancy_system.py                                (17,723 bytes)
│   ├── yolov8n.pt                                              (6,549,796 bytes) [HIGHLIGHT] [DUPLICATE: sha256=f59b3d833e2f]
│   │
│   ├── __pycache__/
│   │   ├── main.cpython-314.pyc                                (15,912 bytes)
│   │   └── occupancy_tracker.cpython-314.pyc                   (26,743 bytes)
│   │
│   ├── database/                                               [HIGHLIGHT]
│   │   ├── db_manager.py                                       (16,048 bytes) [HIGHLIGHT]
│   │   ├── system.db                                           [MISSING - falls back to root database/system.db]
│   │   ├── backup_manager.py                                   [MISSING]
│   │   └── __pycache__/
│   │       └── db_manager.cpython-314.pyc                      (22,222 bytes)
│   │
│   ├── face_database/                                          [HIGHLIGHT] [EMPTY]
│   ├── logs/                                                   [EMPTY]
│   ├── videos/                                                 [EMPTY]
│   │
│   ├── models/                                                 [HIGHLIGHT]
│   │   ├── face_trainer.yml                                    [MISSING - falls back to root models/face_trainer.yml]
│   │   ├── label_map.json                                      [MISSING]
│   │   └── recognition/
│   │       ├── employee_lookup.py                              (716 bytes)
│   │       ├── get_employee.py                                 (625 bytes)
│   │       ├── real_time_recognition.py                        (3,932 bytes) [LEGACY ENTRY POINT]
│   │       ├── test_face_detector.py                           (1,965 bytes)
│   │       ├── train_model.py                                  (1,947 bytes)
│   │       └── __pycache__/
│   │           ├── real_time_recognition.cpython-314.pyc       (4,041 bytes)
│   │           ├── test_face_detector.cpython-314.pyc          (2,444 bytes)
│   │           └── train_model.cpython-314.pyc                 (3,235 bytes)
│   │
│   ├── registration/                                           [HIGHLIGHT]
│   │   ├── capture_face.py                                     (2,070 bytes)
│   │   ├── face_recognition_test.py                            (1,695 bytes)
│   │   ├── register_employee.py                                (7,105 bytes)
│   │   └── __pycache__/
│   │       ├── capture_face.cpython-314.pyc                    (1,284 bytes)
│   │       ├── face_recognition_test.cpython-314.pyc           (2,174 bytes)
│   │       └── register_employee.cpython-314.pyc               (11,140 bytes)
│   │
│   └── reports/                                                [HIGHLIGHT]
│       ├── amsalu_runtime_validation.txt                       (5,408 bytes) [DUPLICATE: sha256=13feaa05b64f]
│       ├── attendance_report.py                                (935 bytes)
│       ├── database_write_fix_amsalu.txt                       (5,041 bytes) [DUPLICATE: sha256=3e6ad7461b9b]
│       ├── employee_registration_fix_amsalu.txt                (4,267 bytes) [DUPLICATE: sha256=9c2e03ce5494]
│       ├── occupancy_count_verification.txt                    (4,813 bytes) [DUPLICATE: sha256=28a4cfe98ab0]
│       ├── occupancy_report_gui.py                             (7,845 bytes)
│       ├── management_dashboard.py                             [MISSING]
│       ├── security_alerts_gui.py                              [MISSING]
│       └── __pycache__/
│           ├── attendance_report.cpython-314.pyc               (1,451 bytes)
│           └── occupancy_report_gui.cpython-314.pyc            (12,372 bytes)
│
├── config/                                                     [HIGHLIGHT]
│   ├── settings.yaml                                           [MISSING]
│   ├── temp/                                                   [MISSING]
│   ├── torchinductor/                                          [MISSING]
│   └── Ultralytics/
│       └── settings.json                                       (483 bytes)
│
├── database/                                                   [HIGHLIGHT]
│   ├── create_attendance_table.py                              (603 bytes)
│   ├── system.db                                               (49,152 bytes) [HIGHLIGHT - ACTIVE DB]
│   ├── view_employees.py                                       (532 bytes)
│   ├── backups/                                                [MISSING]
│   └── database/
│       └── view_attendance.py                                  (548 bytes)
│
├── face_database/                                              [HIGHLIGHT]
│   └── Emp001/
│       ├── face1.jpg                                           (58,351 bytes)
│       ├── face2.jpg                                           (58,701 bytes)
│       ├── face3.jpg                                           (58,601 bytes)
│       ├── face4.jpg                                           (58,383 bytes)
│       ├── face5.jpg                                           (57,509 bytes)
│       ├── face6.jpg                                           (57,528 bytes)
│       ├── face7.jpg                                           (57,467 bytes)
│       ├── face8.jpg                                           (58,248 bytes)
│       ├── face9.jpg                                           (58,359 bytes)
│       ├── face10.jpg                                          (59,030 bytes)
│       ├── face11.jpg                                          (57,093 bytes)
│       ├── face12.jpg                                          (57,214 bytes)
│       ├── face13.jpg                                          (57,124 bytes)
│       ├── face14.jpg                                          (56,868 bytes)
│       ├── face15.jpg                                          (57,020 bytes)
│       ├── face16.jpg                                          (57,118 bytes)
│       ├── face17.jpg                                          (57,053 bytes)
│       ├── face18.jpg                                          (57,605 bytes)
│       ├── face19.jpg                                          (57,650 bytes)
│       └── face20.jpg                                          (57,719 bytes)
│
├── models/                                                     [HIGHLIGHT]
│   ├── face_trainer.yml                                        (4,302,629 bytes) [HIGHLIGHT - ACTIVE MODEL]
│   └── label_map.json                                          [MISSING]
│
└── reports/                                                    [HIGHLIGHT]
    ├── amsalu_runtime_validation.txt                           (5,408 bytes) [DUPLICATE: sha256=13feaa05b64f]
    ├── database_write_fix_amsalu.txt                           (5,041 bytes) [DUPLICATE: sha256=3e6ad7461b9b]
    ├── employee_registration_fix_amsalu.txt                    (4,267 bytes) [DUPLICATE: sha256=9c2e03ce5494]
    ├── occupancy_count_verification.txt                        (4,813 bytes) [DUPLICATE: sha256=28a4cfe98ab0]
    └── pending_snapshots/                                      [MISSING]
```

---

## 4. Audit Findings Breakdown

### 4.1 Empty Folders (`3`)
1. `AI_Human_Recognition_System\face_database\` — empty (`face_database\Emp001\` at root holds the 20 face images)
2. `AI_Human_Recognition_System\logs\` — empty
3. `AI_Human_Recognition_System\videos\` — empty

### 4.2 Exact Duplicate Files (`5` Groups / `10` Files)
| Size (Bytes) | SHA-256 Prefix | Copy 1 | Copy 2 |
| :---: | :---: | :--- | :--- |
| `6,549,796` | `f59b3d833e2f` | `AI_Human_Recognition_System\yolov8n.pt` | `yolov8n.pt` |
| `5,408` | `13feaa05b64f` | `AI_Human_Recognition_System\reports\amsalu_runtime_validation.txt` | `reports\amsalu_runtime_validation.txt` |
| `5,041` | `3e6ad7461b9b` | `AI_Human_Recognition_System\reports\database_write_fix_amsalu.txt` | `reports\database_write_fix_amsalu.txt` |
| `4,813` | `28a4cfe98ab0` | `AI_Human_Recognition_System\reports\occupancy_count_verification.txt` | `reports\occupancy_count_verification.txt` |
| `4,267` | `9c2e03ce5494` | `AI_Human_Recognition_System\reports\employee_registration_fix_amsalu.txt` | `reports\employee_registration_fix_amsalu.txt` |

### 4.3 Backup Files (`0`)
- **None found** (`0` `.bak`, `.old`, `.orig`, `.tmp`, `_copy`, or `system_backup_*.db` files; `database\backups\` does not exist).

### 4.4 Missing Files & Expected Artifacts
- `AI_Human_Recognition_System\database\system.db` *(fallback `DEFAULT_DB_PATH` absent; active DB is root `database\system.db`)*
- `AI_Human_Recognition_System\models\face_trainer.yml` *(absent; falls back to root `models\face_trainer.yml`)*
- `AI_Human_Recognition_System\models\label_map.json` / `models\label_map.json` *(LBPH integer-label mapping file absent)*
- `AI_Human_Recognition_System\database\backup_manager.py` and `database\backups\` *(absent)*
- `config\settings.yaml`, `config\temp\`, `config\torchinductor\` *(absent)*
- `AI_Human_Recognition_System\reports\security_alerts_gui.py`, `AI_Human_Recognition_System\reports\management_dashboard.py`, `reports\pending_snapshots\` *(absent)*
- `AI_Human_Recognition_System\validate_live_camera.py` and `.venv\` *(absent in `amsalu`)*

---

## 5. Complete Flat Inventory (`22` Folders, `64` Files)

<details>
<summary>All 22 Folders</summary>

1. `AI_Human_Recognition_System`
2. `AI_Human_Recognition_System\__pycache__`
3. `AI_Human_Recognition_System\database`
4. `AI_Human_Recognition_System\database\__pycache__`
5. `AI_Human_Recognition_System\face_database` *(EMPTY)*
6. `AI_Human_Recognition_System\logs` *(EMPTY)*
7. `AI_Human_Recognition_System\models`
8. `AI_Human_Recognition_System\models\recognition`
9. `AI_Human_Recognition_System\models\recognition\__pycache__`
10. `AI_Human_Recognition_System\registration`
11. `AI_Human_Recognition_System\registration\__pycache__`
12. `AI_Human_Recognition_System\reports`
13. `AI_Human_Recognition_System\reports\__pycache__`
14. `AI_Human_Recognition_System\videos` *(EMPTY)*
15. `config`
16. `config\Ultralytics`
17. `database`
18. `database\database`
19. `face_database`
20. `face_database\Emp001`
21. `models`
22. `reports`

</details>

<details>
<summary>All 64 Files</summary>

1. `AMSALU_GAP_ANALYSIS.md` (`7,398` bytes)
2. `AMSALU_STATUS_REPORT.md` (`11,544` bytes)
3. `PROJECT_ANALYSIS_AMSALU.md` (`17,715` bytes)
4. `yolov8n.pt` (`6,549,796` bytes)
5. `AI_Human_Recognition_System\main.py` (`12,307` bytes)
6. `AI_Human_Recognition_System\occupancy_tracker.py` (`25,854` bytes)
7. `AI_Human_Recognition_System\test_occupancy_system.py` (`17,723` bytes)
8. `AI_Human_Recognition_System\yolov8n.pt` (`6,549,796` bytes)
9. `AI_Human_Recognition_System\__pycache__\main.cpython-314.pyc` (`15,912` bytes)
10. `AI_Human_Recognition_System\__pycache__\occupancy_tracker.cpython-314.pyc` (`26,743` bytes)
11. `AI_Human_Recognition_System\database\db_manager.py` (`16,048` bytes)
12. `AI_Human_Recognition_System\database\__pycache__\db_manager.cpython-314.pyc` (`22,222` bytes)
13. `AI_Human_Recognition_System\models\recognition\employee_lookup.py` (`716` bytes)
14. `AI_Human_Recognition_System\models\recognition\get_employee.py` (`625` bytes)
15. `AI_Human_Recognition_System\models\recognition\real_time_recognition.py` (`3,932` bytes)
16. `AI_Human_Recognition_System\models\recognition\test_face_detector.py` (`1,965` bytes)
17. `AI_Human_Recognition_System\models\recognition\train_model.py` (`1,947` bytes)
18. `AI_Human_Recognition_System\models\recognition\__pycache__\real_time_recognition.cpython-314.pyc` (`4,041` bytes)
19. `AI_Human_Recognition_System\models\recognition\__pycache__\test_face_detector.cpython-314.pyc` (`2,444` bytes)
20. `AI_Human_Recognition_System\models\recognition\__pycache__\train_model.cpython-314.pyc` (`3,235` bytes)
21. `AI_Human_Recognition_System\registration\capture_face.py` (`2,070` bytes)
22. `AI_Human_Recognition_System\registration\face_recognition_test.py` (`1,695` bytes)
23. `AI_Human_Recognition_System\registration\register_employee.py` (`7,105` bytes)
24. `AI_Human_Recognition_System\registration\__pycache__\capture_face.cpython-314.pyc` (`1,284` bytes)
25. `AI_Human_Recognition_System\registration\__pycache__\face_recognition_test.cpython-314.pyc` (`2,174` bytes)
26. `AI_Human_Recognition_System\registration\__pycache__\register_employee.cpython-314.pyc` (`11,140` bytes)
27. `AI_Human_Recognition_System\reports\amsalu_runtime_validation.txt` (`5,408` bytes)
28. `AI_Human_Recognition_System\reports\attendance_report.py` (`935` bytes)
29. `AI_Human_Recognition_System\reports\database_write_fix_amsalu.txt` (`5,041` bytes)
30. `AI_Human_Recognition_System\reports\employee_registration_fix_amsalu.txt` (`4,267` bytes)
31. `AI_Human_Recognition_System\reports\occupancy_count_verification.txt` (`4,813` bytes)
32. `AI_Human_Recognition_System\reports\occupancy_report_gui.py` (`7,845` bytes)
33. `AI_Human_Recognition_System\reports\__pycache__\attendance_report.cpython-314.pyc` (`1,451` bytes)
34. `AI_Human_Recognition_System\reports\__pycache__\occupancy_report_gui.cpython-314.pyc` (`12,372` bytes)
35. `config\Ultralytics\settings.json` (`483` bytes)
36. `database\create_attendance_table.py` (`603` bytes)
37. `database\system.db` (`49,152` bytes)
38. `database\view_employees.py` (`532` bytes)
39. `database\database\view_attendance.py` (`548` bytes)
40. `face_database\Emp001\face1.jpg` (`58,351` bytes)
41. `face_database\Emp001\face10.jpg` (`59,030` bytes)
42. `face_database\Emp001\face11.jpg` (`57,093` bytes)
43. `face_database\Emp001\face12.jpg` (`57,214` bytes)
44. `face_database\Emp001\face13.jpg` (`57,124` bytes)
45. `face_database\Emp001\face14.jpg` (`56,868` bytes)
46. `face_database\Emp001\face15.jpg` (`57,020` bytes)
47. `face_database\Emp001\face16.jpg` (`57,118` bytes)
48. `face_database\Emp001\face17.jpg` (`57,053` bytes)
49. `face_database\Emp001\face18.jpg` (`57,605` bytes)
50. `face_database\Emp001\face19.jpg` (`57,650` bytes)
51. `face_database\Emp001\face2.jpg` (`58,701` bytes)
52. `face_database\Emp001\face20.jpg` (`57,719` bytes)
53. `face_database\Emp001\face3.jpg` (`58,601` bytes)
54. `face_database\Emp001\face4.jpg` (`58,383` bytes)
55. `face_database\Emp001\face5.jpg` (`57,509` bytes)
56. `face_database\Emp001\face6.jpg` (`57,528` bytes)
57. `face_database\Emp001\face7.jpg` (`57,467` bytes)
58. `face_database\Emp001\face8.jpg` (`58,248` bytes)
59. `face_database\Emp001\face9.jpg` (`58,359` bytes)
60. `models\face_trainer.yml` (`4,302,629` bytes)
61. `reports\amsalu_runtime_validation.txt` (`5,408` bytes)
62. `reports\database_write_fix_amsalu.txt` (`5,041` bytes)
63. `reports\employee_registration_fix_amsalu.txt` (`4,267` bytes)
64. `reports\occupancy_count_verification.txt` (`4,813` bytes)

</details>
