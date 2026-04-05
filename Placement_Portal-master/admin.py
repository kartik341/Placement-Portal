# Milestone: Admin Dashboard Completed
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required

from auth import role_required
from db import get_db


admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/dashboard")
@role_required("admin")
def dashboard():
    db = get_db()

    total_students = db.execute(
        "SELECT COUNT(*) AS c FROM users WHERE role = 'student'"
    ).fetchone()["c"]
    total_companies = db.execute(
        "SELECT COUNT(*) AS c FROM users WHERE role = 'company'"
    ).fetchone()["c"]
    total_drives = db.execute(
        "SELECT COUNT(*) AS c FROM placement_drives"
    ).fetchone()["c"]
    total_applications = db.execute(
        "SELECT COUNT(*) AS c FROM applications"
    ).fetchone()["c"]

    pending_companies = db.execute(
        "SELECT u.id, c.name, c.hr_contact_name, c.approval_status "
        "FROM companies c JOIN users u ON c.id = u.id "
        "WHERE c.approval_status = 'pending'"
    ).fetchall()

    pending_drives = db.execute(
        "SELECT d.id, d.job_title, d.status, c.name AS company_name "
        "FROM placement_drives d "
        "JOIN companies c ON d.company_id = c.id "
        "WHERE d.status = 'pending'"
    ).fetchall()

    return render_template(
        "admin/dashboard.html",
        total_students=total_students,
        total_companies=total_companies,
        total_drives=total_drives,
        total_applications=total_applications,
        pending_companies=pending_companies,
        pending_drives=pending_drives,
    )


@admin_bp.route("/companies")
@role_required("admin")
def companies():
    db = get_db()
    q = request.args.get("q", "").strip()
    if q:
        companies_list = db.execute(
            "SELECT u.id, c.name, c.hr_contact_name, c.approval_status "
            "FROM companies c JOIN users u ON c.id = u.id "
            "WHERE c.name LIKE ? ORDER BY c.name",
            (f"%{q}%",),
        ).fetchall()
    else:
        companies_list = db.execute(
            "SELECT u.id, c.name, c.hr_contact_name, c.approval_status "
            "FROM companies c JOIN users u ON c.id = u.id "
            "ORDER BY c.name"
        ).fetchall()

    return render_template("admin/companies.html", companies=companies_list, query=q)


@admin_bp.route("/companies/<int:company_id>/set_status", methods=["POST"])
@role_required("admin")
def set_company_status(company_id: int):
    status = request.form.get("status", "")
    if status not in {"pending", "approved", "rejected", "blacklisted"}:
        flash("Invalid status.", "danger")
        return redirect(url_for("admin.companies"))

    db = get_db()
    db.execute(
        "UPDATE companies SET approval_status = ? WHERE id = ?", (status, company_id)
    )
    db.commit()
    flash("Company status updated.", "success")
    return redirect(url_for("admin.companies"))


@admin_bp.route("/students")
@role_required("admin")
def students():
    db = get_db()
    q = request.args.get("q", "").strip()

    base_query = (
        "SELECT u.id, s.name, s.roll_no, s.department, s.phone, s.blacklisted "
        "FROM students s JOIN users u ON s.id = u.id "
    )

    params = []
    if q:
        base_query += (
            "WHERE s.name LIKE ? OR s.roll_no LIKE ? OR s.phone LIKE ? "
        )
        like_q = f"%{q}%"
        params.extend([like_q, like_q, like_q])

    base_query += "ORDER BY s.name"
    students_list = db.execute(base_query, params).fetchall()

    return render_template("admin/students.html", students=students_list, query=q)


@admin_bp.route("/students/<int:student_id>/toggle_blacklist", methods=["POST"])
@role_required("admin")
def toggle_student_blacklist(student_id: int):
    db = get_db()
    row = db.execute(
        "SELECT blacklisted FROM students WHERE id = ?", (student_id,)
    ).fetchone()
    if not row:
        flash("Student not found.", "danger")
        return redirect(url_for("admin.students"))

    new_value = 0 if row["blacklisted"] else 1
    db.execute(
        "UPDATE students SET blacklisted = ? WHERE id = ?", (new_value, student_id)
    )
    db.commit()
    flash("Student blacklist status updated.", "success")
    return redirect(url_for("admin.students"))


@admin_bp.route("/drives")
@role_required("admin")
def drives():
    db = get_db()
    drives_list = db.execute(
        "SELECT d.id, d.job_title, d.status, d.application_deadline, "
        "c.name AS company_name, "
        "(SELECT COUNT(*) FROM applications a WHERE a.drive_id = d.id) AS applicant_count "
        "FROM placement_drives d "
        "JOIN companies c ON d.company_id = c.id "
        "ORDER BY d.created_at DESC"
    ).fetchall()

    return render_template("admin/drives.html", drives=drives_list)


@admin_bp.route("/drives/<int:drive_id>/set_status", methods=["POST"])
@role_required("admin")
def set_drive_status(drive_id: int):
    status = request.form.get("status", "")
    if status not in {"pending", "approved", "closed", "rejected"}:
        flash("Invalid status.", "danger")
        return redirect(url_for("admin.drives"))

    db = get_db()
    db.execute(
        "UPDATE placement_drives SET status = ? WHERE id = ?", (status, drive_id)
    )
    db.commit()
    flash("Drive status updated.", "success")
    return redirect(url_for("admin.drives"))


@admin_bp.route("/applications")
@role_required("admin")
def applications():
    db = get_db()
    applications_list = db.execute(
        "SELECT a.id, a.application_date, a.status, "
        "s.name AS student_name, s.roll_no, "
        "d.job_title, c.name AS company_name "
        "FROM applications a "
        "JOIN students s ON a.student_id = s.id "
        "JOIN placement_drives d ON a.drive_id = d.id "
        "JOIN companies c ON d.company_id = c.id "
        "ORDER BY a.application_date DESC"
    ).fetchall()

    return render_template("admin/applications.html", applications=applications_list)

