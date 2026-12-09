# Free Cloud Deployment Checklist — VisionGuard AI

## 1. Repository & Configuration Readiness (Pre-Push)
- [x] `wsgi.py` configured to serve Flask via **Waitress** on `0.0.0.0:$PORT`.
- [x] `Procfile` created (`web: python wsgi.py`).
- [x] `render.yaml` created for Render Free Web Service + Free PostgreSQL (`visionguard-db`).
- [x] `requirements-cloud.txt` created (lightweight cloud dependencies, no PyTorch/YOLOv8 OOM bloat).
- [x] `requirements.txt` verified for full local AI + web execution.
- [x] `Dockerfile` & `.dockerignore` updated for Waitress, `CLOUD_DASHBOARD_ONLY=1`, and `$PORT`.
- [x] `.env.example` & `.gitignore` updated so secrets and local `.db`/`.log` files are excluded from Git.
- [x] `database/migrate_sqlite_to_postgres.py` created and dry-run verified (`258` total rows across 8 tables).
- [x] `edge_sync.py` & `/api/edge/sync` created for local YOLOv8 -> cloud HTTPS synchronization.

## 2. Local Verification (Completed Before Cloud Push)
- [x] `/health` returns `200 OK` with `cloud_dashboard_only: true` and `database: true`.
- [x] `/` redirects cleanly to `/login` (or `/setup` when empty DB).
- [x] `/login` authenticates Administrator and redirects to `/dashboard`.
- [x] `/dashboard`, `/employees`, `/attendance`, `/attendance/export/excel`, `/occupancy`, `/security-alerts`, `/system-health` all return `200 OK`.
- [x] `/video_feed` emits lightweight cloud standby JPEG stream without loading YOLOv8.
- [x] `/api/edge/sync` rejects unauthorized requests (`401`) and accepts valid `X-Edge-Api-Key` (`200`).

## 3. User Actions Required to Go Live on Render (Free Tier)
- [ ] Create a GitHub repository and push `AI_Human_Recognition_System/` (`git init`, `git add .`, `git commit`, `git push`).
- [ ] Sign in to [https://dashboard.render.com](https://dashboard.render.com) with GitHub (no credit card required).
- [ ] Click **New + -> Blueprint**, select your repo, and click **Apply** (`render.yaml` creates `visionguard-ai-dashboard` + `visionguard-db`).
- [ ] Wait for Render status to show **Live** at `https://<your-service-name>.onrender.com`.
- [ ] *(Optional)* Migrate local `database/system.db` data using Render's **External Database URL**:
  ```powershell
  python database/migrate_sqlite_to_postgres.py --database-url "<EXTERNAL_DATABASE_URL>"
  ```
- [ ] Verify live cloud URL in browser: `/health`, `/setup` (or `/login`), `/dashboard`, `/attendance`, `/security-alerts`, `/system-health`.
- [ ] *(During live demo)* Run `python main.py` + `python edge_sync.py --interval 15` on your local laptop so real-time camera detections sync to the cloud dashboard.
- [ ] Wake the Render service 1–2 minutes before your university presentation to avoid the 15-minute idle cold start.
