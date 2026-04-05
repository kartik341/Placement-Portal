# completed 
import os

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user

from auth import role_required
from db import get_db


student_bp = Blueprint("student", __name__)


@student_bp.route("/dashboard")
@role_required("student")
def dashboard():
    db = get_db()
    student_id = current_user.id  # type: ignore[attr-defined]

    # Approved drives only, and only from approved companies
    drives = db.execute(
        "SELECT d.id, d.job_title, d.status, d.application_deadline, "
        "c.name AS company_name, d.location, d.ctc "
        "FROM placement_drives d "
        "JOIN companies c ON d.company_id = c.id "
        "WHERE d.status = 'approved' AND c.approval_status = 'approved' "
        "ORDER BY d.created_at DESC"
    ).fetchall()

    applications = db.execute(
        "SELECT a.id, a.application_date, a.status, "
        "d.job_title, c.name AS company_name "
        "FROM applications a "
        "JOIN placement_drives d ON a.drive_id = d.id "
        "JOIN companies c ON d.company_id = c.id "
        "WHERE a.student_id = ? "
        "ORDER BY a.application_date DESC",
        (student_id,),
    ).fetchall()

    applied_drive_ids = {row["drive_id"] for row in db.execute(
        "SELECT drive_id FROM applications WHERE student_id = ?", (student_id,)
    ).fetchall()}

    return render_template(
        "student/dashboard.html",
        drives=drives,
        applications=applications,
        applied_drive_ids=applied_drive_ids,
    )


@student_bp.route("/drives/<int:drive_id>/apply", methods=["POST"])
@role_required("student")
def apply_drive(drive_id: int):
    db = get_db()
    student_id = current_user.id  # type: ignore[attr-defined]

    drive = db.execute(
        "SELECT d.id, d.status, c.approval_status "
        "FROM placement_drives d JOIN companies c ON d.company_id = c.id "
        "WHERE d.id = ?",
        (drive_id,),
    ).fetchone()
    if not drive or drive["status"] != "approved" or drive["approval_status"] != "approved":
        flash("This drive is not open for applications.", "danger")
        return redirect(url_for("student.dashboard"))

    existing = db.execute(
        "SELECT id FROM applications WHERE student_id = ? AND drive_id = ?",
        (student_id, drive_id),
    ).fetchone()
    if existing:
        flash("You have already applied for this drive.", "warning")
        return redirect(url_for("student.dashboard"))

    db.execute(
        "INSERT INTO applications (student_id, drive_id, status) "
        "VALUES (?, ?, 'applied')",
        (student_id, drive_id),
    )
    db.commit()
    flash("Application submitted.", "success")
    return redirect(url_for("student.dashboard"))


@student_bp.route("/history")
@role_required("student")
def history():
    db = get_db()
    student_id = current_user.id  # type: ignore[attr-defined]

    applications = db.execute(
        "SELECT a.id, a.application_date, a.status, "
       "d.job_title, c.name AS company_name "
        "FROM applications a "
        "JOIN placement_drives d ON a.drive_id = d.id "
        "JOIN companies c ON d.company_id = c.id "
        "WHERE a.student_id = ? "
        "ORDER BY a.application_date DESC",
        (student_id,),
    ).fetchall()

    return render_template("student/history.html", applications=applications)


@student_bp.route("/profile", methods=["GET", "POST"])
@role_required("student")
def profile():
    db = get_db()
    student_id = current_user.id  # type: ignore[attr-defined]

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        roll_no = request.form.get("roll_no", "").strip()
        department = request.form.get("department", "").strip()
        cgpa = request.form.get("cgpa", "").strip()
        phone = request.form.get("phone", "").strip()

        if not name or not roll_no:
            flash("Name and Roll No are required.", "danger")
        else:
            try:
                cgpa_value = float(cgpa) if cgpa else None
            except ValueError:
                cgpa_value = None

            db.execute(
                "UPDATE students SET name = ?, roll_no = ?, department = ?, cgpa = ?, phone = ? "
                "WHERE id = ?",
                (name, roll_no, department, cgpa_value, phone, student_id),
            )
            db.commit()
            flash("Profile updated.", "success")

        # Handle resume upload if present
        resume_file = request.files.get("resume")  # type: ignore[attr-defined]
        if resume_file and resume_file.filename:
            filename = f"student_{student_id}_{resume_file.filename}"
            upload_folder = current_app.config["UPLOAD_FOLDER"]
            os.makedirs(upload_folder, exist_ok=True)
            filepath = os.path.join(upload_folder, filename)
            resume_file.save(filepath)

            db.execute(
                "UPDATE students SET resume_path = ? WHERE id = ?",
                (filename, student_id),
            )
            db.commit()
            flash("Resume uploaded.", "success")

    student = db.execute(
        "SELECT * FROM students WHERE id = ?", (student_id,)
    ).fetchone()
    return render_template("student/profile.html", student=student)

