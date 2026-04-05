#completed 
from datetime import datetime

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from auth import role_required
from db import get_db


company_bp = Blueprint("company", __name__)


def _ensure_company_owns_drive(db, drive_id: int, company_id: int):
    drive = db.execute(
        "SELECT * FROM placement_drives WHERE id = ? AND company_id = ?",
        (drive_id, company_id),
    ).fetchone()
    if not drive:
        abort(404)
    return drive


@company_bp.route("/dashboard")
@role_required("company")
def dashboard():
    db = get_db()
    company_id = current_user.id  # type: ignore[attr-defined]

    company = db.execute(
        "SELECT * FROM companies WHERE id = ?", (company_id,)
    ).fetchone()

    drives = db.execute(
        "SELECT d.id, d.job_title, d.status, d.application_deadline, "
        "(SELECT COUNT(*) FROM applications a WHERE a.drive_id = d.id) AS applicant_count "
        "FROM placement_drives d "
        "WHERE d.company_id = ? "
        "ORDER BY d.created_at DESC",
        (company_id,),
    ).fetchall()

    return render_template("company/dashboard.html", company=company, drives=drives)


@company_bp.route("/profile", methods=["GET", "POST"])
@role_required("company")
def profile():
    db = get_db()
    company_id = current_user.id  # type: ignore[attr-defined]

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        hr_contact_name = request.form.get("hr_contact_name", "").strip()
        hr_email = request.form.get("hr_email", "").strip()
        hr_phone = request.form.get("hr_phone", "").strip()
        website = request.form.get("website", "").strip()

        if not name:
            flash("Company name is required.", "danger")
        else:
            db.execute(
                "UPDATE companies SET name = ?, hr_contact_name = ?, hr_email = ?, "
                "hr_phone = ?, website = ? WHERE id = ?",
                (name, hr_contact_name, hr_email, hr_phone, website, company_id),
            )
            db.commit()
            flash("Profile updated.", "success")

    company = db.execute(
        "SELECT * FROM companies WHERE id = ?", (company_id,)
    ).fetchone()
    return render_template("company/profile.html", company=company)


@company_bp.route("/drives")
@role_required("company")
def drives():
    db = get_db()
    company_id = current_user.id  # type: ignore[attr-defined]

    drives_list = db.execute(
        "SELECT d.id, d.job_title, d.status, d.application_deadline, "
        "(SELECT COUNT(*) FROM applications a WHERE a.drive_id = d.id) AS applicant_count "
        "FROM placement_drives d "
        "WHERE d.company_id = ? "
        "ORDER BY d.created_at DESC",
        (company_id,),
    ).fetchall()

    return render_template("company/drives_list.html", drives=drives_list)


@company_bp.route("/drives/create", methods=["GET", "POST"])
@role_required("company")
def create_drive():
    db = get_db()
    company_id = current_user.id  # type: ignore[attr-defined]

    if request.method == "POST":
        job_title = request.form.get("job_title", "").strip()
        job_description = request.form.get("job_description", "").strip()
        eligibility_criteria = request.form.get("eligibility_criteria", "").strip()
        application_deadline = request.form.get("application_deadline", "").strip()
        ctc = request.form.get("ctc", "").strip()
        location = request.form.get("location", "").strip()

        if not job_title:
            flash("Job title is required.", "danger")
            return render_template("company/drive_form.html")

        # Basic validation for date; allow empty
        deadline_value = None
        if application_deadline:
            try:
                # Expect YYYY-MM-DD
                datetime.strptime(application_deadline, "%Y-%m-%d")
                deadline_value = application_deadline
            except ValueError:
                flash("Invalid date format. Use YYYY-MM-DD.", "danger")
                return render_template("company/drive_form.html")

        db.execute(
            "INSERT INTO placement_drives "
            "(company_id, job_title, job_description, eligibility_criteria, "
            "application_deadline, status, ctc, location) "
            "VALUES (?, ?, ?, ?, ?, 'pending', ?, ?)",
            (
                company_id,
                job_title,
                job_description,
                eligibility_criteria,
                deadline_value,
                ctc,
                location,
            ),
        )
        db.commit()
        flash("Placement drive created and sent for admin approval.", "success")
        return redirect(url_for("company.drives"))

    return render_template("company/drive_form.html")


@company_bp.route("/drives/<int:drive_id>/edit", methods=["GET", "POST"])
@role_required("company")
def edit_drive(drive_id: int):
    db = get_db()
    company_id = current_user.id  # type: ignore[attr-defined]
    drive = _ensure_company_owns_drive(db, drive_id, company_id)

    if request.method == "POST":
        job_title = request.form.get("job_title", "").strip()
        job_description = request.form.get("job_description", "").strip()
        eligibility_criteria = request.form.get("eligibility_criteria", "").strip()
        application_deadline = request.form.get("application_deadline", "").strip()
        ctc = request.form.get("ctc", "").strip()
        location = request.form.get("location", "").strip()

        if not job_title:
            flash("Job title is required.", "danger")
            return render_template("company/drive_form.html", drive=drive)

        deadline_value = None
        if application_deadline:
            try:
                datetime.strptime(application_deadline, "%Y-%m-%d")
                deadline_value = application_deadline
            except ValueError:
                flash("Invalid date format. Use YYYY-MM-DD.", "danger")
                return render_template("company/drive_form.html", drive=drive)

        db.execute(
            "UPDATE placement_drives SET job_title = ?, job_description = ?, "
            "eligibility_criteria = ?, application_deadline = ?, ctc = ?, location = ? "
            "WHERE id = ? AND company_id = ?",
            (
                job_title,
                job_description,
                eligibility_criteria,
                deadline_value,
                ctc,
                location,
                drive_id,
                company_id,
            ),
        )
        db.commit()
        flash("Drive updated.", "success")
        return redirect(url_for("company.drives"))

    return render_template("company/drive_form.html", drive=drive)


@company_bp.route("/drives/<int:drive_id>/close", methods=["POST"])
@role_required("company")
def close_drive(drive_id: int):
    db = get_db()
    company_id = current_user.id  # type: ignore[attr-defined]
    _ensure_company_owns_drive(db, drive_id, company_id)

    db.execute(
        "UPDATE placement_drives SET status = 'closed' WHERE id = ? AND company_id = ?",
        (drive_id, company_id),
    )
    db.commit()
    flash("Drive closed.", "success")
    return redirect(url_for("company.drives"))


@company_bp.route("/drives/<int:drive_id>/applications")
@role_required("company")
def drive_applications(drive_id: int):
    db = get_db()
    company_id = current_user.id  # type: ignore[attr-defined]
    drive = _ensure_company_owns_drive(db, drive_id, company_id)

    applications = db.execute(
        "SELECT a.id, a.application_date, a.status, "
        "s.name AS student_name, s.roll_no, s.department, s.cgpa, s.phone "
        "FROM applications a "
        "JOIN students s ON a.student_id = s.id "
        "WHERE a.drive_id = ? "
        "ORDER BY a.application_date DESC",
        (drive_id,),
    ).fetchall()

    return render_template(
        "company/drive_applications.html", drive=drive, applications=applications
    )


@company_bp.route("/applications/<int:application_id>/status", methods=["POST"])
@role_required("company")
def update_application_status(application_id: int):
    db = get_db()
    company_id = current_user.id  # type: ignore[attr-defined]

    app_row = db.execute(
        "SELECT a.id, a.drive_id, d.company_id "
        "FROM applications a "
        "JOIN placement_drives d ON a.drive_id = d.id "
        "WHERE a.id = ?",
        (application_id,),
    ).fetchone()
    if not app_row or app_row["company_id"] != company_id:
        abort(404)

    new_status = request.form.get("status", "")
    if new_status not in {"applied", "shortlisted", "selected", "rejected"}:
        flash("Invalid status.", "danger")
        return redirect(
            url_for("company.drive_applications", drive_id=app_row["drive_id"])
        )

    db.execute(
        "UPDATE applications SET status = ? WHERE id = ?",
        (new_status, application_id),
    )
    db.commit()
    flash("Application status updated.", "success")
    return redirect(url_for("company.drive_applications", drive_id=app_row["drive_id"]))

