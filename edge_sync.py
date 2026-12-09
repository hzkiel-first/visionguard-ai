"""
Local Edge AI -> Cloud Dashboard Sync Client (VisionGuard AI)
=============================================================
Runs alongside local main.py / YOLOv8 camera processing and pushes today's
attendance, occupancy events, daily summary, and security alerts to the
cloud-hosted Flask dashboard (/api/edge/sync) over HTTPS.

Usage:
    set CLOUD_APP_URL=https://visionguard-ai-dashboard.onrender.com
    set EDGE_API_KEY=<your-edge-api-key>
    python edge_sync.py --once
    python edge_sync.py --interval 15
"""

import argparse
from datetime import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.request

APP_DIR = os.path.dirname(os.path.abspath(__file__))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

from database.db_manager import DatabaseManager


def build_sync_payload(db, date_str=None, event_limit=50, alert_limit=25):
    """Collect today's attendance, occupancy summary, recent events, and active alerts."""
    target_date = date_str or datetime.now().strftime("%Y-%m-%d")
    summary = db.get_daily_summary(date_str=target_date)
    events = db.get_recent_events(limit=event_limit, date_str=target_date)
    alerts = db.get_security_alerts(status="ACTIVE", date_str=target_date, limit=alert_limit)

    with db.get_connection() as conn:
        att_rows = [
            dict(r)
            for r in conn.execute(
                "SELECT employee_id, date, time FROM attendance WHERE date = ? ORDER BY id ASC",
                (target_date,),
            ).fetchall()
        ]

    return {
        "daily_summary": summary,
        "attendance": att_rows,
        "occupancy_events": list(reversed(events)),
        "security_alerts": list(reversed(alerts)),
    }


def push_sync_payload(cloud_url, api_key, payload, timeout=15):
    """POST JSON payload to <cloud_url>/api/edge/sync using stdlib urllib."""
    endpoint = cloud_url.rstrip("/") + "/api/edge/sync"
    body = json.dumps(payload, default=str).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-Edge-Api-Key": api_key,
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    parser = argparse.ArgumentParser(description="Sync local VisionGuard AI events to cloud dashboard.")
    parser.add_argument("--cloud-url", default=os.environ.get("CLOUD_APP_URL", ""), help="Cloud base URL")
    parser.add_argument("--api-key", default=os.environ.get("EDGE_API_KEY", ""), help="Shared EDGE_API_KEY")
    parser.add_argument("--interval", type=int, default=15, help="Polling interval in seconds")
    parser.add_argument("--once", action="store_true", help="Run a single sync cycle and exit")
    args = parser.parse_args()

    if not args.cloud_url or not args.api_key:
        print("Error: --cloud-url (or CLOUD_APP_URL) and --api-key (or EDGE_API_KEY) are required.")
        sys.exit(1)

    db = DatabaseManager()
    print(f"Edge Sync initialized (source={db.backend_name}, target={args.cloud_url})")

    while True:
        try:
            payload = build_sync_payload(db)
            resp = push_sync_payload(args.cloud_url, args.api_key, payload)
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Synced -> {resp.get('synced')}")
        except urllib.error.HTTPError as exc:
            print(f"[ERROR] HTTP {exc.code}: {exc.read().decode('utf-8', errors='ignore')}")
        except Exception as exc:
            print(f"[ERROR] Sync failed: {exc}")

        if args.once:
            break
        time.sleep(max(3, args.interval))


if __name__ == "__main__":
    main()
