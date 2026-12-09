# Cloud Deployment Checklist — VisionGuard AI

## 1. Pre-Deployment Preparation
- [ ] Push repository to GitHub/GitLab (excluding `.env`, `config/.flask_secret`, `logs/`, and `database/*.db`).
- [ ] Verify `yolov8n.pt`, `models/face_trainer.yml`, and `models/label_map.json` are present or mounted on persistent storage.
- [ ] Provision Ubuntu 24.04 VM (`2 GB RAM / 1 vCPU / 50 GB SSD`, e.g., DigitalOcean `$12/mo` Droplet).
- [ ] Configure DNS **A Record** pointing your domain (e.g., `visionguard.example.com`) to the VM's public IPv4.
- [ ] Open cloud firewall ports **22 (SSH)**, **80 (HTTP)**, and **443 (HTTPS)**; keep **5432 (PostgreSQL)** closed externally.

## 2. Secrets & Environment Configuration
- [ ] Copy `.env.example` to `.env`.
- [ ] Generate a unique 64-char `FLASK_SECRET_KEY` (`python3 -c "import secrets; print(secrets.token_hex(32))"`).
- [ ] Set a strong `POSTGRES_PASSWORD` and matching `DATABASE_URL`.
- [ ] Set `FORCE_HTTPS=1` and `SESSION_COOKIE_SECURE=1`.
- [ ] Update `visionguard.example.com` in `nginx.conf` to your real domain name.

## 3. TLS / HTTPS & Container Startup
- [ ] Obtain Let's Encrypt certificate via `certbot certonly --standalone -d <domain>` and copy into `certbot/conf/`.
- [ ] Run `docker compose up -d --build`.
- [ ] Verify all 3 containers are healthy: `docker compose ps` (`visionguard_postgres`, `visionguard_web`, `visionguard_nginx`).
- [ ] Verify health probe: `curl -fsS https://<domain>/health` returns `"status":"ok"` and `"db_backend":"PostgreSQL"`.

## 4. Initial Access & Security Verification
- [ ] Open `https://<domain>` -> verify automatic redirect to `/setup` and create initial **Administrator** account.
- [ ] Create **Security Officer** and **Viewer** accounts in `/system-health` -> verify forced `/change-password` on first login.
- [ ] Verify **Dashboard**, **Employees**, **Recognition** (`/video_feed`), **Attendance** (`.xlsx` export), **Occupancy**, **Security Alerts**, and **System Health**.
- [ ] Trigger **Backup Now** in `/system-health` and confirm backup file appears in `./database/backups`.
- [ ] Schedule monthly `certbot renew` cron job to reload Nginx automatically.
