"""
Lost & Found Management System v3
- Report validation
- Police station routing by name match
- Per-branch police login
- Full admin analytics + feedback viewer
- Photo upload fix
"""

from flask import (Flask, render_template, request,
                   redirect, session, url_for, flash, jsonify)
import mysql.connector
import os, json, urllib.request, urllib.error, time
from werkzeug.utils import secure_filename
from datetime import datetime
import difflib

# ─────────────────────────────────────────────
#  APP CONFIG
# ─────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = "lnf_v3_secret_!@#$"

UPLOAD_FOLDER = os.path.join("static", "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "jfif", "webp"}

# ── Put your Anthropic API key here ──
ANTHROPIC_API_KEY = "YOUR_ANTHROPIC_API_KEY_HERE"

# ─────────────────────────────────────────────
#  ADMIN (hardcoded — no DB)
# ─────────────────────────────────────────────
ADMIN = {
    "email":    "admin@gmail.com",
    "password": "Admin@123",
    "id":       0,
    "username": "Administrator",
    "role":     "admin"
}

# ─────────────────────────────────────────────
#  DATABASE HELPERS
import mysql.connector.pooling

# Create a global connection pool to eliminate 250ms connection overhead per query
db_pool = mysql.connector.pooling.MySQLConnectionPool(
    pool_name="lnf_pool",
    pool_size=10,
    pool_reset_session=True,
    host="127.0.0.1",
    user="root",
    password="",
    database="lnf_system"
)

# ─────────────────────────────────────────────
#  DATABASE HELPERS
# ─────────────────────────────────────────────
def get_db():
    return db_pool.get_connection()

def query(sql, params=(), fetchone=False, commit=False):
    conn = get_db()
    cur  = conn.cursor(dictionary=True)
    cur.execute(sql, params)
    if commit:
        conn.commit(); last_id = cur.lastrowid; cur.close(); conn.close(); return last_id
    result = cur.fetchone() if fetchone else cur.fetchall()
    cur.close(); conn.close()
    return result

def scalar(sql, params=()):
    conn = get_db()
    cur  = conn.cursor()
    cur.execute(sql, params)
    row = cur.fetchone()
    cur.close(); conn.close()
    return row[0] if row else 0

def allowed_file(f):
    return '.' in f and f.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ─────────────────────────────────────────────
#  STATION NAME → ID MATCHER
#  Fuzzy match: find the station whose name
#  is closest to what the user typed
# ─────────────────────────────────────────────
def match_station(typed_name):
    """Return station_id of best matching station, or None."""
    if not typed_name:
        return None
    stations = query("SELECT id, station_name FROM police_stations")
    typed_lower = typed_name.lower().strip()
    # Exact match first
    for s in stations:
        if s["station_name"].lower() == typed_lower:
            return s["id"]
    # Partial / keyword match
    best_id    = None
    best_score = 0
    for s in stations:
        sn = s["station_name"].lower()
        # count matching words
        typed_words = set(typed_lower.split())
        sn_words    = set(sn.split())
        common      = typed_words & sn_words
        score       = len(common)
        if score > best_score:
            best_score = score
            best_id    = s["id"]
    return best_id if best_score > 0 else None

UDUPI_STATION_MAP = {
    "Udupi Town Police Station": ["udupi", "ajjarakadu", "kinnimulki", "kadiyali", "ambalagpady", "bannanje", "city bus stand", "service bus stand"],
    "Manipal Police Station": ["manipal", "end point", "mit", "kmc", "tiger circle", "eswar nagar", "perampalli", "parkala", "saralebettu"],
    "Malpe Police Station": ["malpe", "st marys island", "vadabhandeshwara", "kola", "kodi bengre", "kemmannu", "hoode"],
    "Kapu Police Station": ["kapu", "kaup", "uchila", "muloor", "majoor", "mallar", "polipu"],
    "Padubidri Police Station": ["padubidri", "hejamadi", "hejamady", "nandikoor", "yellur", "palimar", "admar", "bada"],
    "Kundapura Police Station": ["kundapura", "kundapur", "koteshwara", "koteshwar", "kumbhashi", "vakwadi", "tallur", "koni", "kodi"],
    "Byndoor Police Station": ["byndoor", "baindur", "shiroor", "kambadakone", "uppunda", "bijoor", "navunda", "maravanthe", "trasi"],
    "Kollur Police Station": ["kollur", "mookambika", "kodachadri", "vandse", "jadkal", "mudur", "hallihole"],
    "Hebri Police Station": ["hebri", "sitanadi", "somesha", "chara", "kabbinale", "shivapura", "mudradi", "varanga"],
    "Brahmavar Police Station": ["brahmavar", "barkur", "matapadi", "varamballi", "sastan", "saligrama", "kota", "handadi"],
    "Shirva Police Station": ["shirva", "manchakal", "bantakal", "pilar", "kurkal", "pernal", "pithrodi"],
    "Karkala Police Station": ["karkala", "gomateshwara", "attur", "hirgana", "itte", "miyar", "salmar", "nitte"],
    "Ajekar Police Station": ["ajekar", "mardhala", "kuchur", "muniyal", "andaru"],
    "Belman Police Station": ["belman", "belmannu", "nandalike", "bunday", "jantra"],
    "Gangolli Police Station": ["gangolli", "kumbhashi", "trasi", "kanchigodu", "gujjadi"]
}

# ─────────────────────────────────────────────
#  AUTH
# ─────────────────────────────────────────────
@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("home"))

    if request.method == "POST":
        email    = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        # Admin
        if email == ADMIN["email"] and password == ADMIN["password"]:
            session.update({"user_id": 0, "username": "Administrator",
                            "role": "admin", "email": email})
            return redirect(url_for("home"))

        # Police station branch login
        station = query(
            "SELECT * FROM police_stations WHERE email=%s AND password=%s",
            (email, password), fetchone=True
        )
        if station:
            session.update({
                "user_id":    -(station["id"]),  # negative = police
                "username":   station["station_name"],
                "role":       "police",
                "station_id": station["id"],
                "email":      email
            })
            return redirect(url_for("home"))

        # Citizen
        user = query(
            "SELECT * FROM users WHERE email=%s AND password=%s",
            (email, password), fetchone=True
        )
        if user:
            session.update({
                "user_id":  user["id"],
                "username": user["username"],
                "role":     "user",
                "email":    user["email"]
            })
            return redirect(url_for("home"))

        flash("Invalid email or password.", "error")

    stations = query("SELECT station_name, email FROM police_stations ORDER BY station_name")
    return render_template("login.html", stations=stations)


@app.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("home"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email    = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        address  = request.form.get("address", "").strip()
        contact  = request.form.get("contact", "").strip()
        if not all([username, email, password]):
            flash("Please fill all required fields.", "error")
            return redirect(url_for("register"))
        existing = query("SELECT id FROM users WHERE email=%s", (email,), fetchone=True)
        if existing:
            flash("Email already registered.", "error")
            return redirect(url_for("register"))
        query("INSERT INTO users (username,email,password,address,contact) VALUES (%s,%s,%s,%s,%s)",
              (username, email, password, address, contact), commit=True)
        flash("Account created! Please login.", "success")
        return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# ─────────────────────────────────────────────
#  HOME / DASHBOARDS
# ─────────────────────────────────────────────
@app.route("/")
def home():
    if "user_id" not in session:
        return redirect(url_for("login"))
    role = session["role"]

    if role == "admin":
        stats = {
            "total":    scalar("SELECT COUNT(*) FROM items"),
            "users":    scalar("SELECT COUNT(*) FROM users"),
            "pending":  scalar("SELECT COUNT(*) FROM items WHERE status='Pending'"),
            "rejected": scalar("SELECT COUNT(*) FROM items WHERE status='Admin_Rejected'"),
            "approved": scalar("SELECT COUNT(*) FROM items WHERE status='Approved'"),
            "investigating": scalar("SELECT COUNT(*) FROM items WHERE status='Investigating'"),
            "found":    scalar("SELECT COUNT(*) FROM items WHERE status='Item_Found'"),
            "lost_type":  scalar("SELECT COUNT(*) FROM items WHERE report_type='Lost'"),
            "found_type": scalar("SELECT COUNT(*) FROM items WHERE report_type='Found'"),
            "stations":  scalar("SELECT COUNT(*) FROM police_stations"),
        }
        recent_reports  = query("SELECT i.*, u.username FROM items i LEFT JOIN users u ON i.user_id=u.id ORDER BY i.created_at DESC LIMIT 8")
        return render_template("home.html", stats=stats,
                               recent=recent_reports)

    elif role == "police":
        sid = session.get("station_id")
        stats = {
            "open":       scalar("SELECT COUNT(*) FROM items WHERE station_id=%s AND status='Approved'", (sid,)),
            "investigating": scalar("SELECT COUNT(*) FROM items WHERE station_id=%s AND status='Investigating'", (sid,)),
            "found":      scalar("SELECT COUNT(*) FROM items WHERE station_id=%s AND status='Item_Found'", (sid,)),
            "not_found":  scalar("SELECT COUNT(*) FROM items WHERE station_id=%s AND status='Not_Found'", (sid,)),
            "closed":     scalar("SELECT COUNT(*) FROM items WHERE station_id=%s AND status='Closed'", (sid,)),
        }
        recent = query(
            "SELECT i.*, u.username AS reporter_name FROM items i LEFT JOIN users u ON i.user_id=u.id WHERE i.station_id=%s ORDER BY i.created_at DESC LIMIT 6",
            (sid,)
        )
        station = query("SELECT * FROM police_stations WHERE id=%s", (sid,), fetchone=True)
        return render_template("home.html", stats=stats, recent=recent, station=station)

    else:  # user
        uid = session["user_id"]
        stats = {
            "total":    scalar("SELECT COUNT(*) FROM items WHERE user_id=%s", (uid,)),
            "pending":  scalar("SELECT COUNT(*) FROM items WHERE user_id=%s AND status IN ('Pending','Reviewing')", (uid,)),
            "approved": scalar("SELECT COUNT(*) FROM items WHERE user_id=%s AND status='Approved'", (uid,)),
            "found":    scalar("SELECT COUNT(*) FROM items WHERE user_id=%s AND status='Item_Found'", (uid,)),
        }
        recent = query("SELECT * FROM items WHERE user_id=%s ORDER BY created_at DESC LIMIT 4", (uid,))
        return render_template("home.html", stats=stats, recent=recent)

# ─────────────────────────────────────────────
#  REPORT ITEM + AI VALIDATION
# ─────────────────────────────────────────────
@app.route("/report", methods=["GET", "POST"])
def report_item():
    if session.get("role") != "user":
        return redirect(url_for("home"))
    uid  = session["user_id"]
    user = query("SELECT * FROM users WHERE id=%s", (uid,), fetchone=True)
    stations = query("SELECT station_name FROM police_stations ORDER BY station_name")

    if request.method == "POST":
        report_type    = request.form.get("report_type")
        item_name      = request.form.get("item_name", "").strip()
        item_category  = request.form.get("item_category", "")
        item_date      = request.form.get("item_date", "")
        item_location  = request.form.get("item_location", "").strip()
        police_station = request.form.get("police_station", "").strip()
        description    = request.form.get("description", "").strip()
        contact        = request.form.get("contact", "").strip()

        # ── FILE UPLOAD (Mandatory) ──
        file_path = None
        file = request.files.get("file")
        if file and file.filename and allowed_file(file.filename):
            ext      = file.filename.rsplit('.', 1)[1].lower()
            fname    = f"report_{uid}_{int(datetime.now().timestamp())}.{ext}"
            abs_path = os.path.join(app.config["UPLOAD_FOLDER"], fname)
            file.save(abs_path)
            file_path = f"uploads/{fname}"

        if not file_path:
            flash("❌ Item photo or proof photo is mandatory.", "error")
            return redirect(url_for("report_item"))

        # ── MATCH STATION ──
        # Don't set station_id yet - wait for admin approval
        station_id = None

        # ── STATUS DECISION ──
        # Reports go directly to Pending status for admin review
        status = "Pending"
        flash("✅ Your report has been submitted successfully and will be reviewed by our team.", "success")

        item_id = query("""
            INSERT INTO items
            (user_id, report_type, item_name, item_category, item_date,
             item_location, police_station, station_id, description, file_path,
             reporter_email, reporter_name, reporter_contact, reporter_address, status,
             verdict, score)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (uid, report_type, item_name, item_category, item_date,
              item_location, police_station, station_id, description, file_path,
              user["email"], user["username"], contact, user["address"], status,
              "", None), commit=True)
        
        # item_id is now the actual ID from cur.lastrowid
        
        # Create notification for report submission
        message = f"📋 Your {report_type.lower()} report for '{item_name}' has been submitted successfully and is pending admin review."
        query("INSERT INTO notifications (user_id, item_id, message) VALUES (%s, %s, %s)",
              (uid, item_id, message), commit=True)

        return redirect(url_for("my_reports"))

    return render_template("report_item.html", user=user, stations=stations)

# ─────────────────────────────────────────────
#  EDIT REPORT
# ─────────────────────────────────────────────
@app.route("/edit_report/<int:item_id>", methods=["GET", "POST"])
def edit_report(item_id):
    if session.get("role") != "user":
        return redirect(url_for("home"))
    uid  = session["user_id"]
    user = query("SELECT * FROM users WHERE id=%s", (uid,), fetchone=True)
    item = query("SELECT * FROM items WHERE id=%s AND user_id=%s", (item_id, uid), fetchone=True)
    if not item:
        flash("Report not found.", "error")
        return redirect(url_for("my_reports"))
    if item["status"] == "Approved":
        flash("Cannot edit approved reports.", "error")
        return redirect(url_for("my_reports"))

    stations = query("SELECT * FROM police_stations ORDER BY station_name")

    if request.method == "POST":
        report_type     = request.form.get("report_type", "")
        item_name       = request.form.get("item_name", "").strip()
        item_category   = request.form.get("item_category", "")
        item_date       = request.form.get("item_date", "")
        item_location   = request.form.get("item_location", "").strip()
        police_station  = request.form.get("police_station", "").strip()
        description     = request.form.get("description", "").strip()
        contact         = request.form.get("contact", "").strip()

        if not all([report_type, item_name, item_category, item_date, item_location, police_station]):
            flash("Please fill all required fields.", "error")
            return redirect(request.url)

        file_path = item["file_path"]  # keep existing
        file = request.files.get("file")
        if file and file.filename:
            fname = secure_filename(f"{item_id}_{int(time.time())}_{file.filename}")
            abs_path = os.path.join(app.config["UPLOAD_FOLDER"], fname)
            file.save(abs_path)
            file_path = f"uploads/{fname}"

        station_id = match_station(police_station)

        query("""
            UPDATE items SET
                report_type=%s, item_name=%s, item_category=%s, item_date=%s,
                item_location=%s, police_station=%s, station_id=%s, description=%s,
                file_path=%s, reporter_contact=%s
            WHERE id=%s AND user_id=%s
        """, (report_type, item_name, item_category, item_date, item_location,
              police_station, station_id, description, file_path, contact, item_id, uid), commit=True)

        flash("Report updated successfully!", "success")
        return redirect(url_for("my_reports"))

    return render_template("report_item.html", user=user, stations=stations, edit_item=item)

# ─────────────────────────────────────────────
#  MY REPORTS (all roles)
# ─────────────────────────────────────────────
@app.route("/reports")
def my_reports():
    if "user_id" not in session:
        return redirect(url_for("login"))
    role   = session["role"]
    search = request.args.get("q", "").strip()
    rtype  = request.args.get("type", "")
    status = request.args.get("status", "")
    category = request.args.get("category", "")

    if role == "user":
        uid    = session["user_id"]
        base   = "SELECT * FROM items WHERE user_id=%s"
        params = [uid]
    elif role == "admin":
        base   = "SELECT i.*, u.username AS reporter_name FROM items i LEFT JOIN users u ON i.user_id=u.id WHERE 1=1"
        params = []
    else:  # police branch
        sid    = session.get("station_id")
        base   = "SELECT i.*, u.username AS reporter_name FROM items i LEFT JOIN users u ON i.user_id=u.id WHERE i.station_id=%s"
        params = [sid]

    if search:
        if role == "user":
            base += " AND (item_name LIKE %s OR item_location LIKE %s OR police_station LIKE %s OR REPLACE(status, '_', ' ') LIKE %s OR report_type LIKE %s)"
            params += [f"%{search}%", f"%{search}%", f"%{search}%", f"%{search}%", f"%{search}%"]
        else:
            base += " AND (i.item_name LIKE %s OR i.item_location LIKE %s OR i.police_station LIKE %s OR u.username LIKE %s OR i.reporter_name LIKE %s OR i.reporter_contact LIKE %s OR REPLACE(i.status, '_', ' ') LIKE %s OR i.report_type LIKE %s)"
            params += [f"%{search}%", f"%{search}%", f"%{search}%", f"%{search}%", f"%{search}%", f"%{search}%", f"%{search}%", f"%{search}%"]
    if rtype:
        base += " AND report_type=%s";  params.append(rtype)
    if status:
        base += " AND status=%s";       params.append(status)
    if category:
        base += " AND item_category=%s"; params.append(category)

    base += " ORDER BY created_at DESC"
    reports = query(base, tuple(params))
    return render_template("my_reports.html", reports=reports,
                           search=search, rtype=rtype, status_filter=status, category_filter=category)

# ─────────────────────────────────────────────
#  UPDATE STATUS
# ─────────────────────────────────────────────
@app.route("/status/<int:item_id>", methods=["POST"])
def update_status(item_id):
    if "user_id" not in session:
        return redirect(url_for("login"))
    role       = session["role"]
    new_status = request.form.get("status", "")
    note       = request.form.get("note", "").strip()

    allowed_transitions = {
        "admin":  ["Approved", "Admin_Rejected", "Closed"],
        "police": ["Investigating", "Item_Found", "Owner_Found", "Not_Found", "Closed", "Claimed"]
    }

    if role not in allowed_transitions or new_status not in allowed_transitions[role]:
        flash("Invalid status transition.", "error")
        return redirect(url_for("my_reports"))

    # Get item details for notification
    item = query("SELECT user_id, item_name, report_type, status FROM items WHERE id=%s", (item_id,), fetchone=True)
    if not item:
        flash("Report not found.", "error")
        return redirect(url_for("my_reports"))
    
    # NEW: Prevent status updates if already claimed
    if item["status"] == "Claimed":
        flash("This case is already claimed and closed.", "error")
        return redirect(url_for("view_report", item_id=item_id))

    if role == "admin":
        if new_status == "Approved":
            item_full = query("SELECT * FROM items WHERE id=%s", (item_id,), fetchone=True)
            if item_full and not item_full["station_id"]:
                sid = match_station(item_full["police_station"])
                query("UPDATE items SET station_id=%s WHERE id=%s", (sid, item_id), commit=True)
        
        query("UPDATE items SET status=%s, admin_note=%s WHERE id=%s",
              (new_status, note, item_id), commit=True)
        
        # Admin Notification
        message = f"📋 Status Update: Your {item['report_type'].lower()} report for '{item['item_name']}' is now {new_status.replace('_', ' ')}."
        if new_status == "Approved":
            message = f"✅ Your {item['report_type'].lower()} report for '{item['item_name']}' has been approved and sent to the police station."

    else:  # police
        query("UPDATE items SET status=%s WHERE id=%s", (new_status, item_id), commit=True)
        # Police Notification
        message = f"🚔 Police Update: Your {item['report_type'].lower()} case for '{item['item_name']}' is now {new_status.replace('_', ' ')}."
        if new_status == "Item_Found":
            message = f"🎉 Great news! Your lost item '{item['item_name']}' has been found. Contact the station to collect it."
        elif new_status == "Owner_Found":
            message = f"✅ The owner of the found item '{item['item_name']}' has been identified and contacted. Thank you for your report and service to the community!"

    query("INSERT INTO notifications (user_id, item_id, message) VALUES (%s, %s, %s)",
          (item["user_id"], item_id, message), commit=True)
        
    if role == "police" and new_status == "Claimed":
        return redirect(url_for('view_report', item_id=item_id))

    flash("Status updated successfully.", "success")
    return redirect(url_for("view_report", item_id=item_id))


# ─────────────────────────────────────────────
#  POLICE — PROCESS CLAIM
# ─────────────────────────────────────────────
@app.route("/report/claim/<int:item_id>", methods=["POST"])
def process_claim(item_id):
    if session.get("role") != "police":
        return redirect(url_for("home"))
    
    sid = session.get("station_id")
    item = query("SELECT * FROM items WHERE id=%s AND station_id=%s", (item_id, sid), fetchone=True)
    if not item:
        flash("Unauthorized or report not found.", "error")
        return redirect(url_for("my_reports"))
        
    if item["status"] == "Claimed":
        flash("Item is already marked as claimed.", "error")
        return redirect(url_for("view_report", item_id=item_id))

    name    = request.form.get("claimant_name", "").strip()
    contact = request.form.get("claimant_contact", "").strip()
    address = request.form.get("claimant_address", "").strip()
    
    if not name or not contact:
        flash("Claimant name and contact are required.", "error")
        return redirect(url_for("view_report", item_id=item_id))

    # Handle Claimant Photo
    photo_path = None
    file = request.files.get("claimant_photo")
    if file and file.filename != "" and allowed_file(file.filename):
        # Create claims subfolder
        claims_dir = os.path.join(app.config["UPLOAD_FOLDER"], "claims")
        os.makedirs(claims_dir, exist_ok=True)
        
        ext = file.filename.rsplit(".", 1)[1].lower()
        filename = f"claim_{item_id}_{int(time.time())}.{ext}"
        file.save(os.path.join(claims_dir, filename))
        photo_path = f"uploads/claims/{filename}"

    # Update Items Table
    query("""
        UPDATE items 
        SET status='Claimed', 
            claimant_name=%s, 
            claimant_contact=%s, 
            claimant_address=%s, 
            claimant_photo=%s, 
            claimed_at=CURRENT_TIMESTAMP 
        WHERE id=%s
    """, (name, contact, address, photo_path, item_id), commit=True)
    
    # Persist in claimed_records table (SURVIVES DELETION)
    query("""
        INSERT INTO claimed_records 
        (item_id, report_type, item_name, item_category, claimant_name, claimant_contact, 
         claimant_address, claimant_photo, station_id, user_id)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """, (item_id, item["report_type"], item["item_name"], item["item_category"], name, contact, 
          address, photo_path, sid, item["user_id"]), commit=True)
    
    # Notify User
    message = f"✅ SUCCESS: Your {item['report_type'].lower()} item '{item['item_name']}' has been officially claimed and collected by {name}."
    query("INSERT INTO notifications (user_id, item_id, message) VALUES (%s, %s, %s)",
          (item["user_id"], item_id, message), commit=True)
          
    flash("Item successfully marked as Claimed.", "success")
    return redirect(url_for("view_report", item_id=item_id))

# ─────────────────────────────────────────────
#  API: GET REPORT DETAILS
# ─────────────────────────────────────────────
@app.route("/api/report/<int:item_id>")
def get_report_details(item_id):
    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    role = session["role"]
    
    if role == "user":
        uid = session["user_id"]
        item = query("SELECT * FROM items WHERE id=%s AND user_id=%s", (item_id, uid), fetchone=True)
    elif role == "admin":
        item = query("SELECT i.*, u.username AS reporter_name, u.email AS reporter_email, u.contact AS reporter_contact FROM items i LEFT JOIN users u ON i.user_id=u.id WHERE i.id=%s", (item_id,), fetchone=True)
    else:  # police
        sid = session.get("station_id")
        item = query("SELECT i.*, u.username AS reporter_name, u.email AS reporter_email, u.contact AS reporter_contact FROM items i LEFT JOIN users u ON i.user_id=u.id WHERE i.id=%s AND i.station_id=%s", (item_id, sid), fetchone=True)
    
    if not item:
        return jsonify({"error": "Report not found"}), 404
    
    # Format the data for the modal
    data = {
        "id": item["id"],
        "type": item["report_type"],
        "status": item["status"],
        "name": item["item_name"],
        "category": item["item_category"],
        "date": item["item_date"].strftime("%Y-%m-%d") if item["item_date"] else "N/A",
        "location": item["item_location"],
        "station": item["police_station"],
        "description": item["description"],
        "file_path": item["file_path"],
        "admin_note": item["admin_note"],
        "role": role,
        "claimant_name": item.get("claimant_name"),
        "claimant_contact": item.get("claimant_contact"),
        "claimant_address": item.get("claimant_address"),
        "claimant_photo": item.get("claimant_photo"),
        "claimed_at": item["claimed_at"].strftime("%B %d, %Y at %H:%M") if item.get("claimed_at") else None
    }
    
    # Add reporter info for admin/police
    if role != "user":
        data["reporter_name"] = item["reporter_name"]
        data["reporter_email"] = item["reporter_email"] 
        data["reporter_contact"] = item["reporter_contact"]
    
    return jsonify(data)

# ─────────────────────────────────────────────
#  VIEW REPORT (FULL PAGE)
# ─────────────────────────────────────────────
@app.route("/report/view/<int:item_id>")
def view_report(item_id):
    if "user_id" not in session:
        return redirect(url_for("login"))
    
    role = session["role"]
    uid  = session.get("user_id")
    sid  = session.get("station_id")
    
    # Unified query to join with users table for reporter info
    q = """
        SELECT i.*, u.username AS reporter_name, u.email AS reporter_email, 
               u.contact AS reporter_contact, u.address AS reporter_address 
        FROM items i 
        LEFT JOIN users u ON i.user_id = u.id 
        WHERE i.id = %s
    """
    params = [item_id]
    
    if role == "user":
        q += " AND i.user_id = %s"
        params.append(uid)
    elif role == "police":
        q += " AND i.station_id = %s"
        params.append(sid)
    # admin sees all (no extra WHERE)
    
    item = query(q, tuple(params), fetchone=True)
    
    if not item:
        flash("Report not found or access denied.", "error")
        return redirect(url_for("my_reports"))
    
    return render_template("view_report.html", item=item)

# ─────────────────────────────────────────────
#  DELETE
# ─────────────────────────────────────────────
@app.route("/delete/<int:item_id>")
def delete_report(item_id):
    if "user_id" not in session:
        return redirect(url_for("login"))
    role = session["role"]
    uid  = session["user_id"]
    if role == "user":
        query("DELETE FROM items WHERE id=%s AND user_id=%s",
              (item_id, uid), commit=True)
    elif role == "admin":
        query("DELETE FROM items WHERE id=%s", (item_id,), commit=True)
    flash("Report deleted.", "success")
    return redirect(url_for("my_reports"))

# ─────────────────────────────────────────────
#  ADMIN — MANAGE USERS
# ─────────────────────────────────────────────
@app.route("/users")
def manage_users():
    if session.get("role") != "admin":
        return redirect(url_for("home"))
    search = request.args.get("q", "").strip()
    if search:
        users = query("SELECT * FROM users WHERE username LIKE %s OR email LIKE %s ORDER BY created_at DESC",
                      (f"%{search}%", f"%{search}%"))
    else:
        users = query("SELECT * FROM users ORDER BY created_at DESC")
    for u in users:
        u["report_count"] = scalar("SELECT COUNT(*) FROM items WHERE user_id=%s", (u["id"],))
        u["last_report"]  = query("SELECT created_at FROM items WHERE user_id=%s ORDER BY created_at DESC LIMIT 1",
                                  (u["id"],), fetchone=True)
    return render_template("manage_users.html", users=users, search=search)


@app.route("/users/<int:uid>")
def view_user(uid):
    if session.get("role") != "admin":
        return redirect(url_for("home"))

    user = query("SELECT * FROM users WHERE id=%s", (uid,), fetchone=True)
    if not user:
        flash("User not found.", "error")
        return redirect(url_for("manage_users"))

    stats = {
        "total": scalar("SELECT COUNT(*) FROM items WHERE user_id=%s", (uid,)),
        "lost": scalar("SELECT COUNT(*) FROM items WHERE user_id=%s AND report_type='Lost'", (uid,)),
        "found": scalar("SELECT COUNT(*) FROM items WHERE user_id=%s AND report_type='Found'", (uid,)),
        "resolved": scalar("SELECT COUNT(*) FROM items WHERE user_id=%s AND status IN ('Found','Closed','Not_Found')", (uid,)),
    }
    last_report = query("SELECT created_at, item_name, status FROM items WHERE user_id=%s ORDER BY created_at DESC LIMIT 1",
                        (uid,), fetchone=True)
    recent_reports = query("SELECT item_name, report_type, status, created_at FROM items WHERE user_id=%s ORDER BY created_at DESC LIMIT 5",
                           (uid,))

    return render_template("user_detail.html", user=user, stats=stats, last_report=last_report, recent_reports=recent_reports)


@app.route("/users/delete/<int:uid>")
def delete_user(uid):
    if session.get("role") != "admin":
        return redirect(url_for("home"))
    u = query("SELECT username FROM users WHERE id=%s", (uid,), fetchone=True)
    query("DELETE FROM users WHERE id=%s", (uid,), commit=True)
    flash(f"User '{u['username'] if u else uid}' removed.", "success")
    return redirect(url_for("manage_users"))



# ─────────────────────────────────────────────
#  ADMIN — MANAGE STATIONS
# ─────────────────────────────────────────────
@app.route("/admin/stations")
def manage_stations():
    if session.get("role") != "admin":
        return redirect(url_for("home"))
    stations = query("""
        SELECT ps.*, COUNT(i.id) AS total_cases,
               SUM(i.status='Approved') AS open_cases,
               SUM(i.status='Item_Found') AS found_cases
        FROM police_stations ps
        LEFT JOIN items i ON i.station_id = ps.id
        GROUP BY ps.id ORDER BY total_cases DESC
    """)
    return render_template("manage_stations.html", stations=stations)

# ─────────────────────────────────────────────
#  PROFILE
# ─────────────────────────────────────────────
@app.route("/profile")
def profile():
    if session.get("role") != "user":
        return redirect(url_for("home"))
    uid  = session["user_id"]
    user = query("SELECT * FROM users WHERE id=%s", (uid,), fetchone=True)
    stats = {
        "total":    scalar("SELECT COUNT(*) FROM items WHERE user_id=%s", (uid,)),
        "lost":     scalar("SELECT COUNT(*) FROM items WHERE user_id=%s AND report_type='Lost'", (uid,)),
        "found":    scalar("SELECT COUNT(*) FROM items WHERE user_id=%s AND report_type='Found'", (uid,)),
        "resolved": scalar("SELECT COUNT(*) FROM items WHERE user_id=%s AND status IN ('Item_Found','Closed','Not_Found')", (uid,)),
    }
    return render_template("profile.html", user=user, stats=stats)


@app.route("/profile/edit", methods=["POST"])
def edit_profile():
    if session.get("role") != "user":
        return redirect(url_for("home"))
    uid = session["user_id"]
    query("UPDATE users SET address=%s, contact=%s WHERE id=%s",
          (request.form.get("address",""), request.form.get("contact",""), uid), commit=True)
    flash("Profile updated.", "success")
    return redirect(url_for("profile"))

@app.route("/profile/password", methods=["POST"])
def change_password():
    if session.get("role") != "user":
        return redirect(url_for("home"))
    
    uid = session["user_id"]
    current_pass = request.form.get("current_password")
    new_pass = request.form.get("new_password")
    confirm_pass = request.form.get("confirm_password")
    
    if new_pass != confirm_pass:
        flash("New passwords do not match.", "error")
        return redirect(url_for("profile"))
        
    user = query("SELECT id FROM users WHERE id=%s AND password=%s", (uid, current_pass), fetchone=True)
    if not user:
        flash("Incorrect current password.", "error")
        return redirect(url_for("profile"))
        
    query("UPDATE users SET password=%s WHERE id=%s", (new_pass, uid), commit=True)
    flash("Password securely updated.", "success")
    return redirect(url_for("profile"))

# ─────────────────────────────────────────────
#  NOTIFICATIONS
# ─────────────────────────────────────────────
@app.route("/notifications")
def notifications():
    if session.get("role") != "user":
        return redirect(url_for("home"))
    uid = session["user_id"]
    
    # Get notifications for this user
    notifs = query("""
        SELECT n.*, i.item_name, i.report_type 
        FROM notifications n 
        JOIN items i ON n.item_id = i.id 
        WHERE n.user_id=%s 
        ORDER BY n.created_at DESC
    """, (uid,))
    
    # Mark all as read
    query("UPDATE notifications SET is_read=TRUE WHERE user_id=%s AND is_read=FALSE", (uid,), commit=True)
    
    return render_template("notifications.html", notifications=notifs)

@app.route("/notifications/count")
def notification_count():
    if session.get("role") != "user":
        return jsonify({"count": 0})
    uid = session["user_id"]
    count = scalar("SELECT COUNT(*) FROM notifications WHERE user_id=%s AND is_read=FALSE", (uid,))
    return jsonify({"count": count or 0})



# ─────────────────────────────────────────────
#  CLAIM HISTORY (Persistent)
# ─────────────────────────────────────────────
@app.route("/claim_history")
def claim_history():
    if "user_id" not in session:
        return redirect(url_for("login"))
    
    role = session["role"]
    if role != "police":
        flash("Access Denied: Claim History is restricted to police stations.", "error")
        return redirect(url_for("home"))
    
    search = request.args.get("q", "").strip()
    rtype = request.args.get("type", "")
    
    if role == "admin":
        sql = "SELECT * FROM claimed_records WHERE 1=1"
        params = []
    else:
        sql = "SELECT * FROM claimed_records WHERE station_id=%s"
        params = [session.get("station_id")]
        
    if search:
        sql += " AND (claimant_name LIKE %s OR item_name LIKE %s OR claimant_contact LIKE %s)"
        params += [f"%{search}%", f"%{search}%", f"%{search}%"]
        
    if rtype:
        sql += " AND report_type=%s"
        params.append(rtype)
        
    sql += " ORDER BY claimed_at DESC"
    records = query(sql, tuple(params))
    
    return render_template("claim_history.html", records=records, search=search, rtype=rtype)
@app.route("/api/claim_record/delete/<int:record_id>", methods=["POST"])
def delete_claim_record(record_id):
    if "user_id" not in session or session["role"] not in ["admin", "police"]:
        return jsonify({"error": "Unauthorized"}), 401

    if session["role"] == "police":
        record = query("SELECT id FROM claimed_records WHERE id=%s AND station_id=%s",
                       (record_id, session.get("station_id")), fetchone=True)
    else:
        record = query("SELECT id FROM claimed_records WHERE id=%s", (record_id,), fetchone=True)

    if not record:
        return jsonify({"error": "Record not found"}), 404

    query("DELETE FROM claimed_records WHERE id=%s", (record_id,), commit=True)
    return jsonify({"success": True})


@app.route("/api/claim_record/<int:record_id>")
def get_claim_record(record_id):
    if session.get("role") != "police":
        return jsonify({"error": "Unauthorized"}), 403
    
    sql = "SELECT * FROM claimed_records WHERE id=%s"
    params = [record_id]
    
    if session["role"] == "police":
        sql += " AND station_id=%s"
        params.append(session.get("station_id"))
        
    record = query(sql, tuple(params), fetchone=True)
    if not record:
        return jsonify({"error": "Record not found"}), 404
    
    # Format date
    record["claimed_at_formatted"] = record["claimed_at"].strftime("%B %d, %Y at %H:%M")
    return jsonify(record)


# ─────────────────────────────────────────────
#  CONTEXT PROCESSOR
# ─────────────────────────────────────────────
@app.context_processor
def inject_globals():
    return {"now": datetime.now()}

# ─────────────────────────────────────────────
#  RUN
# ─────────────────────────────────────────────
if __name__ == "__main__":
    app.run(debug=True, port=5000)