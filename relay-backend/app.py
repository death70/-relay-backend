"""
Relay Backend — tracks installs/active users for the Relay desktop app,
and provides a remote kill switch.

Deploy this separately from the desktop app (e.g. on Render, Railway, or
Fly.io free tier). The desktop app pings this on startup.
"""

import os
import sqlite3
import time
from datetime import datetime, timedelta

from flask import Flask, jsonify, request

app = Flask(__name__)

DB_PATH = os.environ.get("DB_PATH", "relay.db")
# Set this to something long/random and keep it secret — it protects the
# admin endpoints that let you see stats or flip the kill switch.
ADMIN_SECRET = os.environ.get("ADMIN_SECRET", "change-me-before-deploying")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS installs (
            install_id TEXT PRIMARY KEY,
            first_seen TEXT,
            last_seen TEXT,
            ping_count INTEGER DEFAULT 0,
            app_version TEXT
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
        """
    )
    # kill switch defaults to "on" (app allowed to run)
    conn.execute(
        "INSERT OR IGNORE INTO settings (key, value) VALUES ('enabled', 'true')"
    )
    conn.commit()
    conn.close()


def require_admin(req):
    return req.headers.get("X-Admin-Secret") == ADMIN_SECRET


# ---------------------------------------------------------------------------
# Public endpoints — called by the desktop app
# ---------------------------------------------------------------------------
@app.route("/api/ping", methods=["POST"])
def ping():
    """Called once when the app starts. Registers/updates this install."""
    data = request.get_json(force=True) or {}
    install_id = data.get("install_id")
    version = data.get("version", "unknown")
    if not install_id:
        return jsonify(error="install_id required"), 400

    now = datetime.utcnow().isoformat()
    conn = get_db()
    row = conn.execute(
        "SELECT install_id FROM installs WHERE install_id = ?", (install_id,)
    ).fetchone()
    if row:
        conn.execute(
            "UPDATE installs SET last_seen = ?, ping_count = ping_count + 1, "
            "app_version = ? WHERE install_id = ?",
            (now, version, install_id),
        )
    else:
        conn.execute(
            "INSERT INTO installs (install_id, first_seen, last_seen, "
            "ping_count, app_version) VALUES (?, ?, ?, 1, ?)",
            (install_id, now, now, version),
        )
    conn.commit()
    conn.close()
    return jsonify(ok=True)


@app.route("/api/status")
def status():
    """Called by the desktop app to check if it's allowed to run."""
    conn = get_db()
    row = conn.execute(
        "SELECT value FROM settings WHERE key = 'enabled'"
    ).fetchone()
    conn.close()
    enabled = row["value"] == "true" if row else True
    return jsonify(enabled=enabled)


# ---------------------------------------------------------------------------
# Admin endpoints — you use these, not the app
# ---------------------------------------------------------------------------
@app.route("/admin/stats")
def stats():
    if not require_admin(request):
        return jsonify(error="unauthorized"), 401

    conn = get_db()
    total = conn.execute("SELECT COUNT(*) c FROM installs").fetchone()["c"]

    cutoff_24h = (datetime.utcnow() - timedelta(hours=24)).isoformat()
    active_24h = conn.execute(
        "SELECT COUNT(*) c FROM installs WHERE last_seen >= ?", (cutoff_24h,)
    ).fetchone()["c"]

    cutoff_7d = (datetime.utcnow() - timedelta(days=7)).isoformat()
    active_7d = conn.execute(
        "SELECT COUNT(*) c FROM installs WHERE last_seen >= ?", (cutoff_7d,)
    ).fetchone()["c"]

    recent = conn.execute(
        "SELECT install_id, first_seen, last_seen, ping_count, app_version "
        "FROM installs ORDER BY last_seen DESC LIMIT 50"
    ).fetchall()
    conn.close()

    return jsonify(
        total_installs=total,
        active_last_24h=active_24h,
        active_last_7d=active_7d,
        recent=[dict(r) for r in recent],
    )


@app.route("/admin/kill-switch", methods=["POST"])
def kill_switch():
    """POST {"enabled": true|false} to turn the app on/off remotely."""
    if not require_admin(request):
        return jsonify(error="unauthorized"), 401

    data = request.get_json(force=True) or {}
    enabled = "true" if data.get("enabled", True) else "false"

    conn = get_db()
    conn.execute(
        "UPDATE settings SET value = ? WHERE key = 'enabled'", (enabled,)
    )
    conn.commit()
    conn.close()
    return jsonify(enabled=(enabled == "true"))


init_db()

if __name__ == "__main__":
    app.run(debug=True, port=5001)
