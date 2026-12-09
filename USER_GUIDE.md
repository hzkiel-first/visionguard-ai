# User Guide — AI Human Recognition System (`amsalu`)

---

## 1. Main Monitoring Dashboard (`main.py`)
When launched via `.\run_production.ps1`, the main window displays:
- **6 Live Metric Cards**: `CURRENT OCCUPANCY`, `KNOWN PERSONS`, `UNKNOWN PERSONS`, `TOTAL ENTRIES`, `TOTAL EXITS`, and `PEAK OCCUPANCY`.
- **Live Detection Feed**: Shows YOLOv8 + ByteTrack bounding boxes, Entry (green) and Exit (red) boundary lines, track IDs, and HUD metrics.
- **Latest Event Panel**: Displays the most recent boundary crossing, employee ID/name, event status, and timestamp.

## 2. Registering Employees & Enrolling Faces
1. Click **Register Staff**.
2. Notice **Employee ID** is automatically generated and read-only (e.g., `Emp001`, `Emp002`).
3. Enter **Full Name** (required), **Department**, and **Position**.
4. Click **Save Employee** (saves record and creates `face_database/<ID>`) or **Save & Capture Face** to launch webcam capture.
5. Click **Train Face Model** after capturing photos to update `models/face_trainer.yml` and `models/label_map.json`.

## 3. Viewing Reports & Exporting CSV
- **Attendance Analytics**: Filter by Date, Search, Employee Name, Employee ID, Department, or Status (`ALL`, `ON TIME`, `LATE`, `ABSENT`). Click **View Absent Staff** for absenteeism reports or **Export CSV** to save.
- **Occupancy Log**: Filter occupancy & recognition events by Date, Search, Event Type (`ENTRY`/`EXIT`), and Recognition (`KNOWN`/`UNKNOWN`).
- **Security Alerts**: View active/acknowledged/dismissed alerts and pending unknown visitor snapshots; use **Acknowledge Selected** or **Dismiss Selected**.
- **Management KPI**: View executive KPIs and department attendance breakdown; export via **Export KPI CSV**.
