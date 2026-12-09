# Free Cloud Deployment Guide — VisionGuard AI (`AI_Human_Recognition_System`)

## 1. Free Cloud Hosting Evaluation

Six free/low-cost cloud platforms were evaluated for hosting **VisionGuard AI** (Flask + Waitress + PostgreSQL + Login + Dashboard + Attendance + Occupancy + Security Alerts) at **$0/month** for a final-year university project demonstration:

| Platform | Compute Free Tier | Managed PostgreSQL Free Tier | Credit Card Required? | Waitress & Custom WSGI | Verdict |
| :--- | :--- | :--- | :---: | :---: | :--- |
| **Render (Selected)** | **512 MB RAM, 0.1 vCPU, 750 hrs/mo** (sleeps after 15 min idle) | **Yes** — 1 GB storage, 256 MB RAM, 100 conns (30-day lifespan) | **No** | **Yes** (`python wsgi.py` via `render.yaml`) | **BEST CHOICE ($0/mo, no card, native Blueprint)** |
| **Railway** | $5/mo recurring credit, max 0.5 GB RAM / 1 vCPU, sleeps after 5–10 min | Shares the $5/mo credit pool | No | Yes (`Procfile` / `Dockerfile`) | Good fallback, but Web + Postgres can exhaust $5 credit if kept busy |
| **Koyeb** | 512 MB RAM, 0.1 vCPU, 2 GB NVMe (sleeps after 1 hr idle) | Yes (1 GB storage, 5 active compute hrs/mo, sleeps after 5 min) | **Yes** (often holds ~$29 pre-auth) | Yes (`Dockerfile`) | Blocked for cardless student demos |
| **Fly.io** | $5/mo credit *only after adding card* (without card: $1 / 7-day trial), 256 MB RAM VMs | Separate billable Postgres cluster | **Yes** | Yes (`Dockerfile`) | 256 MB RAM is tight; requires credit card |
| **PythonAnywhere** | 100 CPU sec/day, 512 MiB disk, expires after 1 mo inactivity | **No** (MySQL/SQLite only) | No | **No** (uses built-in uWSGI only, outbound whitelist) | Unsuitable for Waitress + PostgreSQL |
| **Hugging Face Spaces** | Free tier limited to Static HTML & ZeroGPU Gradio; CPU Docker Spaces require paid PRO ($9/mo) | **No** | N/A | Paid PRO required for custom Docker | Unsuitable for free Flask + Postgres backend |

### Selected Platform: **Render (Free Tier)**
- **Expected Public URL Format**: `https://<your-service-name>.onrender.com` (e.g., `https://visionguard-ai-dashboard.onrender.com`)
- **Monthly Cost**: **$0.00 / month** (no credit card required)
- **Why Hybrid Edge-AI + Cloud Dashboard?**
  - YOLOv8n + PyTorch + OpenCV consumes ~456 MB RSS alone, which causes Out-Of-Memory (OOM) crashes on 512 MB free-tier containers and cannot access a physical USB webcam from the cloud.
  - Running with `CLOUD_DASHBOARD_ONLY=1` and `requirements-cloud.txt` excludes `torch`/`ultralytics` from the cloud container (~70–110 MB RAM), while your local laptop runs YOLOv8n + camera inference and syncs live data to the cloud!

---

## 2. Step-by-Step Deployment on Render (Free Tier)

### Step 1: Push Project to GitHub
Initialize a Git repository inside `AI_Human_Recognition_System/` (making sure `.gitignore` excludes `.env`, `database/system.db`, `logs/`, and `config/.flask_secret`) and push to your GitHub account:
```powershell
cd C:\Users\HP\Desktop\Amsalu\AI_Human_Recognition_System
git init
git add .
git commit -m "Prepare VisionGuard AI for Render free cloud deployment"
git branch -M main
git remote add origin https://github.com/<your-username>/visionguard-ai.git
git push -u origin main
```
> Note: `render.yaml` can live at the repository root when `AI_Human_Recognition_System` is the repo root. If you push the parent folder (`Amsalu/`), move `render.yaml` to the repo root or set Render's **Root Directory** to `AI_Human_Recognition_System`.

### Step 2: Deploy via Render Blueprint (`render.yaml`)
1. Sign up / log in at [https://dashboard.render.com](https://dashboard.render.com) (using GitHub OAuth — no credit card needed).
2. Click **New +** -> **Blueprint**.
3. Select your `visionguard-ai` GitHub repository.
4. Render automatically reads `render.yaml` and provisions:
   - **`visionguard-db`**: Free PostgreSQL database (`visionguard`).
   - **`visionguard-ai-dashboard`**: Free Python web service running `python wsgi.py` (Waitress WSGI, 8 threads) with:
     - `CLOUD_DASHBOARD_ONLY=1`
     - `FORCE_HTTPS=1`
     - `SESSION_COOKIE_SECURE=1`
     - `FLASK_SECRET_KEY` (auto-generated)
     - `EDGE_API_KEY` (auto-generated)
     - `DATABASE_URL` (auto-linked from `visionguard-db`)
     - `healthCheckPath: /health`
5. Click **Apply** and wait ~2 minutes for the build and health check to turn **Live**.

### Step 3: Migrate Existing Local SQLite Data to Render PostgreSQL (Optional)
If you want your existing employees, attendance, security alerts, and user accounts from `database/system.db` on the cloud:
1. In Render Dashboard -> **`visionguard-db`** -> **Connect** -> copy the **External Database URL**.
2. Run locally (with `psycopg2-binary` installed):
   ```powershell
   python database/migrate_sqlite_to_postgres.py --database-url "<RENDER_EXTERNAL_DATABASE_URL>"
   ```
   *(If you skip this step, visit `https://<your-app>.onrender.com/setup` on first boot to create the initial Administrator account.)*

### Step 4: Connect Local Edge AI (YOLOv8 + Webcam) to the Cloud Dashboard
Choose **Option A (Recommended — HTTPS works through university Wi-Fi firewalls)** or **Option B (Direct PostgreSQL)**:

- **Option A — Edge Sync API (`edge_sync.py`)**:
  1. Copy `EDGE_API_KEY` from Render Dashboard -> `visionguard-ai-dashboard` -> **Environment**.
  2. Run your local YOLOv8 system (`python main.py`) as usual on your laptop.
  3. In a second terminal on the same laptop, run:
     ```powershell
     set CLOUD_APP_URL=https://<your-service-name>.onrender.com
     set EDGE_API_KEY=<your-render-edge-api-key>
     python edge_sync.py --interval 15
     ```
- **Option B — Direct External PostgreSQL**:
  - Set `DATABASE_URL=<RENDER_EXTERNAL_DATABASE_URL>` locally before starting `python main.py` so local YOLOv8 writes directly into the cloud PostgreSQL database.

---

## 3. Free Tier Limitations & Recommended Upgrade Path

### Free Tier Limitations (Render)
1. **Sleep on Inactivity**: Web service spins down after **15 minutes** with no HTTP requests; the next request experiences a **10–50 second cold start** (visit the URL 1 minute before your demo presentation).
2. **Compute Cap**: **512 MB RAM** and **0.1 vCPU**, **750 free instance hours/month**, **5 GB outbound bandwidth/month**.
3. **Ephemeral Disk**: Local container files (uploaded face photos, temporary logs) reset on redeploy/restart; all relational data persists in PostgreSQL.
4. **30-Day Free PostgreSQL Expiry**: Render's free PostgreSQL database expires **30 days after creation** (with a 14-day grace period to upgrade or export).

### Recommended Upgrade Path
- **Free Long-Term Database Extension ($0/mo)**: Point `DATABASE_URL` to a forever-free external PostgreSQL provider such as **Neon** or **Supabase** if your project demo window exceeds 30 days.
- **Zero Cold-Start Demo Tier ($14/mo)**: Upgrade Render Web Service to **Starter ($7/mo)** + Render Postgres **Basic-256MB ($7/mo)** for 24/7 always-on uptime with no 30-day expiry.
- **Full Cloud YOLOv8 Tier ($0 w/ Student Credit or $12–$25/mo)**: Deploy `Dockerfile` / `docker-compose.yml` onto a **2 GB RAM VM** (DigitalOcean $200 GitHub Student Pack credit or Azure for Students $100 credit) if you ever want cloud-side RTSP YOLOv8 inference.
