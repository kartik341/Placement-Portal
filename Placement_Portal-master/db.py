# Milestone: Database Models and Relationships Completed
import os
import sqlite3
from typing import Optional

from flask import current_app, g
from werkzeug.security import generate_password_hash


def get_db() -> sqlite3.Connection:
    """Return a SQLite connection for the current request context."""
    if "db" not in g:
        database_path = current_app.config["DATABASE"]
        os.makedirs(os.path.dirname(database_path), exist_ok=True)

        conn = sqlite3.connect(database_path, detect_types=sqlite3.PARSE_DECLTYPES)
        conn.row_factory = sqlite3.Row
        # Ensure foreign key constraints are enforced
        conn.execute("PRAGMA foreign_keys = ON;")
        g.db = conn
    return g.db


def close_db(e: Optional[BaseException] = None) -> None:
    """Close the database connection at the end of the request."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db() -> None:
    """Create tables if they don't exist and seed the default admin user."""
    db = get_db()

    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('admin', 'company', 'student')),
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            roll_no TEXT UNIQUE NOT NULL,
            department TEXT,
            cgpa REAL,
            phone TEXT,
            resume_path TEXT,
            blacklisted INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (id) REFERENCES users (id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS companies (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            hr_contact_name TEXT,
            hr_email TEXT,
            hr_phone TEXT,
            website TEXT,
            approval_status TEXT NOT NULL DEFAULT 'pending',
            FOREIGN KEY (id) REFERENCES users (id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS placement_drives (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_id INTEGER NOT NULL,
            job_title TEXT NOT NULL,
            job_description TEXT,
            eligibility_criteria TEXT,
            application_deadline DATE,
            status TEXT NOT NULL DEFAULT 'pending',
            ctc TEXT,
            location TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (company_id) REFERENCES companies (id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            drive_id INTEGER NOT NULL,
            application_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            status TEXT NOT NULL DEFAULT 'applied',
            FOREIGN KEY (student_id) REFERENCES students (id) ON DELETE CASCADE,
            FOREIGN KEY (drive_id) REFERENCES placement_drives (id) ON DELETE CASCADE,
            UNIQUE (student_id, drive_id)
        );
        """
    )

    seed_default_admin(db)
    db.commit()


def seed_default_admin(db: sqlite3.Connection) -> None:
    """Ensure at least one admin user exists."""
    existing = db.execute(
        "SELECT id FROM users WHERE role = 'admin' LIMIT 1"
    ).fetchone()
    if existing:
        return

    email = "admin@placementportal.local"
    password_hash = generate_password_hash("admin123")

    db.execute(
        "INSERT INTO users (email, password_hash, role, is_active) VALUES (?, ?, 'admin', 1)",
        (email, password_hash),
    )

