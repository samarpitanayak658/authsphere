"""AuthSphere: small Flask authentication app backed by PostgreSQL."""
import hmac
import hashlib
import os
import re
import secrets
from functools import wraps

import psycopg
from dotenv import load_dotenv
from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for
from psycopg.rows import dict_row
from werkzeug.security import check_password_hash, generate_password_hash

# Environment variables provided by Render or a test command take precedence;
# .env supplies defaults for local development only.
load_dotenv(override=False)

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.getenv("SECRET_KEY") or ("test-secret-key" if os.getenv("TESTING") else None),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "false").lower() == "true",
    PERMANENT_SESSION_LIFETIME=60 * 60 * 24 * 30,
)
if not app.config["SECRET_KEY"]:
    raise RuntimeError("Set SECRET_KEY in your environment before starting AuthSphere.")

DATABASE_URL = os.getenv("DATABASE_URL")
POWERBI_LAUNCH_CODE_TTL_SECONDS = 120
if not DATABASE_URL and not os.getenv("TESTING"):
    raise RuntimeError("Set DATABASE_URL in your environment before starting AuthSphere.")


def get_connection():
    """Open one short-lived PostgreSQL connection."""
    dsn = os.getenv("DATABASE_URL") or DATABASE_URL
    if not dsn:
        raise RuntimeError("DATABASE_URL is not configured.")
    return psycopg.connect(dsn, row_factory=dict_row)


def csrf_token():
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def validate_csrf():
    # Redemption is authorized by a high-entropy, one-use launch code instead
    # of a browser session cookie. Every browser form still uses CSRF tokens.
    if request.endpoint == "redeem_powerbi_launch_code":
        return None
    if request.method == "POST":
        supplied = request.form.get("csrf_token", "")
        expected = session.get("csrf_token", "")
        if not expected or not hmac.compare_digest(supplied, expected):
            return "Your form expired. Please go back, refresh, and try again.", 400


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please sign in to view your dashboard.", "info")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


@app.route("/")
def home():
    return redirect(url_for("dashboard" if session.get("user_id") else "login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        try:
            with get_connection() as connection:
                user = connection.execute(
                    "SELECT id, full_name, email, password_hash FROM auth_accounts WHERE email = %s", (email,)
                ).fetchone()

        except psycopg.Error:
            app.logger.exception("Database error during login")
            flash("Sign in is temporarily unavailable. Please try again shortly.", "error")
            return render_template("login.html"), 503
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["full_name"] = user["full_name"]
            if request.form.get("remember") == "on":
                session.permanent = True
            flash("Welcome back! You’re signed in.", "success")
            return redirect(url_for("dashboard"))
        flash("Email or password was not recognized.", "error")
    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if not name or len(name) > 120:
            flash("Enter your name (up to 120 characters).", "error")
        elif not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or len(email) > 254:
            flash("Enter a valid email address.", "error")
        elif len(password) < 8:
            flash("Choose a password with at least 8 characters.", "error")
        elif password != confirm:
            flash("Your passwords don’t match.", "error")
        else:
            try:
                with get_connection() as connection:
                    connection.execute(
                        "INSERT INTO auth_accounts (full_name, email, password_hash) VALUES (%s, %s, %s)",
                        (name, email, generate_password_hash(password)),
                    )
                flash("Your account is ready. Sign in to continue.", "success")
                return redirect(url_for("login"))
            except psycopg.errors.UniqueViolation:
                flash("An account with that email already exists.", "error")
            except psycopg.Error:
                app.logger.exception("Database error during registration")
                flash("We couldn’t create your account right now. Please try again.", "error")
                return render_template("register.html"), 503
    return render_template("register.html")


@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", full_name=session.get("full_name", "there"))


@app.route("/powerbi/launch", methods=["POST"])
@login_required
def launch_powerbi():
    """Issue a short-lived capability and hand it to the local companion."""
    launch_code = secrets.token_urlsafe(32)
    code_hash = hashlib.sha256(launch_code.encode("ascii")).hexdigest()
    try:
        with get_connection() as connection:
            # Expired rows can be removed safely whenever a new code is issued.
            connection.execute(
                "DELETE FROM powerbi_launch_codes WHERE expires_at <= CURRENT_TIMESTAMP"
            )
            connection.execute(
                "INSERT INTO powerbi_launch_codes (code_hash, user_id, expires_at) "
                "VALUES (%s, %s, CURRENT_TIMESTAMP + (%s * INTERVAL '1 second'))",
                (code_hash, session["user_id"], POWERBI_LAUNCH_CODE_TTL_SECONDS),
            )
    except psycopg.Error:
        app.logger.exception("Could not issue a Power BI launch code")
        return "Power BI launch is temporarily unavailable. Please try again shortly.", 503

    response = redirect(f"authsphere://launch?code={launch_code}", code=302)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.route("/api/powerbi/redeem", methods=["POST"])
def redeem_powerbi_launch_code():
    """Atomically consume a one-use code supplied by the Windows companion."""
    payload = request.get_json(silent=True) or {}
    launch_code = payload.get("code", "")
    if not isinstance(launch_code, str) or not re.fullmatch(r"[A-Za-z0-9_-]{40,50}", launch_code):
        return jsonify(ok=False, error="invalid_or_expired_code"), 401

    code_hash = hashlib.sha256(launch_code.encode("ascii")).hexdigest()
    try:
        with get_connection() as connection:
            redeemed = connection.execute(
                "DELETE FROM powerbi_launch_codes "
                "WHERE code_hash = %s AND expires_at > CURRENT_TIMESTAMP "
                "RETURNING user_id",
                (code_hash,),
            ).fetchone()
    except psycopg.Error:
        app.logger.exception("Could not redeem a Power BI launch code")
        return jsonify(ok=False, error="temporarily_unavailable"), 503

    if not redeemed:
        return jsonify(ok=False, error="invalid_or_expired_code"), 401
    return jsonify(ok=True)


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    flash("You’re signed out.", "info")
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "false").lower() == "true")
