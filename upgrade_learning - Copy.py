
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "kalika_setu.db"

if not DB_PATH.exists():
    raise FileNotFoundError("kalika_setu.db was not found.")

conn = sqlite3.connect(DB_PATH)
conn.execute("PRAGMA foreign_keys = ON")

try:
    cursor = conn.cursor()

    # Check whether chapter_id already exists.
    columns = [
        row[1]
        for row in cursor.execute("PRAGMA table_info(quizzes)").fetchall()
    ]

    if "chapter_id" not in columns:
        cursor.execute("""
            ALTER TABLE quizzes
            ADD COLUMN chapter_id INTEGER
            REFERENCES chapters(id)
        """)
        print("Added chapter_id to quizzes.")
    else:
        print("chapter_id already exists.")

    # Indexes help the app find lesson quizzes faster.
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_quizzes_chapter
        ON quizzes(chapter_id)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_quizzes_class_kind
        ON quizzes(class_no, kind)
    """)

    conn.commit()
    print("Database upgrade completed successfully.")

except Exception:
    conn.rollback()
    raise

finally:
    conn.close()
