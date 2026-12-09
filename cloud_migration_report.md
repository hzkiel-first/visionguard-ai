# Cloud Migration & Architecture Report — VisionGuard AI

## 1. Executive Summary
This report evaluates six cloud platforms for hosting **VisionGuard AI (`AI_Human_Recognition_System`)** and documents the engineering upgrades completed to migrate the application from single-host localhost/LAN deployment to production cloud readiness.

---

## 2. Cloud Platform Evaluation (Final-Year Project Criteria)

| Provider | Recommended Instance / Tier | RAM / CPU | Estimated Monthly Cost | Flask + OpenCV + YOLOv8 Support | Student / Free Credit | Verdict |
| :--- | :--- | :---: | :---: | :--- | :--- | :--- |
| **DigitalOcean** | Basic Droplet (Docker Compose) | **2 GB / 1 vCPU** | **$12 / mo** *(or $0 w/ Student Pack)* | Full root Linux + CPU PyTorch + PostgreSQL + Nginx | $200 GitHub Student Pack credit | **RECOMMENDED (Best Overall)** |
| **Microsoft Azure** | `B1ms` VM (Ubuntu 24.04 + Docker) | 2 GB / 2 vCPU | ~$15 / mo *(**$0** w/ Student Credit)* | Full VM support for OpenCV, YOLOv8 & Postgres | $100 Azure for Students (no card) | **Best $0 Student Option** |
| **Google Cloud (GCP)** | `e2-small` Compute Engine | 2 GB / 2 vCPU | ~$14.60 / mo *(~$0 w/ Trial)* | Full VM support; 30 GB standard disk | $300 / 90-day trial | Strong Alternative |
| **AWS EC2** | `t3.small` (or `t3.micro` + 2 GB swap) | 2 GB / 2 vCPU | ~$18 / mo *(`t3.micro` 12-mo free tier)* | Full VM support; `t3.micro` 1 GB RAM risks OOM | 12-mo `t3.micro` free tier | Good if using `t3.small` |
| **Railway** | Hobby Plan + Usage + Postgres | 1–2 GB Dynamic | ~$12–$20 / mo | Supports Docker + Postgres; persistent volume needed | $5 trial credit | Easy Git push, variable cost |
| **Render** | Standard Web Service + Postgres | 2 GB (Standard) | $25 / mo (+ $7/mo DB = $32) | Free/Starter (512 MB RAM) **OOM crashes** Torch/YOLO | Free tier insufficient (512 MB) | Too expensive for 2 GB RAM |

### Selected Platform: **DigitalOcean Droplet (2 GB RAM / 1 vCPU / 50 GB SSD)**
- **Why**: At **$12/month** flat (or **$0/month** with the GitHub Student Developer Pack's $200 credit), a 2 GB RAM Ubuntu Droplet runs **Docker Compose** (`web` + `postgres` + `nginx`) cleanly without PaaS 512 MB memory limits, provides persistent NVMe storage for `face_database/`, `models/`, and backups, and terminates HTTPS cleanly via Let's Encrypt.

---

## 3. Resource & Capacity Estimates

| Resource | Specification | Rationale |
| :--- | :--- | :--- |
| **CPU** | 1–2 vCPUs (x86_64 AVX2) | Handles Gunicorn `1 worker × 8 threads`, YOLOv8n inference, LBPH (~51 ms/face), and PostgreSQL. |
| **RAM** | **2 GB minimum** (4 GB recommended for heavy video load) | Observed baseline RSS: `271 MB`; loaded YOLOv8n + LBPH + OpenCV RSS: `456 MB`; PostgreSQL 16 + Nginx + OS: `~350 MB` -> **~850 MB total** with >1.1 GB headroom. |
| **Storage** | **25–50 GB SSD** | OS + Docker images (~4.5 GB), PyTorch/YOLOv8/OpenCV layers (~2.5 GB), `face_database/`, snapshots, logs, and rolling backups. |
| **Concurrent Users** | **15–25 concurrent web users** (1–2 active `/video_feed` MJPEG streams on 1–2 vCPUs) | Static/dashboard/attendance routes are lightweight; MJPEG streaming is CPU-bound per active video stream. |
| **Monthly Cost** | **$12.00 / month** (DigitalOcean 2 GB Droplet) | **$0 / month** when funded by GitHub Student Pack ($200) or Azure for Students ($100). |

---

## 4. Production Deployment Architecture

![Production Cloud Deployment Architecture](docs/cloud_architecture.png)

```mermaid
flowchart LR
    C["Remote Browsers (PC / Android / Tablet)"] -->|"HTTPS :443 (TLS 1.2/1.3)"| N["Nginx Reverse Proxy"]
    CAM["IP / RTSP Camera or Browser Cam"] -->|"RTSP / POST /api/recognition/analyze-frame"| W
    N -->|"HTTP :5000 (proxy_buffering off for /video_feed)"| W["Gunicorn WSGI (1 worker × 8 threads)\nFlask + YOLOv8n + ByteTrack + LBPH + Anti-Spoofing"]
    W -->|"SQL (TCP 5432)"| PG["PostgreSQL 16 (pg_data)"]
    W -->|"Persistent Volumes"| VOL["face_database / models / backups / logs"]
```

---

## 5. SQLite-to-PostgreSQL & Cloud Hardening Summary
1. **Dual-Backend `DatabaseManager` ([database/db_manager.py](database/db_manager.py))**:
   - Automatically switches to **PostgreSQL** (`psycopg2`) when `DATABASE_URL=postgresql://...` is set, translating `?` placeholders, `SERIAL PRIMARY KEY`, `TIMESTAMP`, `RETURNING id`, and `information_schema.columns` transparently while keeping **SQLite WAL** for local development.
2. **Cloud Backup Support ([database/backup_manager.py](database/backup_manager.py))**:
   - `BackupScheduler` runs `pg_dump` (with logical JSON export fallback) in PostgreSQL mode and `sqlite3.Connection.backup()` in SQLite mode.
3. **Reverse Proxy & HTTPS Readiness ([app.py](app.py), [nginx.conf](nginx.conf))**:
   - Added `ProxyFix` (`x_for=1, x_proto=1, x_host=1`), configurable `SESSION_COOKIE_SECURE`, structured stdout + rotating `logs/app.log`, and `proxy_buffering off` for `/video_feed`.
4. **Cloud Camera Strategy**:
   - Supports `CAMERA_SOURCE=rtsp://...` for IP cameras, `SimulatedCamera` failover when no USB camera exists on the cloud VM, and `POST /api/recognition/analyze-frame` for remote HTTPS browser webcams.
