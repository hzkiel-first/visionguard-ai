# Cloud Deployment Guide — VisionGuard AI (`AI_Human_Recognition_System`)

## 1. Recommended Cloud Provider & Stack
- **Selected Provider**: **DigitalOcean Droplet** (`Basic Regular / 2 GB RAM / 1 vCPU / 50 GB NVMe SSD` — **$12/month** flat; or **$0/mo** using GitHub Student Developer Pack **$200** credit).
- **Zero-Cost Student Alternative**: **Microsoft Azure** (`B1ms`, 2 GB RAM, covered by Azure for Students $100 credit).
- **Database**: **PostgreSQL 16** (`db` container in `docker-compose.yml` or Managed PostgreSQL) via `DATABASE_URL`.
- **Reverse Proxy & TLS**: **Nginx** + **Let's Encrypt (Certbot)** on ports `80` / `443`.
- **App Server**: **Gunicorn (`gthread`, 1 worker × 8 threads)** inside `Dockerfile`.

> **Why 1 worker × 8 threads?** PyTorch + YOLOv8n + LBPH use ~450 MB RAM per process. A single multi-threaded worker shares one loaded AI model across concurrent users comfortably within 2 GB RAM while avoiding multi-worker memory duplication.

---

## 2. Step-by-Step Deployment (DigitalOcean / Any Ubuntu 24.04 Cloud VM)

### Step 1: Provision VM & DNS
1. Create an **Ubuntu 24.04 LTS** Droplet (`2 GB RAM / 1 vCPU / 50 GB SSD`, `$12/month`).
2. Open Firewall / Security Group ports: `22` (SSH), `80` (HTTP), `443` (HTTPS).
3. Point your domain's **A Record** (`visionguard.example.com`) to the Droplet's public IPv4 address.

### Step 2: Install Docker & Docker Compose
```bash
sudo apt-get update && sudo apt-get install -y ca-certificates curl git
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
```
*(Log out and back in so group permissions apply.)*

### Step 3: Clone Project & Configure `.env`
```bash
git clone <your-repo-url> /opt/visionguard
cd /opt/visionguard/AI_Human_Recognition_System
cp .env.example .env
python3 -c "import secrets; print(secrets.token_hex(32))"
```
Edit `.env` (`nano .env`) and set:
- `FLASK_SECRET_KEY` (the 64-char random hex string)
- `POSTGRES_PASSWORD` (strong password, matching `DATABASE_URL`)
- `DOMAIN_NAME` and `CERTBOT_EMAIL`
- `CAMERA_SOURCE` (an `rtsp://...` IP camera stream URL if connecting a remote camera, or `0` for `SimulatedCamera` + remote browser webcam `/api/recognition/analyze-frame`)

### Step 4: Issue Let's Encrypt HTTPS Certificate
1. Update `visionguard.example.com` in `nginx.conf` to your domain.
2. Temporarily allow HTTP challenge before TLS certs exist, or run Certbot standalone before starting `nginx`:
```bash
sudo apt-get install -y certbot
sudo certbot certonly --standalone -d visionguard.example.com --email you@example.com --agree-tos --non-interactive
sudo mkdir -p certbot/conf
sudo cp -rL /etc/letsencrypt/* certbot/conf/
```

### Step 5: Build & Start the Production Stack
```bash
docker compose up -d --build
docker compose ps
docker compose logs -f web
```
Verify `/health`:
```bash
curl -fsS https://visionguard.example.com/health
```

### Step 6: Initial Administrator Provisioning
1. Open `https://visionguard.example.com` in your browser.
2. You will be redirected to `/setup` to create the initial **Administrator** account (no hardcoded default password).
3. Create **Security Officer** and **Viewer** accounts in `/system-health` (each forces password change on first login).

---

## 3. Backups, Logging & Monitoring
- **Automated Backups**: `BackupScheduler` runs `pg_dump` (or JSON snapshot fallback) into `/app/database/backups` (persisted on host `./database/backups`).
- **Certificate Auto-Renewal**: Schedule `certbot renew` + `docker compose restart nginx` via monthly cron.
- **Logs**: Container stdout/stderr (`docker compose logs -f`) and rotating file logs in `./logs/app.log`.
