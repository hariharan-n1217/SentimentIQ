"""
Auth Blueprint — Registration, Login, Logout
"""
from datetime import datetime

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash

from app import db
from app.models import User

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return _redirect_by_role(current_user.role)

    if request.method == "POST":
        identifier = request.form.get("identifier", "").strip()
        password   = request.form.get("password", "")
        remember   = bool(request.form.get("remember"))

        user = (User.query.filter_by(username=identifier.lower()).first() or
                User.query.filter_by(email=identifier.lower()).first() or
                User.query.filter_by(username=identifier).first() or
                User.query.filter_by(email=identifier).first())

        if user and check_password_hash(user.password_hash, password):
            if not user.is_active:
                flash("Your account has been deactivated. Contact admin.", "danger")
                return redirect(url_for("auth.login"))

            user.last_login = datetime.utcnow()
            db.session.commit()
            login_user(user, remember=remember)
            flash(f"Welcome back, {user.full_name.split()[0]}!", "success")
            next_page = request.args.get("next")
            if next_page:
                return redirect(next_page)
            return _redirect_by_role(user.role)
        else:
            flash("Invalid credentials. Please try again.", "danger")

    return render_template("auth/login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return _redirect_by_role(current_user.role)

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        username  = request.form.get("username",  "").strip().lower()
        email     = request.form.get("email",     "").strip().lower()
        password  = request.form.get("password",  "")
        confirm   = request.form.get("confirm_password", "")
        role      = request.form.get("role", "user")

        # Basic validation
        errors = []
        if not all([full_name, username, email, password]):
            errors.append("All fields are required.")
        if password != confirm:
            errors.append("Passwords do not match.")
        if len(password) < 8:
            errors.append("Password must be at least 8 characters.")
        if User.query.filter_by(username=username).first():
            errors.append("Username already taken.")
        if User.query.filter_by(email=email).first():
            errors.append("Email already registered.")
        if role not in ("admin", "manager", "user"):
            role = "user"

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("auth/register.html",
                                   form_data=request.form)

        new_user = User(
            full_name=full_name,
            username=username,
            email=email,
            password_hash=generate_password_hash(password),
            role=role,
            is_active=True,
        )
        db.session.add(new_user)
        db.session.commit()
        flash("Account created successfully! Please log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html")


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))


def _redirect_by_role(role: str):
    if role == "admin":
        return redirect(url_for("admin.dashboard"))
    elif role == "manager":
        return redirect(url_for("dashboard.index"))
    return redirect(url_for("user.home"))
