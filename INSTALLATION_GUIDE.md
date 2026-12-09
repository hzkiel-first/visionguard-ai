# Installation Guide — AI Human Recognition System (`amsalu`)

**Active Project Root**: `C:\Users\HP\Desktop\Amsalu\AI_Human_Recognition_System`

---

## 1. Prerequisites
- **Operating System**: Windows 10 / 11 (64-bit)
- **Python**: Python 3.12+ (Verified on Python 3.14.0)
- **Required Python Packages**:
  - `opencv-contrib-python` (provides `cv2.face.LBPHFaceRecognizer_create`)
  - `ultralytics` (YOLOv8 + ByteTrack)
  - `torch`, `torchvision`
  - `pillow`, `numpy`, `pyyaml`, `psutil`
- **Hardware**: Webcam or IP/RTSP stream (falls back automatically to `SimulatedCamera` when no hardware camera is attached).

## 2. Directory Layout
```text
C:\Users\HP\Desktop\Amsalu\AI_Human_Recognition_System\
├── main.py                          # Main Tkinter Dashboard
├── occupancy_tracker.py             # YOLOv8 + ByteTrack + LBPH + Crossing Engine
├── validate_live_camera.py          # Live Camera & Performance Validation
├── yolov8n.pt                       # YOLOv8n Weights
├── run_production.ps1               # Production Launcher Script
├── config\
│   ├── settings.yaml                # Production Configuration
│   ├── temp\                        # Local TEMP/TMP runtime isolation
│   └── torchinductor\               # Local Torch Inductor cache directory
├── database\
│   ├── db_manager.py                # SQLite WAL DatabaseManager
│   ├── backup_manager.py            # Backup, Verification & Restore Manager
│   ├── system.db                    # Production SQLite Database (WAL mode)
│   └── backups\                     # Verified Automated Database Backups
├── face_database\                   # Enrolled Employee Face Datasets
├── models\
│   ├── face_trainer.yml             # Trained LBPH Face Model
│   ├── label_map.json               # Dynamic Label-to-Employee-ID Mapping
│   └── recognition\
│       └── train_model.py           # LBPH Model & label_map.json Trainer
├── registration\
│   ├── register_employee.py         # Auto-ID Employee Registration GUI
│   └── capture_face.py              # Webcam Face Capture Tool
└── reports\
    ├── attendance_report.py         # Attendance Analytics & CSV Export
    ├── occupancy_report_gui.py      # Occupancy & Recognition Event Viewer
    ├── security_alerts_gui.py       # Security Alerts & Pending Snapshots GUI
    ├── management_dashboard.py      # Executive Management KPI Dashboard
    └── pending_snapshots\           # Pending Visitor Snapshots
```

## 3. Initial Setup & Verification
1. Open PowerShell and navigate to `C:\Users\HP\Desktop\Amsalu\AI_Human_Recognition_System`.
2. Run pre-flight validation via the production launcher:
   ```powershell
   .\run_production.ps1 -ValidateOnly
   ```
3. Launch the production system:
   ```powershell
   .\run_production.ps1
   ```
