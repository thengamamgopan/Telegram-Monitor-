"""
Flask API Server for Telegram Scraper Dashboard
Run: python server.py
"""

from flask import Flask, jsonify, request, send_file
from flask_cors import CORS
import sqlite3
import json
import os
import subprocess
import sys
from datetime import datetime
import io

app = Flask(__name__, static_folder="static", static_url_path="")
CORS(app)

DB_PATH = "telegram_scraper.db"


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message_id INTEGER,
            channel TEXT,
            sender TEXT,
            text TEXT,
            matched_keywords TEXT,
            date TEXT,
            link TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS config (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    """)
    c.execute("INSERT OR IGNORE INTO config VALUES ('keywords', '[]')")
    c.execute("INSERT OR IGNORE INTO config VALUES ('channels', '[]')")
    conn.commit()
    conn.close()


# ─── MESSAGES ──────────────────────────────────────────────────────────────────

@app.route("/api/messages")
def get_messages():
    conn = get_db()
    c = conn.cursor()

    date_from = request.args.get("from")
    date_to = request.args.get("to")
    keyword = request.args.get("keyword", "")
    channel = request.args.get("channel", "")
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 20))

    query = "SELECT * FROM messages WHERE 1=1"
    params = []

    if date_from:
        query += " AND date >= ?"
        params.append(date_from)
    if date_to:
        query += " AND date <= ?"
        params.append(date_to + " 23:59:59")
    if keyword:
        query += " AND (text LIKE ? OR matched_keywords LIKE ?)"
        params.extend([f"%{keyword}%", f"%{keyword}%"])
    if channel:
        query += " AND channel = ?"
        params.append(channel)

    # Count total
    count_query = query.replace("SELECT *", "SELECT COUNT(*)")
    c.execute(count_query, params)
    total = c.fetchone()[0]

    query += " ORDER BY date DESC LIMIT ? OFFSET ?"
    params.extend([per_page, (page - 1) * per_page])
    c.execute(query, params)
    rows = c.fetchall()
    conn.close()

    messages = []
    for row in rows:
        m = dict(row)
        m["matched_keywords"] = json.loads(m["matched_keywords"] or "[]")
        messages.append(m)

    return jsonify({"messages": messages, "total": total, "page": page, "per_page": per_page})


@app.route("/api/messages/export")
def export_messages():
    """Export filtered messages as CSV"""
    conn = get_db()
    c = conn.cursor()

    date_from = request.args.get("from")
    date_to = request.args.get("to")
    keyword = request.args.get("keyword", "")
    channel = request.args.get("channel", "")

    query = "SELECT * FROM messages WHERE 1=1"
    params = []
    if date_from:
        query += " AND date >= ?"
        params.append(date_from)
    if date_to:
        query += " AND date <= ?"
        params.append(date_to + " 23:59:59")
    if keyword:
        query += " AND (text LIKE ? OR matched_keywords LIKE ?)"
        params.extend([f"%{keyword}%", f"%{keyword}%"])
    if channel:
        query += " AND channel = ?"
        params.append(channel)

    query += " ORDER BY date DESC"
    c.execute(query, params)
    rows = c.fetchall()
    conn.close()

    import csv
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Channel", "Sender", "Text", "Keywords", "Date", "Link"])
    for row in rows:
        m = dict(row)
        writer.writerow([
            m["id"], m["channel"], m["sender"], m["text"],
            m["matched_keywords"], m["date"], m["link"]
        ])

    output.seek(0)
    return send_file(
        io.BytesIO(output.getvalue().encode()),
        mimetype="text/csv",
        as_attachment=True,
        download_name=f"telegram_matches_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    )


@app.route("/api/stats")
def get_stats():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM messages")
    total = c.fetchone()[0]
    c.execute("SELECT channel, COUNT(*) as count FROM messages GROUP BY channel ORDER BY count DESC")
    by_channel = [dict(row) for row in c.fetchall()]
    c.execute("SELECT date(date) as day, COUNT(*) as count FROM messages GROUP BY day ORDER BY day DESC LIMIT 14")
    by_day = [dict(row) for row in c.fetchall()]
    c.execute("SELECT matched_keywords FROM messages")
    all_kw = {}
    for row in c.fetchall():
        for kw in json.loads(row[0] or "[]"):
            all_kw[kw] = all_kw.get(kw, 0) + 1
    conn.close()
    return jsonify({"total": total, "by_channel": by_channel, "by_day": by_day, "by_keyword": all_kw})


@app.route("/api/channels")
def get_channels():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT DISTINCT channel FROM messages")
    channels = [row[0] for row in c.fetchall()]
    conn.close()
    return jsonify(channels)


# ─── CONFIG ────────────────────────────────────────────────────────────────────

@app.route("/api/config", methods=["GET"])
def get_config():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT key, value FROM config")
    rows = c.fetchall()
    conn.close()
    return jsonify({row[0]: json.loads(row[1]) for row in rows})


@app.route("/api/config", methods=["PUT"])
def update_config():
    data = request.json
    conn = get_db()
    c = conn.cursor()
    for key, value in data.items():
        c.execute("INSERT OR REPLACE INTO config VALUES (?, ?)", (key, json.dumps(value)))
    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})


# ─── SERVE FRONTEND ────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return send_file("static/index.html")


if __name__ == "__main__":
    init_db()
    print("[+] Dashboard running at http://localhost:5000")
    app.run(host="0.0.0.0", port=5000, debug=True)
