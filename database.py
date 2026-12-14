import sqlite3
import json
from datetime import datetime

DB_PATH = "siteguard.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            site_id TEXT,
            status TEXT,
            findings_count INTEGER,
            findings_json TEXT,
            decision TEXT
        )
    """)
    conn.commit()
    conn.close()

def save_audit(site_id: str, status: str, findings: list, decision: str = "PENDING_REVIEW"):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        "INSERT INTO audit_logs (timestamp, site_id, status, findings_count, findings_json, decision) VALUES (?, ?, ?, ?, ?, ?)",
        (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), site_id, status, len(findings), json.dumps(findings), decision)
    )
    audit_id = c.lastrowid
    conn.commit()
    conn.close()
    return audit_id

def update_decision(audit_id: int, decision: str):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE audit_logs SET decision = ? WHERE id = ?", (decision, audit_id))
    conn.commit()
    conn.close()

def get_recent_audits(limit: int = 15):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,))
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return rows
