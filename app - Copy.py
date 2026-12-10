"""Kalika Setu (ಕಲಿಕಾ ಸೇತು) - learning platform for Class 4-5 students.
Run:  python app.py   then open http://127.0.0.1:5000
"""
import os
import json
import time
import secrets
import functools
from datetime import date, datetime

from flask import (Flask, render_template, request, redirect, url_for, session, flash,
                   jsonify, abort, send_from_directory, g)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

import db

BASE = os.path.dirname(os.path.abspath(__file__))
PDF_DIR = os.path.join(BASE, "uploads", "pdf")
AUDIO_DIR = os.path.join(BASE, "uploads", "audio")
os.makedirs(PDF_DIR, exist_ok=True)
os.makedirs(AUDIO_DIR, exist_ok=True)
AUDIO_EXT = {"mp3", "m4a", "wav", "ogg", "webm", "aac"}

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY", "change-this-secret-key-before-real-use"),
    MAX_CONTENT_LENGTH=25 * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("HTTPS", "0") == "1",
)
app.teardown_appcontext(db.close_db)


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ---------------------------------------------------------------- security helpers
def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


@app.before_request
def check_csrf():
    if request.method == "POST":
        token = request.form.get("csrf") or request.headers.get("X-CSRF-Token")
        if not token or token != session.get("csrf"):
            if request.path.startswith("/api/"):
                return jsonify(error="csrf"), 400
            flash("ಪುಟ ಅವಧಿ ಮುಗಿದಿದೆ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ. / Page expired. Please try again.", "error")
            return redirect(request.referrer or url_for("index"))


@app.after_request
def headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "SAMEORIGIN"
    # Logged-in pages must never be stored by the browser or the service worker.
    if request.path not in ("/offline", "/install", "/manifest.json", "/sw.js") and not request.path.startswith("/static/"):
        resp.headers["Cache-Control"] = "no-store" if not request.path.startswith("/files/") else "private, max-age=3600"
    return resp


def current_user():
    if "user" in g:
        return g.user
    g.user = None
    if session.get("uid"):
        g.user = db.query("SELECT * FROM users WHERE id=?", (session["uid"],), one=True)
    return g.user


def login_required(role=None):
    def deco(f):
        @functools.wraps(f)
        def wrap(*a, **k):
            u = current_user()
            if not u:
                if request.path.startswith("/api/"):
                    return jsonify(error="login"), 401
                return redirect(url_for("login"))
            if role and u["role"] != role:
                if request.path.startswith("/api/"):
                    return jsonify(error="forbidden"), 403
                abort(403)
            return f(*a, **k)
        return wrap
    return deco


@app.context_processor
def inject():
    return dict(user=current_user(), lang=session.get("lang", "kn"), csrf_token=csrf_token)


def view_class():
    """Students see their own class. Teachers choose with ?class=4 or 5."""
    u = current_user()
    if u["role"] == "student":
        return u["class_no"]
    return 5 if request.values.get("class") == "5" else 4


FAILS = {}  # username -> (count, first_time) : very small login lock


# ---------------------------------------------------------------- basic pages
@app.route("/")
def index():
    u = current_user()
    if not u:
        return redirect(url_for("login"))
    return redirect(url_for("teacher_home" if u["role"] == "teacher" else "dashboard"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        count, first = FAILS.get(username, (0, time.time()))
        if time.time() - first > 600:
            count, first = 0, time.time()
        if count >= 5:
            flash("ತುಂಬಾ ಬಾರಿ ತಪ್ಪಾಗಿದೆ. 10 ನಿಮಿಷ ಕಾಯಿರಿ. / Too many wrong tries. Wait 10 minutes.", "error")
            return render_template("login.html")
        u = db.query("SELECT * FROM users WHERE username=?", (username,), one=True)
        if u and check_password_hash(u["password_hash"], request.form.get("password", "")):
            FAILS.pop(username, None)
            lang = session.get("lang", "kn")
            session.clear()
            session["uid"], session["lang"] = u["id"], lang
            return redirect(url_for("index"))
        FAILS[username] = (count + 1, first)
        flash("ಬಳಕೆದಾರ ಹೆಸರು ಅಥವಾ ಪಾಸ್‌ವರ್ಡ್ ತಪ್ಪಾಗಿದೆ. / Wrong username or password.", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    lang = session.get("lang", "kn")
    session.clear()
    session["lang"] = lang
    return redirect(url_for("login"))


@app.route("/lang/<code>")
def set_lang(code):
    if code in ("kn", "en"):
        session["lang"] = code
    ref = request.referrer or ""
    return redirect(ref if ref.startswith(request.host_url) else url_for("index"))


@app.errorhandler(403)
def err403(e):
    return render_template("message.html", kn="ಈ ಪುಟ ನಿಮಗಾಗಿ ಅಲ್ಲ.", en="This page is not for you."), 403


@app.errorhandler(404)
def err404(e):
    return render_template("message.html", kn="ಪುಟ ಸಿಗಲಿಲ್ಲ.", en="Page not found."), 404


@app.errorhandler(413)
def err413(e):
    return render_template("message.html", kn="ಫೈಲ್ ತುಂಬಾ ದೊಡ್ಡದಾಗಿದೆ (25 MB ಒಳಗೆ ಇರಲಿ).", en="File is too big (keep it under 25 MB)."), 413


# ---------------------------------------------------------------- PWA pages (public, no student data)
@app.route("/offline")
def offline():
    return render_template("offline.html")


@app.route("/install")
def install():
    return render_template("install.html")


@app.route("/sw.js")
def sw():
    resp = send_from_directory(os.path.join(BASE, "static"), "sw.js", mimetype="application/javascript")
    resp.headers["Service-Worker-Allowed"] = "/"
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.route("/manifest.json")
def manifest():
    return send_from_directory(os.path.join(BASE, "static"), "manifest.json", mimetype="application/manifest+json")


# ---------------------------------------------------------------- student pages
def student_att(sid):
    rows = db.query("SELECT att_date, status FROM attendance WHERE student_id=? ORDER BY att_date DESC", (sid,))
    present = sum(1 for r in rows if r["status"] == "P")
    pct = round(100 * present / len(rows)) if rows else None
    months = {}
    for r in rows:
        m = months.setdefault(r["att_date"][:7], [0, 0])
        m[0] += r["status"] == "P"
        m[1] += 1
    return dict(rows=rows, present=present, total=len(rows), pct=pct, months=sorted(months.items(), reverse=True),
                absent=[r["att_date"] for r in rows if r["status"] == "A"][:15])


def student_marks(sid):
    rows = db.query("""SELECT m.*, s.name_kn, s.name_en FROM marks m JOIN subjects s ON s.id=m.subject_id
                       WHERE m.student_id=? ORDER BY m.exam_date DESC, m.exam_name, s.id""", (sid,))
    exams = {}
    for r in rows:
        r["marks"], r["max_marks"] = float(r["marks"]), float(r["max_marks"])
        r["pct"] = round(100 * r["marks"] / r["max_marks"]) if r["max_marks"] else 0
        exams.setdefault((r["exam_name"], r["exam_date"]), []).append(r)
    out = []
    for (name, d), items in exams.items():
        tot, mx = sum(i["marks"] for i in items), sum(i["max_marks"] for i in items)
        out.append(dict(name=name, date=d, items=items, total=tot, max=mx, pct=round(100 * tot / mx) if mx else 0))
    return out


def student_attempts(sid):
    return db.query("""SELECT a.*, q.title_kn, q.title_en FROM quiz_attempts a JOIN quizzes q ON q.id=a.quiz_id
                       WHERE a.user_id=? ORDER BY a.id DESC LIMIT 15""", (sid,))


@app.route("/dashboard")
@login_required("student")
def dashboard():
    u = current_user()
    att, marks, attempts = student_att(u["id"]), student_marks(u["id"]), student_attempts(u["id"])
    return render_template("dashboard.html", att=att, marks=marks[:1], attempts=attempts[:3])


@app.route("/syllabus")
@login_required()
def syllabus():
    cls = view_class()
    subjects = db.query("SELECT * FROM subjects WHERE code<>'navodaya' ORDER BY id")
    by = {}
    for c in db.query("SELECT * FROM chapters WHERE class_no=? ORDER BY subject_id, ordr", (cls,)):
        by.setdefault(c["subject_id"], []).append(c)
    return render_template("syllabus.html", subjects=subjects, by=by, cls=cls)


@app.route("/chapter/<int:cid>")
@login_required()
def chapter(cid):
    c = db.query("""
        SELECT c.*, s.name_kn AS sn_kn, s.name_en AS sn_en, s.code
        FROM chapters c
        JOIN subjects s ON s.id = c.subject_id
        WHERE c.id = ?
    """, (cid,), one=True)

    if not c:
        abort(404)

    # Show only the quiz belonging to this particular lesson
    quizzes = db.query("""
        SELECT *
        FROM quizzes
        WHERE chapter_id = ?
        ORDER BY id
    """, (cid,))

    # PDF books for this class and subject
    books = db.query("""
        SELECT *
        FROM resources
        WHERE class_no = ? AND subject_id = ?
    """, (c["class_no"], c["subject_id"]))

    return render_template(
        "chapter.html",
        c=c,
        quizzes=quizzes,
        books=books
    )



@app.route("/quizzes")
@login_required()
def quizzes():
    cls = view_class()

    items = db.query("""
        SELECT q.*, s.name_kn AS sn_kn, s.name_en AS sn_en,
               (SELECT COUNT(*) FROM questions
                WHERE quiz_id = q.id) AS n
        FROM quizzes q
        JOIN subjects s ON s.id = q.subject_id
        WHERE q.class_no = ?
          AND q.kind IN ('chapter', 'full')
        ORDER BY
            CASE WHEN q.kind = 'full' THEN 1 ELSE 0 END,
            q.id
    """, (cls,))

    return render_template(
        "quizzes.html",
        items=items,
        cls=cls
    )



@app.route("/navodaya")
@login_required()
def navodaya():
    sub = db.query("SELECT * FROM subjects WHERE code='navodaya'", one=True)
    chapters = db.query("SELECT * FROM chapters WHERE subject_id=? ORDER BY ordr", (sub["id"],))
    mocks = db.query("""SELECT q.*, (SELECT COUNT(*) FROM questions WHERE quiz_id=q.id) n FROM quizzes q
                        WHERE q.kind='navodaya' ORDER BY q.id""")
    books = db.query("SELECT * FROM resources WHERE subject_id=?", (sub["id"],))
    return render_template("navodaya.html", chapters=chapters, mocks=mocks, books=books)


@app.route("/quiz/<int:qid>")
@login_required("student")
def quiz(qid):
    qz = db.query("SELECT * FROM quizzes WHERE id=?", (qid,), one=True)
    if not qz:
        abort(404)
    questions = db.query("SELECT id,section,q_kn,q_en,o1,o2,o3,o4 FROM questions WHERE quiz_id=? ORDER BY id", (qid,))
    return render_template("quiz.html", qz=qz, questions=questions)


def grade(quiz_id, answers):
    qs = db.query("SELECT id, correct FROM questions WHERE quiz_id=?", (quiz_id,))
    return sum(1 for q in qs if answers.get(str(q["id"])) == q["correct"]), len(qs)


@app.route("/api/quiz/submit", methods=["POST"])
@login_required("student")
def api_quiz_submit():
    """Receives quiz answers. Safe to call many times with the same client_uuid (no double saving)."""
    d = request.get_json(silent=True) or {}
    cu, qid, ans = str(d.get("client_uuid", ""))[:64], d.get("quiz_id"), d.get("answers")
    if not cu or not isinstance(qid, int) or not isinstance(ans, dict):
        return jsonify(error="invalid"), 422
    if not db.query("SELECT id FROM quizzes WHERE id=?", (qid,), one=True):
        return jsonify(error="invalid"), 422
    clean = {str(k): v for k, v in ans.items() if str(k).isdigit() and isinstance(v, int) and 1 <= v <= 4}
    uid = current_user()["id"]
    old = db.query("SELECT id, user_id FROM quiz_attempts WHERE client_uuid=?", (cu,), one=True)
    if old:
        if old["user_id"] != uid:
            return jsonify(error="invalid"), 422
        return jsonify(ok=True, duplicate=True, attempt_id=old["id"], url=url_for("result", attempt_id=old["id"]))
    score, total = grade(qid, clean)
    aid = db.execute("""INSERT INTO quiz_attempts(client_uuid,user_id,quiz_id,score,total,answers_json,taken_at,submitted_at)
                        VALUES (?,?,?,?,?,?,?,?)""",
                     (cu, uid, qid, score, total, json.dumps(clean), str(d.get("taken_at", now()))[:19], now()))
    return jsonify(ok=True, attempt_id=aid, score=score, total=total, url=url_for("result", attempt_id=aid))


@app.route("/result/<int:attempt_id>")
@login_required()
def result(attempt_id):
    a = db.query("SELECT a.*, q.title_kn, q.title_en, q.kind FROM quiz_attempts a JOIN quizzes q ON q.id=a.quiz_id WHERE a.id=?",
                 (attempt_id,), one=True)
    u = current_user()
    if not a or (u["role"] == "student" and a["user_id"] != u["id"]):
        abort(404)
    ans = json.loads(a["answers_json"])
    qs = db.query("SELECT * FROM questions WHERE quiz_id=? ORDER BY id", (a["quiz_id"],))
    sections = {}
    for q in qs:
        q["mine"] = ans.get(str(q["id"]))
        q["ok"] = q["mine"] == q["correct"]
        s = sections.setdefault(q["section"], [0, 0])
        s[0] += q["ok"]
        s[1] += 1
    return render_template("result.html", a=a, qs=qs, sections=sections)


@app.route("/marks")
@login_required("student")
def marks():
    return render_template("marks.html", exams=student_marks(current_user()["id"]))


@app.route("/attendance")
@login_required("student")
def attendance():
    return render_template("attendance.html", att=student_att(current_user()["id"]))


@app.route("/resources")
@login_required()
def resources():
    u = current_user()
    sql = """SELECT r.*, s.name_kn sn_kn, s.name_en sn_en FROM resources r JOIN subjects s ON s.id=r.subject_id"""
    if u["role"] == "student":
        items = db.query(sql + " WHERE r.class_no=? OR s.code='navodaya' ORDER BY r.id DESC", (u["class_no"],))
    else:
        items = db.query(sql + " ORDER BY r.id DESC")
    subjects = db.query("SELECT * FROM subjects ORDER BY id")
    return render_template("resources.html", items=items, subjects=subjects)


@app.route("/files/pdf/<int:rid>")
@login_required()
def file_pdf(rid):
    r = db.query("SELECT * FROM resources WHERE id=?", (rid,), one=True)
    if not r:
        abort(404)
    return send_from_directory(PDF_DIR, r["filename"], mimetype="application/pdf")


@app.route("/files/audio/<path:name>")
@login_required()
def file_audio(name):
    return send_from_directory(AUDIO_DIR, name)


# ---------------------------------------------------------------- teacher pages
def class_students(cls):
    return db.query("SELECT * FROM users WHERE role='student' AND class_no=? ORDER BY name", (cls,))


def valid_date(s):
    try:
        datetime.strptime(s, "%Y-%m-%d")
        return s
    except (ValueError, TypeError):
        return date.today().isoformat()


@app.route("/teacher")
@login_required("teacher")
def teacher_home():
    stats = []
    for cls in (4, 5):
        st = class_students(cls)
        ids = [s["id"] for s in st]
        pct = None
        if ids:
            marks_ = ",".join("?" * len(ids))
            r = db.query(f"SELECT status FROM attendance WHERE student_id IN ({marks_})", tuple(ids))
            pct = round(100 * sum(1 for x in r if x["status"] == "P") / len(r)) if r else None
        stats.append(dict(cls=cls, n=len(st), pct=pct))
    return render_template("teacher_home.html", stats=stats)


@app.route("/teacher/students", methods=["GET", "POST"])
@login_required("teacher")
def teacher_students():
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        name, pw = request.form.get("name", "").strip(), request.form.get("password", "")
        cls = 5 if request.form.get("class_no") == "5" else 4
        if not (username and name and len(pw) >= 6) or not username.replace("_", "").isalnum():
            flash("ಹೆಸರು, ಬಳಕೆದಾರ ಹೆಸರು (ಅಕ್ಷರ/ಅಂಕೆ) ಮತ್ತು 6+ ಅಕ್ಷರದ ಪಾಸ್‌ವರ್ಡ್ ನೀಡಿ. / Give a name, a username (letters/numbers) and a password of 6+ characters.", "error")
        elif db.query("SELECT id FROM users WHERE username=?", (username,), one=True):
            flash("ಈ ಬಳಕೆದಾರ ಹೆಸರು ಈಗಾಗಲೇ ಇದೆ. / This username already exists.", "error")
        else:
            db.execute("INSERT INTO users(role,username,password_hash,name,class_no,section,created_at) VALUES ('student',?,?,?,?,?,?)",
                       (username, generate_password_hash(pw), name, cls, request.form.get("section", "A")[:5], now()))
            flash("ವಿದ್ಯಾರ್ಥಿ ಸೇರಿಸಲಾಗಿದೆ. / Student added.", "ok")
        return redirect(url_for("teacher_students", **{"class": cls}))
    cls = view_class()
    return render_template("teacher_students.html", students=class_students(cls), cls=cls)


@app.route("/teacher/student/<int:sid>")
@login_required("teacher")
def teacher_student(sid):
    s = db.query("SELECT * FROM users WHERE id=? AND role='student'", (sid,), one=True)
    if not s:
        abort(404)
    return render_template("teacher_student.html", s=s, att=student_att(sid), exams=student_marks(sid), attempts=student_attempts(sid))


@app.route("/teacher/attendance", methods=["GET", "POST"])
@login_required("teacher")
def teacher_attendance():
    cls = view_class()
    day = valid_date(request.values.get("date"))
    students = class_students(cls)
    if request.method == "POST":
        for s in students:
            status = "P" if request.form.get(f"att_{s['id']}") == "P" else "A"
            db.execute("DELETE FROM attendance WHERE student_id=? AND att_date=?", (s["id"], day))
            db.execute("INSERT INTO attendance(student_id,att_date,status) VALUES (?,?,?)", (s["id"], day, status))
        flash("ಹಾಜರಾತಿ ಉಳಿಸಲಾಗಿದೆ. / Attendance saved.", "ok")
        return redirect(url_for("teacher_attendance", date=day, **{"class": cls}))
    existing = {r["student_id"]: r["status"] for r in db.query(
        "SELECT student_id, status FROM attendance WHERE att_date=?", (day,))}
    return render_template("teacher_attendance.html", students=students, cls=cls, day=day, existing=existing)


@app.route("/teacher/marks", methods=["GET", "POST"])
@login_required("teacher")
def teacher_marks():
    cls = view_class()
    subjects = db.query("SELECT * FROM subjects WHERE code<>'navodaya' ORDER BY id")
    students = class_students(cls)
    if request.method == "POST":
        exam = request.form.get("exam_name", "").strip()[:100]
        sub = request.form.get("subject_id", type=int)
        try:
            mx = float(request.form.get("max_marks", ""))
        except ValueError:
            mx = 0
        day = valid_date(request.form.get("exam_date"))
        if not exam or not sub or mx <= 0:
            flash("ಪರೀಕ್ಷೆಯ ಹೆಸರು, ವಿಷಯ ಮತ್ತು ಗರಿಷ್ಠ ಅಂಕ ನೀಡಿ. / Give exam name, subject and maximum marks.", "error")
        else:
            saved = 0
            for s in students:
                raw = request.form.get(f"m_{s['id']}", "").strip()
                if raw == "":
                    continue
                try:
                    val = float(raw)
                except ValueError:
                    continue
                if not 0 <= val <= mx:
                    flash(f"{s['name']}: ಅಂಕ 0 ರಿಂದ {mx:g} ಒಳಗೆ ಇರಲಿ. / marks must be between 0 and {mx:g}.", "error")
                    continue
                db.execute("DELETE FROM marks WHERE student_id=? AND subject_id=? AND exam_name=?", (s["id"], sub, exam))
                db.execute("INSERT INTO marks(student_id,subject_id,exam_name,marks,max_marks,exam_date,teacher_id) VALUES (?,?,?,?,?,?,?)",
                           (s["id"], sub, exam, val, mx, day, current_user()["id"]))
                saved += 1
            flash(f"{saved} ವಿದ್ಯಾರ್ಥಿಗಳ ಅಂಕ ಉಳಿಸಲಾಗಿದೆ. / Marks saved for {saved} students.", "ok")
        return redirect(url_for("teacher_marks", **{"class": cls}))
    return render_template("teacher_marks.html", students=students, subjects=subjects, cls=cls, today=date.today().isoformat())


@app.route("/teacher/resources", methods=["POST"])
@login_required("teacher")
def teacher_upload():
    f = request.files.get("file")
    title_kn, title_en = request.form.get("title_kn", "").strip(), request.form.get("title_en", "").strip()
    if not f or not f.filename.lower().endswith(".pdf") or not (title_kn or title_en):
        flash("PDF ಫೈಲ್ ಮತ್ತು ಶೀರ್ಷಿಕೆ ನೀಡಿ. / Choose a PDF file and give a title.", "error")
        return redirect(url_for("resources"))
    if f.read(5) != b"%PDF-":
        flash("ಇದು ಸರಿಯಾದ PDF ಅಲ್ಲ. / This is not a valid PDF.", "error")
        return redirect(url_for("resources"))
    f.seek(0)
    name = f"{secrets.token_hex(6)}_{secure_filename(f.filename) or 'file.pdf'}"
    f.save(os.path.join(PDF_DIR, name))
    db.execute("INSERT INTO resources(title_kn,title_en,class_no,subject_id,filename,uploaded_by,created_at) VALUES (?,?,?,?,?,?,?)",
               (title_kn or title_en, title_en or title_kn, 5 if request.form.get("class_no") == "5" else 4,
                request.form.get("subject_id", type=int), name, current_user()["id"], now()))
    flash("PDF ಸೇರಿಸಲಾಗಿದೆ. / PDF added.", "ok")
    return redirect(url_for("resources"))


@app.route("/teacher/resources/<int:rid>/delete", methods=["POST"])
@login_required("teacher")
def teacher_delete_resource(rid):
    r = db.query("SELECT * FROM resources WHERE id=?", (rid,), one=True)
    if r:
        try:
            os.remove(os.path.join(PDF_DIR, r["filename"]))
        except OSError:
            pass
        db.execute("DELETE FROM resources WHERE id=?", (rid,))
    return redirect(url_for("resources"))


@app.route("/teacher/chapter/<int:cid>/audio", methods=["POST"])
@login_required("teacher")
def teacher_audio(cid):
    f = request.files.get("file")
    ext = f.filename.rsplit(".", 1)[-1].lower() if f and "." in f.filename else ""
    if not f or ext not in AUDIO_EXT:
        flash("ಆಡಿಯೋ ಫೈಲ್ (mp3, m4a, wav, ogg) ಆಯ್ಕೆ ಮಾಡಿ. / Choose an audio file (mp3, m4a, wav, ogg).", "error")
    else:
        name = f"ch{cid}_{secrets.token_hex(4)}.{ext}"
        f.save(os.path.join(AUDIO_DIR, name))
        db.execute("UPDATE chapters SET audio_file=? WHERE id=?", (name, cid))
        flash("ಆಡಿಯೋ ಸೇರಿಸಲಾಗಿದೆ. / Audio added.", "ok")
    return redirect(url_for("chapter", cid=cid))


@app.route("/teacher/chapter/<int:cid>/audio/remove", methods=["POST"])
@login_required("teacher")
def teacher_audio_remove(cid):
    db.execute("UPDATE chapters SET audio_file=NULL WHERE id=?", (cid,))
    return redirect(url_for("chapter", cid=cid))


@app.route("/teacher/chapters/new", methods=["GET", "POST"])
@app.route("/teacher/chapters/<int:cid>/edit", methods=["GET", "POST"])
@login_required("teacher")
def teacher_chapter_form(cid=None):
    c = db.query("SELECT * FROM chapters WHERE id=?", (cid,), one=True) if cid else None
    subjects = db.query("SELECT * FROM subjects ORDER BY id")
    if request.method == "POST":
        f = {k: request.form.get(k, "").strip() for k in ("title_kn", "title_en", "body_kn", "body_en")}
        cls = 5 if request.form.get("class_no") == "5" else 4
        sub = request.form.get("subject_id", type=int)
        if not all(f.values()) or not sub:
            flash("ಎಲ್ಲಾ ಖಾಲಿ ಜಾಗಗಳನ್ನು ತುಂಬಿ. / Please fill every box.", "error")
            return render_template("chapter_form.html", c=dict(f, class_no=cls, subject_id=sub), subjects=subjects, cid=cid)
        if c:
            db.execute("UPDATE chapters SET class_no=?,subject_id=?,title_kn=?,title_en=?,body_kn=?,body_en=? WHERE id=?",
                       (cls, sub, f["title_kn"], f["title_en"], f["body_kn"], f["body_en"], cid))
        else:
            n = db.query("SELECT COUNT(*) n FROM chapters WHERE class_no=? AND subject_id=?", (cls, sub), one=True)["n"]
            cid = db.execute("INSERT INTO chapters(class_no,subject_id,ordr,title_kn,title_en,body_kn,body_en) VALUES (?,?,?,?,?,?,?)",
                             (cls, sub, n + 1, f["title_kn"], f["title_en"], f["body_kn"], f["body_en"]))
        flash("ಪಾಠ ಉಳಿಸಲಾಗಿದೆ. / Chapter saved.", "ok")
        return redirect(url_for("chapter", cid=cid))
    return render_template("chapter_form.html", c=c or {}, subjects=subjects, cid=cid)


if __name__ == "__main__":
    # host 0.0.0.0 lets phones on the same Wi-Fi open  http://<your-pc-ip>:5000
    app.run(host="0.0.0.0", port=5000, debug=os.environ.get("FLASK_DEBUG", "1") == "1")
