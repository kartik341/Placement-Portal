import os

from flask import Flask, redirect, url_for
from flask_login import LoginManager, current_user

from auth import auth_bp, load_user
from db import close_db, init_db

# Blueprints that will be implemented in separate modules
from admin import admin_bp  # type: ignore  # noqa: E402
from company import company_bp  # type: ignore  # noqa: E402
from student import student_bp  # type: ignore  # noqa: E402


login_manager = LoginManager()
login_manager.login_view = "auth.login"


@login_manager.user_loader
def user_loader(user_id: str):
    return load_user(user_id)


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = "dev-secret-change-me"
    app.config["DATABASE"] = os.path.join(app.root_path, "placement_portal.db")
    app.config["UPLOAD_FOLDER"] = os.path.join(app.root_path, "uploads", "resumes")

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    login_manager.init_app(app)
    app.teardown_appcontext(close_db)

    with app.app_context():
        init_db()

    # Register blueprints
    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(admin_bp, url_prefix="/admin")
    app.register_blueprint(company_bp, url_prefix="/company")
    app.register_blueprint(student_bp, url_prefix="/student")

    @app.route("/")
    def index():
        if current_user.is_authenticated:
            role = getattr(current_user, "role", None)
            if role == "admin":
                return redirect(url_for("admin.dashboard"))
            if role == "company":
                return redirect(url_for("company.dashboard"))
            if role == "student":
                return redirect(url_for("student.dashboard"))
        return redirect(url_for("auth.login"))

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(debug=True)

