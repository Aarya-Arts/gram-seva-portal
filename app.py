import os, sqlite3, uuid, secrets
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path
from flask import Flask, request, jsonify, render_template, session, redirect, url_for, send_from_directory, abort
from werkzeug.utils import secure_filename
from werkzeug.security import check_password_hash, generate_password_hash

BASE = Path(__file__).resolve().parent
DB_PATH = BASE / "gram_seva.db"
UPLOAD_DIR = BASE / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)
ALLOWED = {"png", "jpg", "jpeg", "webp"}
MAX_UPLOAD = 5 * 1024 * 1024

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-development-secret-before-deploying")
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD + 1024 * 1024

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con

def now():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS complaints (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          tracking_id TEXT UNIQUE NOT NULL,
          category TEXT NOT NULL,
          village TEXT NOT NULL,
          ward TEXT NOT NULL,
          description TEXT NOT NULL,
          citizen_name TEXT NOT NULL,
          phone TEXT NOT NULL,
          language TEXT NOT NULL DEFAULT 'English',
          photo_filename TEXT,
          status TEXT NOT NULL DEFAULT 'Submitted',
          assigned_to TEXT NOT NULL DEFAULT '',
          created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS events (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          complaint_id INTEGER NOT NULL REFERENCES complaints(id) ON DELETE CASCADE,
          status TEXT NOT NULL,
          remark TEXT NOT NULL,
          actor TEXT NOT NULL,
          created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_complaints_tracking ON complaints(tracking_id);
        CREATE INDEX IF NOT EXISTS idx_complaints_status ON complaints(status);
        """)
        # Seed one development admin account if no credentials have been configured.
        if not con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='admins'").fetchone():
            con.execute("CREATE TABLE admins (username TEXT PRIMARY KEY, password_hash TEXT NOT NULL)")
        if not con.execute("SELECT 1 FROM admins LIMIT 1").fetchone():
            username = os.environ.get("ADMIN_USERNAME", "admin")
            password = os.environ.get("ADMIN_PASSWORD", "ChangeMe123!")
            con.execute("INSERT INTO admins(username,password_hash) VALUES(?,?)",
                        (username, generate_password_hash(password)))

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            return jsonify({"error": "Administrator login required"}), 401
        return fn(*args, **kwargs)
    return wrapper

def serialize(row):
    d = dict(row)
    d["photo_url"] = f"/uploads/{d['photo_filename']}" if d.get("photo_filename") else None
    return d

@app.get("/")
def home():
    return render_template("index.html")

@app.get("/api/health")
def health():
    return jsonify({"ok": True, "service": "Gram Seva Grievance Portal"})

@app.post("/api/complaints")
def create_complaint():
    fields = ["category", "village", "ward", "description", "citizen_name", "phone", "language"]
    data = {k: (request.form.get(k) or "").strip() for k in fields}
    if any(not data[k] for k in fields[:6]):
        return jsonify({"error": "Please complete all required fields."}), 400
    if not data["phone"].replace("+", "").replace(" ", "").isdigit() or len(data["phone"].replace("+", "").replace(" ", "")) < 10:
        return jsonify({"error": "Enter a valid contact number."}), 400

    photo_name = None
    photo = request.files.get("photo")
    if photo and photo.filename:
        ext = photo.filename.rsplit(".", 1)[-1].lower() if "." in photo.filename else ""
        if ext not in ALLOWED:
            return jsonify({"error": "Photo must be PNG, JPG, JPEG or WEBP."}), 400
        photo_name = f"{uuid.uuid4().hex}.{ext}"
        photo.save(UPLOAD_DIR / photo_name)

    created = now()
    with db() as con:
        cur = con.execute("""INSERT INTO complaints
          (tracking_id,category,village,ward,description,citizen_name,phone,language,photo_filename,status,assigned_to,created_at,updated_at)
          VALUES ('PENDING',?,?,?,?,?,?,?,?,'Submitted','',?,?)""",
          (data["category"], data["village"], data["ward"], data["description"],
           data["citizen_name"], data["phone"], data["language"], photo_name, created, created))
        numeric_id = cur.lastrowid
        tracking_id = f"GP-{datetime.now().year}-{numeric_id:05d}"
        con.execute("UPDATE complaints SET tracking_id=? WHERE id=?", (tracking_id, numeric_id))
        con.execute("INSERT INTO events(complaint_id,status,remark,actor,created_at) VALUES(?,?,?,?,?)",
                    (numeric_id, "Submitted", "Complaint received by Gram Seva portal.", "Citizen", created))
        row = con.execute("SELECT * FROM complaints WHERE id=?", (numeric_id,)).fetchone()
    return jsonify({"complaint": serialize(row)}), 201

@app.get("/api/complaints/<tracking_id>")
def track_complaint(tracking_id):
    with db() as con:
        row = con.execute("SELECT * FROM complaints WHERE tracking_id=?", (tracking_id.upper(),)).fetchone()
        if not row:
            return jsonify({"error": "Complaint not found. Check the tracking ID."}), 404
        events = con.execute("SELECT status,remark,actor,created_at FROM events WHERE complaint_id=? ORDER BY id",
                             (row["id"],)).fetchall()
    result = serialize(row)
    # Do not expose citizen phone/name in public tracking.
    result.pop("phone", None)
    result.pop("citizen_name", None)
    result["timeline"] = [dict(e) for e in events]
    return jsonify({"complaint": result})

@app.post("/api/admin/login")
def admin_login():
    data = request.get_json(silent=True) or {}
    with db() as con:
        row = con.execute("SELECT * FROM admins WHERE username=?", (data.get("username", ""),)).fetchone()
    if not row or not check_password_hash(row["password_hash"], data.get("password", "")):
        return jsonify({"error": "Invalid username or password."}), 401
    session.clear()
    session["admin"] = row["username"]
    return jsonify({"ok": True, "username": row["username"]})

@app.post("/api/admin/logout")
def admin_logout():
    session.clear()
    return jsonify({"ok": True})

@app.get("/api/admin/me")
def admin_me():
    return jsonify({"logged_in": bool(session.get("admin")), "username": session.get("admin")})

@app.get("/api/admin/complaints")
@admin_required
def admin_complaints():
    status = request.args.get("status", "All")
    with db() as con:
        if status == "All":
            rows = con.execute("SELECT * FROM complaints ORDER BY created_at DESC").fetchall()
        else:
            rows = con.execute("SELECT * FROM complaints WHERE status=? ORDER BY created_at DESC", (status,)).fetchall()
    return jsonify({"complaints": [serialize(r) for r in rows]})

@app.patch("/api/admin/complaints/<tracking_id>")
@admin_required
def update_complaint(tracking_id):
    data = request.get_json(silent=True) or {}
    allowed_status = {"Submitted", "Under Review", "Assigned", "In Progress", "Resolved", "Rejected", "Escalated"}
    status = data.get("status")
    assigned_to = (data.get("assigned_to") or "").strip()
    remark = (data.get("remark") or "").strip()
    if status not in allowed_status:
        return jsonify({"error": "Choose a valid status."}), 400
    if not remark:
        return jsonify({"error": "An official remark is required for every update."}), 400
    if status in {"Assigned", "In Progress"} and not assigned_to:
        return jsonify({"error": "Select the responsible officer."}), 400
    updated = now()
    with db() as con:
        row = con.execute("SELECT id FROM complaints WHERE tracking_id=?", (tracking_id.upper(),)).fetchone()
        if not row:
            return jsonify({"error": "Complaint not found."}), 404
        con.execute("UPDATE complaints SET status=?,assigned_to=?,updated_at=? WHERE id=?",
                    (status, assigned_to, updated, row["id"]))
        con.execute("INSERT INTO events(complaint_id,status,remark,actor,created_at) VALUES(?,?,?,?,?)",
                    (row["id"], status, remark, session["admin"], updated))
        result = con.execute("SELECT * FROM complaints WHERE id=?", (row["id"],)).fetchone()
    return jsonify({"complaint": serialize(result)})

@app.get("/uploads/<path:filename>")
def uploaded_file(filename):
    # Production deployments should move evidence to private object storage with authorization.
    return send_from_directory(UPLOAD_DIR, filename)

@app.errorhandler(413)
def too_large(_):
    return jsonify({"error": "Upload is too large. Maximum photo size is 5 MB."}), 413

# Initialize database when Gunicorn starts the application
init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")), debug=False)
