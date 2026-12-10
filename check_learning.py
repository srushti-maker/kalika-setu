
import sqlite3
from pathlib import Path

db_path = Path(__file__).parent / "kalika_setu.db"
conn = sqlite3.connect(db_path)
conn.row_factory = sqlite3.Row

print("\n========== DATABASE CHECK ==========")

for table in ["subjects", "chapters", "quizzes", "questions", "quiz_attempts"]:
    count = conn.execute(
        f"SELECT COUNT(*) FROM {table}"
    ).fetchone()[0]
    print(f"{table}: {count} records")

print("\n========== LESSONS ==========")

rows = conn.execute("""
    SELECT c.id, c.class_no, s.code,
           c.title_en, c.title_kn
    FROM chapters c
    JOIN subjects s ON s.id = c.subject_id
    ORDER BY c.class_no, s.code, c.ordr
""").fetchall()

for row in rows:
    print(
        f"ID: {row['id']} | Class: {row['class_no']} | "
        f"Subject: {row['code']} | {row['title_en']}"
    )

print("\n========== EXISTING QUIZZES ==========")

rows = conn.execute("""
    SELECT q.id, q.title_en, q.kind, q.class_no,
           s.code, q.chapter_id,
           COUNT(ques.id) AS question_count
    FROM quizzes q
    LEFT JOIN subjects s ON s.id = q.subject_id
    LEFT JOIN questions ques ON ques.quiz_id = q.id
    GROUP BY q.id
    ORDER BY q.class_no, q.id
""").fetchall()

for row in rows:
    print(
        f"ID: {row['id']} | Class: {row['class_no']} | "
        f"Subject: {row['code']} | Type: {row['kind']} | "
        f"Chapter: {row['chapter_id']} | "
        f"Questions: {row['question_count']} | {row['title_en']}"
    )

conn.close()
print("\nDatabase check completed.")
