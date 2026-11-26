import os
import re
import logging
from functools import wraps

import pymysql
from flask import (
    Flask,
    abort,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.logger.setLevel(logging.INFO)
app.config.update(
    SECRET_KEY=os.environ["APP_SECRET_KEY"],
    MAX_CONTENT_LENGTH=16 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)
CSRFProtect(app)

USERNAME_RE = re.compile(r"^[a-z0-9_.-]{3,32}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
USER_FIELDS = "id, username, full_name, email, role, created_at"

DEMO_USERS = (
    ("admin", "Alex Admin", "admin@monitoring.test", "admin"),
    ("alice", "Alice Morgan", "alice@monitoring.test", "user"),
    ("marcus", "Marcus Lee", "marcus@monitoring.test", "user"),
    ("sophia", "Sophia Patel", "sophia@monitoring.test", "user"),
    ("jordan", "Jordan Rivera", "jordan@monitoring.test", "user"),
)


def get_db_connection():
    return pymysql.connect(
        host=os.environ.get("DB_HOST", "database"),
        port=int(os.environ.get("DB_PORT", "3306")),
        user=os.environ.get("DB_USER", "wazuh_app"),
        password=os.environ.get("DB_PASSWORD", ""),
        database=os.environ.get("DB_NAME", "wazuh_monitoring"),
        charset="utf8mb4",
        connect_timeout=3,
        cursorclass=pymysql.cursors.DictCursor,
    )


def initialize_database():
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INT UNSIGNED NOT NULL AUTO_INCREMENT,
                    username VARCHAR(32) NOT NULL,
                    full_name VARCHAR(120) NOT NULL,
                    email VARCHAR(254) NOT NULL,
                    role ENUM('admin', 'user') NOT NULL DEFAULT 'user',
                    password_hash VARCHAR(255) NOT NULL,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (id),
                    UNIQUE KEY users_username_unique (username),
                    UNIQUE KEY users_email_unique (email),
                    KEY users_role_idx (role)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """
            )
            admin_hash = generate_password_hash(
                os.environ["DEMO_ADMIN_PASSWORD"]
            )
            user_hash = generate_password_hash(
                os.environ["DEMO_USER_PASSWORD"]
            )
            cursor.executemany(
                """
                INSERT IGNORE INTO users
                    (username, full_name, email, role, password_hash)
                VALUES (%s, %s, %s, %s, %s)
                """,
                [
                    (*user, admin_hash if user[3] == "admin" else user_hash)
                    for user in DEMO_USERS
                ],
            )
        connection.commit()
    finally:
        connection.close()


def get_user_by_id(user_id):
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT {USER_FIELDS} FROM users WHERE id = %s",
                (user_id,),
            )
            return cursor.fetchone()
    finally:
        connection.close()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user["role"] != "admin":
            abort(403)
        return view(*args, **kwargs)

    return wrapped


@app.before_request
def load_logged_in_user():
    user_id = session.get("user_id")
    g.user = get_user_by_id(user_id) if isinstance(user_id, int) else None
    if user_id is not None and g.user is None:
        session.clear()


@app.context_processor
def inject_current_user():
    return {"current_user": g.get("user")}


@app.get("/healthz")
def healthz():
    try:
        connection = get_db_connection()
    except pymysql.MySQLError:
        app.logger.exception("Could not connect to MariaDB")
        return jsonify(status="unhealthy", database="unavailable"), 503

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return jsonify(status="healthy", database="connected")
    except pymysql.MySQLError:
        app.logger.exception("MariaDB health check failed")
        return jsonify(status="unhealthy", database="unavailable"), 503
    finally:
        connection.close()


@app.route("/login", methods=("GET", "POST"))
def login():
    if g.user is not None:
        return redirect(url_for("home"))

    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        connection = get_db_connection()
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT id, password_hash FROM users WHERE username = %s",
                    (username,),
                )
                user = cursor.fetchone()
        finally:
            connection.close()

        if user is None or not check_password_hash(user["password_hash"], password):
            app.logger.warning(
                "AUTH_FAILURE username=%s ip=%s",
                username,
                request.remote_addr or "unknown",
            )
            flash("Invalid username or password.", "error")
        else:
            session.clear()
            session["user_id"] = user["id"]
            session.permanent = True
            app.logger.info(
                "AUTH_SUCCESS username=%s ip=%s",
                username,
                request.remote_addr or "unknown",
            )
            return redirect(url_for("home"))

    return render_template("login.html")


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.get("/")
@login_required
def home():
    return render_template("home.html", user=g.user)


@app.get("/dashboard")
@login_required
@admin_required
def user_dashboard():
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(f"SELECT {USER_FIELDS} FROM users ORDER BY id")
            users = cursor.fetchall()
    finally:
        connection.close()
    return render_template("dashboard.html", users=users)


@app.post("/dashboard/users")
@login_required
@admin_required
def create_user():
    username = request.form.get("username", "").strip().lower()
    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip().lower()
    role = request.form.get("role", "user")
    password = request.form.get("password", "")

    if not USERNAME_RE.fullmatch(username):
        flash("Usernames must be 3-32 characters: letters, numbers, '.', '_' or '-'.", "error")
    elif not full_name or len(full_name) > 120:
        flash("Enter a name of at most 120 characters.", "error")
    elif not EMAIL_RE.fullmatch(email) or len(email) > 254:
        flash("Enter a valid email address.", "error")
    elif role not in ("admin", "user"):
        flash("Choose a valid role.", "error")
    elif len(password) < 12 or len(password) > 128:
        flash("Passwords must be between 12 and 128 characters.", "error")
    else:
        connection = get_db_connection()
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO users
                        (username, full_name, email, role, password_hash)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        username,
                        full_name,
                        email,
                        role,
                        generate_password_hash(password),
                    ),
                )
            connection.commit()
            app.logger.info(
                "ACCOUNT_CREATED username=%s by=%s",
                username,
                g.user["username"],
            )
            flash(f"Created the {username} account.", "success")
        except pymysql.err.IntegrityError:
            connection.rollback()
            flash("That username or email address is already in use.", "error")
        finally:
            connection.close()

    return redirect(url_for("user_dashboard"))


@app.post("/dashboard/users/<int:user_id>/delete")
@login_required
@admin_required
def delete_user(user_id):
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT {USER_FIELDS} FROM users WHERE id = %s",
                (user_id,),
            )
            user = cursor.fetchone()
            if user is None:
                abort(404)
            if user["id"] == g.user["id"]:
                flash("You cannot delete the account you are signed in with.", "error")
                return redirect(url_for("user_dashboard"))
            if user["role"] == "admin":
                cursor.execute("SELECT COUNT(*) AS count FROM users WHERE role = 'admin'")
                if cursor.fetchone()["count"] == 1:
                    flash("The last administrator account cannot be deleted.", "error")
                    return redirect(url_for("user_dashboard"))
            cursor.execute("DELETE FROM users WHERE id = %s", (user_id,))
        connection.commit()
        app.logger.info(
            "ACCOUNT_DELETED username=%s by=%s",
            user["username"],
            g.user["username"],
        )
        flash(f"Deleted the {user['username']} account.", "success")
    finally:
        connection.close()
    return redirect(url_for("user_dashboard"))
