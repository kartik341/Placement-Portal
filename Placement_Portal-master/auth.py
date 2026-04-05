# Milestone: Authentication and RBAC Completed
from functools import wraps

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import (
    LoginManager,
    UserMixin,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db


auth_bp = Blueprint("auth", __name__)


class User(UserMixin):
    """Lightweight user wrapper for flask_login."""

    def __init__(self, row):
        self.id = row["id"]
        self.email = row["email"]
        self.role = row["role"]
        self._is_active = bool(row["is_active"])

    @property
    def is_active(self) -> bool:  # type: ignore[override]
        return self._is_active


def load_user(user_id: str):
    """flask_login user loader."""
    db = get_db()
    row = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None:
        return None
    return User(row)


def role_required(role: str):
    """Decorator enforcing that the current user has a given role."""

    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user.role != role:  # type: ignore[attr-defined]
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        # Redirect based on role will be handled in app index
        return redirect(url_for("index"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        db = get_db()
        user_row = db.execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()

        if user_row is None or not check_password_hash(
            user_row["password_hash"], password
        ):
            flash("Invalid email or password.", "danger")
            return render_template("auth/login.html")

        # Additional role-specific checks
        role = user_row["role"]
        if not user_row["is_active"]:
            flash("This account has been deactivated.", "danger")
            return render_template("auth/login.html")

        if role == "company":
            company_row = db.execute(
                "SELECT approval_status FROM companies WHERE id = ?", (user_row["id"],)
            ).fetchone()
            if company_row is None or company_row["approval_status"] != "approved":
                flash("Company account is not yet approved by admin.", "warning")
                return render_template("auth/login.html")
        elif role == "student":
            student_row = db.execute(
                "SELECT blacklisted FROM students WHERE id = ?", (user_row["id"],)
            ).fetchone()
            if student_row and student_row["blacklisted"]:
                flash("Your student account has been blacklisted.", "danger")
                return render_template("auth/login.html")

        user = User(user_row)
        login_user(user)
        flash("Logged in successfully.", "success")
        return redirect(url_for("index"))

    return render_template("auth/login.html")


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/register/student", methods=["GET", "POST"])
def register_student():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        roll_no = request.form.get("roll_no", "").strip()
        department = request.form.get("department", "").strip()
        cgpa = request.form.get("cgpa", "").strip()
        phone = request.form.get("phone", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        errors = []
        if not name or not roll_no or not email or not password:
            errors.append("Name, Roll No, Email and Password are required.")
        if password != confirm_password:
            errors.append("Passwords do not match.")

        db = get_db()
        existing_user = db.execute(
            "SELECT id FROM users WHERE email = ?", (email,)
        ).fetchone()
        if existing_user:
            errors.append("An account with this email already exists.")

        existing_roll = db.execute(
            "SELECT id FROM students WHERE roll_no = ?", (roll_no,)
        ).fetchone()
        if existing_roll:
            errors.append("A student with this roll number already exists.")

        if errors:
            for msg in errors:
                flash(msg, "danger")
            return render_template("auth/register_student.html")

        try:
            cgpa_value = float(cgpa) if cgpa else None
        except ValueError:
            cgpa_value = None

        password_hash = generate_password_hash(password)

        cursor = db.execute(
            "INSERT INTO users (email, password_hash, role, is_active) "
            "VALUES (?, ?, 'student', 1)",
            (email, password_hash),
        )
        user_id = cursor.lastrowid

        db.execute(
            "INSERT INTO students (id, name, roll_no, department, cgpa, phone, blacklisted) "
            "VALUES (?, ?, ?, ?, ?, ?, 0)",
            (user_id, name, roll_no, department, cgpa_value, phone),
        )
        db.commit()

        flash("Student registered successfully. You can now log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register_student.html")


@auth_bp.route("/register/company", methods=["GET", "POST"])
def register_company():
    if request.method == "POST":
        company_name = request.form.get("company_name", "").strip()
        hr_contact_name = request.form.get("hr_contact_name", "").strip()
        hr_email = request.form.get("hr_email", "").strip()
        hr_phone = request.form.get("hr_phone", "").strip()
        website = request.form.get("website", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        errors = []
        if not company_name or not email or not password:
            errors.append("Company name, Email and Password are required.")
        if password != confirm_password:
            errors.append("Passwords do not match.")

        db = get_db()
        existing_user = db.execute(
            "SELECT id FROM users WHERE email = ?", (email,)
        ).fetchone()
        if existing_user:
            errors.append("An account with this email already exists.")

        if errors:
            for msg in errors:
                flash(msg, "danger")
            return render_template("auth/register_company.html")

        password_hash = generate_password_hash(password)

        cursor = db.execute(
            "INSERT INTO users (email, password_hash, role, is_active) "
            "VALUES (?, ?, 'company', 1)",
            (email, password_hash),
        )
        user_id = cursor.lastrowid

        db.execute(
            "INSERT INTO companies (id, name, hr_contact_name, hr_email, hr_phone, website, approval_status) "
            "VALUES (?, ?, ?, ?, ?, ?, 'pending')",
            (user_id, company_name, hr_contact_name, hr_email, hr_phone, website),
        )
        db.commit()

        flash(
            "Company registered successfully. Wait for admin approval before logging in.",
            "success",
        )
        return redirect(url_for("auth.login"))

    return render_template("auth/register_company.html")

