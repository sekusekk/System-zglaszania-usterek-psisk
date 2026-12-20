import os
import psycopg2
from flask import Flask, g, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

app = Flask(__name__)
app.secret_key = os.environ["SECRET_KEY"]

INSTANCE_NAME = os.environ.get("INSTANCE_NAME", "app")
VALID_STATUSES = ("NOWE", "W TRAKCIE", "ROZWIAZANE")


def get_db_conn():
    if "db" not in g:
        g.db = psycopg2.connect(
            host=os.environ.get("DB_HOST", "db"),
            port=os.environ.get("DB_PORT", "5432"),
            dbname=os.environ["POSTGRES_DB"],
            user=os.environ["POSTGRES_USER"],
            password=os.environ["POSTGRES_PASSWORD"],
            connect_timeout=2,
        )
    return g.db


@app.teardown_appcontext
def close_db_conn(_exc):
    conn = g.pop("db", None)
    if conn is not None and not conn.closed:
        conn.close()


@app.after_request
def add_instance_header(response):
    response.headers["X-Instance-ID"] = INSTANCE_NAME
    return response


@app.errorhandler(psycopg2.Error)
def handle_db_error(_err):
    return "Baza danych jest chwilowo niedostępna (503).", 503


@app.route("/health")
def health():
    try:
        conn = get_db_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
        return jsonify(status="ok", instance=INSTANCE_NAME), 200
    except psycopg2.Error:
        return jsonify(status="error", instance=INSTANCE_NAME), 503


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        with get_db_conn().cursor() as cur:
            cur.execute("SELECT id, username, password_hash, role FROM users WHERE username = %s", (username,))
            user = cur.fetchone()
        if user and check_password_hash(user[2], password):
            session.clear()
            session.update(user_id=user[0], username=user[1], role=user[3])
            return redirect(url_for("index"))
        error = "Nieprawidłowy login lub hasło."
    return render_template("login.html", error=error, instance_name=INSTANCE_NAME)


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
def index():
    if "user_id" not in session:
        return redirect(url_for("login"))
    with get_db_conn().cursor() as cur:
        cur.execute(
            "SELECT i.id, i.title, i.description, i.location, i.status, u.username, i.created_at "
            "FROM issues i LEFT JOIN users u ON u.id = i.created_by "
            "ORDER BY i.created_at DESC, i.id DESC"
        )
        issues = cur.fetchall()
    return render_template("index.html", issues=issues, statuses=VALID_STATUSES, instance_name=INSTANCE_NAME)


@app.route("/issues", methods=["POST"])
def create_issue():
    if "user_id" not in session:
        return redirect(url_for("login"))
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    location = request.form.get("location", "").strip()
    if not title or not location:
        return "Tytuł i lokalizacja są wymagane.", 400
    conn = get_db_conn()
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO issues (title, description, location, created_by) VALUES (%s, %s, %s, %s)",
            (title, description, location, session["user_id"]),
        )
    conn.commit()
    return redirect(url_for("index"))


@app.route("/issues/<int:issue_id>/status", methods=["POST"])
def update_status(issue_id):
    if "user_id" not in session:
        return redirect(url_for("login"))
    if session.get("role") != "admin":
        return "Brak uprawnień (403 Forbidden).", 403
    new_status = request.form.get("status", "")
    if new_status not in VALID_STATUSES:
        return "Nieprawidłowy status.", 400
    conn = get_db_conn()
    with conn.cursor() as cur:
        cur.execute("UPDATE issues SET status = %s WHERE id = %s", (new_status, issue_id))
    conn.commit()
    return redirect(url_for("index"))
