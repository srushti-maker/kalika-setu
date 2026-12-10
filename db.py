"""Database helper. Works with SQLite (default, zero setup) or MySQL.

Choose with an environment variable:   DB_TYPE=sqlite   (default)
                                        DB_TYPE=mysql    (needs MySQL running)
In SQL we write ? for values. For MySQL they are converted to %s automatically.
"""
import os
import sqlite3
from flask import g

DB_TYPE = os.environ.get("DB_TYPE", "sqlite").lower()
SQLITE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kalika_setu.db")
MYSQL = dict(
    host=os.environ.get("MYSQL_HOST", "localhost"),
    user=os.environ.get("MYSQL_USER", "root"),
    password=os.environ.get("MYSQL_PASSWORD", ""),
)
MYSQL_DB = os.environ.get("MYSQL_DB", "kalika_setu")


def connect():
    if DB_TYPE == "mysql":
        import mysql.connector
        return mysql.connector.connect(database=MYSQL_DB, charset="utf8mb4", **MYSQL)
    conn = sqlite3.connect(SQLITE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def get_db():
    if "db" not in g:
        g.db = connect()
    return g.db


def close_db(e=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def query(sql, args=(), one=False, conn=None):
    conn = conn or get_db()
    if DB_TYPE == "mysql":
        cur = conn.cursor(dictionary=True)
        cur.execute(sql.replace("?", "%s"), args)
        rows = cur.fetchall()
        cur.close()
    else:
        rows = [dict(r) for r in conn.execute(sql, args).fetchall()]
    if one:
        return rows[0] if rows else None
    return rows


def execute(sql, args=(), conn=None):
    conn = conn or get_db()
    if DB_TYPE == "mysql":
        cur = conn.cursor()
        cur.execute(sql.replace("?", "%s"), args)
        conn.commit()
        new_id = cur.lastrowid
        cur.close()
    else:
        cur = conn.execute(sql, args)
        conn.commit()
        new_id = cur.lastrowid
    return new_id


SCHEMA = [
    """CREATE TABLE users (
        id {PK}, role VARCHAR(10) NOT NULL, username VARCHAR(60) NOT NULL UNIQUE,
        password_hash VARCHAR(255) NOT NULL, name VARCHAR(120) NOT NULL,
        class_no INT NULL, section VARCHAR(5) NULL, created_at VARCHAR(19) NOT NULL)""",
    """CREATE TABLE subjects (
        id {PK}, code VARCHAR(20) NOT NULL UNIQUE, name_kn VARCHAR(100) NOT NULL,
        name_en VARCHAR(100) NOT NULL, icon VARCHAR(10) NOT NULL)""",
    """CREATE TABLE chapters (
        id {PK}, class_no INT NOT NULL, subject_id INT NOT NULL, ordr INT NOT NULL,
        title_kn VARCHAR(200) NOT NULL, title_en VARCHAR(200) NOT NULL,
        body_kn TEXT NOT NULL, body_en TEXT NOT NULL, audio_file VARCHAR(200) NULL)""",
    """CREATE TABLE quizzes (
        id {PK}, title_kn VARCHAR(200) NOT NULL, title_en VARCHAR(200) NOT NULL,
        kind VARCHAR(20) NOT NULL, class_no INT NOT NULL, subject_id INT NOT NULL)""",
    """CREATE TABLE questions (
        id {PK}, quiz_id INT NOT NULL, section VARCHAR(20) NOT NULL,
        q_kn TEXT NOT NULL, q_en TEXT NOT NULL,
        o1 VARCHAR(200) NOT NULL, o2 VARCHAR(200) NOT NULL,
        o3 VARCHAR(200) NOT NULL, o4 VARCHAR(200) NOT NULL, correct INT NOT NULL)""",
    """CREATE TABLE quiz_attempts (
        id {PK}, client_uuid VARCHAR(64) NOT NULL UNIQUE, user_id INT NOT NULL,
        quiz_id INT NOT NULL, score INT NOT NULL, total INT NOT NULL,
        answers_json TEXT NOT NULL, taken_at VARCHAR(19) NOT NULL, submitted_at VARCHAR(19) NOT NULL)""",
    """CREATE TABLE marks (
        id {PK}, student_id INT NOT NULL, subject_id INT NOT NULL, exam_name VARCHAR(100) NOT NULL,
        marks DECIMAL(6,2) NOT NULL, max_marks DECIMAL(6,2) NOT NULL,
        exam_date VARCHAR(10) NOT NULL, teacher_id INT NOT NULL)""",
    """CREATE TABLE attendance (
        id {PK}, student_id INT NOT NULL, att_date VARCHAR(10) NOT NULL,
        status VARCHAR(1) NOT NULL, UNIQUE (student_id, att_date))""",
    """CREATE TABLE resources (
        id {PK}, title_kn VARCHAR(200) NOT NULL, title_en VARCHAR(200) NOT NULL,
        class_no INT NOT NULL, subject_id INT NOT NULL, filename VARCHAR(200) NOT NULL,
        uploaded_by INT NOT NULL, created_at VARCHAR(19) NOT NULL)""",
]


def create_tables():
    """Used by init_db.py. Creates the database (MySQL) and all tables."""
    if DB_TYPE == "mysql":
        import mysql.connector
        root = mysql.connector.connect(**MYSQL)
        cur = root.cursor()
        cur.execute(f"DROP DATABASE IF EXISTS {MYSQL_DB}")
        cur.execute(f"CREATE DATABASE {MYSQL_DB} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        root.commit()
        root.close()
        pk, tail = "INT AUTO_INCREMENT PRIMARY KEY", " ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
    else:
        if os.path.exists(SQLITE_PATH):
            os.remove(SQLITE_PATH)
        pk, tail = "INTEGER PRIMARY KEY AUTOINCREMENT", ""
    conn = connect()
    cur = conn.cursor()
    for stmt in SCHEMA:
        cur.execute(stmt.replace("{PK}", pk) + tail)
    conn.commit()
    return conn
