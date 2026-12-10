"""Run once:  python init_db.py
Creates all tables and fills them with the starter syllabus, quizzes and demo users.
WARNING: running it again erases the database and starts fresh."""
from datetime import datetime, date, timedelta
from werkzeug.security import generate_password_hash
import db
import seed_data as S

now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
conn = db.create_tables()
E = lambda sql, a=(): db.execute(sql, a, conn=conn)
Q = lambda sql, a=(): db.query(sql, a, conn=conn)

subj = {}
for code, kn, en, icon in S.SUBJECTS:
    subj[code] = E("INSERT INTO subjects(code,name_kn,name_en,icon) VALUES (?,?,?,?)", (code, kn, en, icon))

order = {}
for cls, code, tkn, ten, bkn, ben in S.CHAPTERS:
    order[(cls, code)] = order.get((cls, code), 0) + 1
    E("INSERT INTO chapters(class_no,subject_id,ordr,title_kn,title_en,body_kn,body_en) VALUES (?,?,?,?,?,?,?)",
      (cls, subj[code], order[(cls, code)], tkn, ten, bkn, ben))

for tkn, ten, kind, cls, code, questions in S.QUIZZES:
    qid = E("INSERT INTO quizzes(title_kn,title_en,kind,class_no,subject_id) VALUES (?,?,?,?,?)",
            (tkn, ten, kind, cls, subj[code]))
    for q in questions:
        E("INSERT INTO questions(quiz_id,section,q_kn,q_en,o1,o2,o3,o4,correct) VALUES (?,?,?,?,?,?,?,?,?)",
          (qid, q[7], q[0], q[1], q[2], q[3], q[4], q[5], q[6]))

u, p, name = S.TEACHER
tid = E("INSERT INTO users(role,username,password_hash,name,class_no,section,created_at) VALUES ('teacher',?,?,?,NULL,NULL,?)",
        (u, generate_password_hash(p), name, now))
sids = []
for u, name, cls in S.STUDENTS:
    sids.append((E("INSERT INTO users(role,username,password_hash,name,class_no,section,created_at) VALUES ('student',?,?,?,?,'A',?)",
                   (u, generate_password_hash(S.STUDENT_PASSWORD), name, cls, now)), cls))

# Demo attendance (last 20 weekdays) and demo marks, so the pages are not empty.
days, d = [], date.today()
while len(days) < 20:
    if d.weekday() < 5:
        days.append(d)
    d -= timedelta(days=1)
for i, (sid, cls) in enumerate(sids):
    for j, day in enumerate(days):
        status = "A" if (j * 7 + i * 3) % 11 == 0 else "P"
        E("INSERT INTO attendance(student_id,att_date,status) VALUES (?,?,?)", (sid, day.isoformat(), status))
    for k, code in enumerate(["kannada", "english", "maths", "evs"]):
        E("INSERT INTO marks(student_id,subject_id,exam_name,marks,max_marks,exam_date,teacher_id) VALUES (?,?,?,?,?,?,?)",
          (sid, subj[code], "Unit Test 1", 14 + (i * 3 + k * 2) % 7, 20, days[10].isoformat(), tid))

conn.close()
print("Database ready.")
print("Teacher login : teacher1 / Teach@123")
print("Student logins: stu4a, stu4b, stu4c (Class 4) and stu5a, stu5b, stu5c (Class 5) / Learn@123")
print("Change these demo passwords before real use.")
