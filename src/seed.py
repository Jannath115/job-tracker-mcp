"""Seed the database with 20 fake applications.

Usage:  python -m src.seed          (wipes and reseeds tracker.db)
Pin the date for reproducible data: JOB_TRACKER_TODAY=2026-12-18 python -m src.seed
"""
from datetime import timedelta

from src import db

# (company, role, status, applied_days_ago, last_contact_days_ago,
#  next_followup_in_days, notes)
SEED = [
    ("Google", "Backend Engineer", "applied", 14, None, None, ""),
    ("Google", "Data Scientist", "interviewing", 30, 5, None, "Team match call done"),
    ("Stripe", "Backend Engineer", "interviewing", 20, 10, None, ""),
    ("Notion", "Software Engineer", "applied", 3, None, None, ""),
    ("Datadog", "SRE", "interviewing", 25, 2, 3, "Onsite scheduled"),
    ("Airbnb", "Full Stack Engineer", "applied", 9, None, -1, ""),
    ("Meta", "Production Engineer", "rejected", 40, 20, None, "Rejected after screen"),
    ("Acme", "ML Engineer", "applied", 21, 15, None, ""),
    ("Spotify", "Backend Engineer", "offer", 50, 1, None, "Offer expires in 10 days"),
    ("Shopify", "Platform Engineer", "applied", 6, None, None, ""),
    ("Uber", "Software Engineer", "interviewing", 18, 8, None, ""),
    ("Netflix", "Data Engineer", "applied", 12, 12, 2, ""),
    ("Figma", "Frontend Engineer", "withdrawn", 35, 30, None, "Withdrew, took another offer"),
    ("Databricks", "Software Engineer", "applied", 8, None, None, ""),
    ("Atlassian", "Backend Engineer", "interviewing", 15, 4, 0, ""),
    ("Cloudflare", "Systems Engineer", "applied", 2, None, None, ""),
    ("Coinbase", "Backend Engineer", "rejected", 45, 25, None, ""),
    ("Twilio", "Solutions Engineer", "applied", 11, 6, None, ""),
    ("Snowflake", "Data Engineer", "applied", 28, None, None, ""),
    ("Microsoft", "Software Engineer", "interviewing", 10, 7, None, ""),
]


def _iso(today, days):
    return None if days is None else (today + timedelta(days=days)).isoformat()


def seed(conn):
    today = db.get_today()
    conn.execute("DELETE FROM applications")
    conn.execute("DELETE FROM applications")
    conn.execute("DELETE FROM sqlite_sequence WHERE name = 'applications'")
    for company, role, status, applied, contact, follow, notes in SEED:
        conn.execute(
            "INSERT INTO applications (company, role, status, applied_date, "
            "last_contact_date, next_followup_date, notes) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (company, role, status,
             _iso(today, -applied),
             _iso(today, -contact if contact is not None else None),
             _iso(today, follow),
             notes),
        )
    conn.commit()
    return len(SEED)


if __name__ == "__main__":
    conn = db.connect()
    n = seed(conn)
    print(f"Seeded {n} applications into {db.get_db_path()}")