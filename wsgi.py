"""
Production WSGI Entrypoint
==========================
Serves the hardened Flask application using Waitress (on Windows/Linux)
or exposes `application` for external WSGI servers.
"""

import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app import app as application  # noqa: E402


def main():
    host = os.environ.get("FLASK_HOST", "0.0.0.0")
    port = int(os.environ.get("PORT") or os.environ.get("FLASK_PORT") or "5000")
    threads = int(os.environ.get("WSGI_THREADS", "8"))

    try:
        from waitress import serve

        print(f"Serving VisionGuard AI (Waitress WSGI) on http://{host}:{port} (threads={threads})")
        serve(application, host=host, port=port, threads=threads)
    except ImportError:
        print(f"Waitress not installed; falling back to Flask threaded server on http://{host}:{port}")
        application.run(host=host, port=port, debug=False, threaded=True)


if __name__ == "__main__":
    main()
