
# Kalika Setu - Safe Learning and Quiz Setup
# Run: python populate_learning.py
# This script does NOT delete or reset your database.

import db
import seed_data as S

CORE_SUBJECTS = ["maths", "evs", "kannada", "english"]
QUESTIONS_PER_LESSON = 5
QUESTIONS_PER_FULL_TEST = 12


def add_chapter_id_column():
    """Add chapter_id only if it does not already exist."""
    if db.DB_TYPE == "mysql":
        columns = db.query("SHOW COLUMNS FROM quizzes")
        names = [c["Field"] for c in columns]
    else:
        columns = db.query("PRAGMA table_info(quizzes)")
        names = [c["name"] for c in columns]

    if "chapter_id" not in names:
        db.execute("ALTER TABLE quizzes ADD COLUMN chapter_id INT NULL")
        print("Added chapter_id column.")
    else:
        print("chapter_id column already exists.")


def get_subject_questions():
    """Use the existing bilingual questions from seed_data.py."""
    banks = {}

    for item in S.QUIZZES:
        title_kn, title_en, kind, class_no, subject, questions = item

        if subject not in CORE_SUBJECTS:
            continue

        # Keep the original four questions.
        bank = []
        for q in questions:
            bank.append((
                q[0], q[1], q[2], q[3], q[4], q[5], q[6], subject
            ))

        # Add one extra bilingual question for each class and subject.
        extra = {
            (4, "maths"): (
                "9 × 5 = ?", "9 × 5 = ?",
                "35", "40", "45", "50", 3, subject
            ),
            (4, "evs"): (
                "ಸಸ್ಯದ ಯಾವ ಭಾಗವು ನೀರನ್ನು ಹೀರಿಕೊಳ್ಳುತ್ತದೆ?",
                "Which part of a plant absorbs water?",
                "ಬೇರು / Root", "ಹೂವು / Flower",
                "ಎಲೆ / Leaf", "ಹಣ್ಣು / Fruit", 1, subject
            ),
            (4, "kannada"): (
                "'ಅ' ಯಾವ ಅಕ್ಷರ?",
                "What type of letter is 'ಅ'?",
                "ಸ್ವರ / Vowel", "ವ್ಯಂಜನ / Consonant",
                "ಸಂಖ್ಯೆ / Number", "ಪದ / Word", 1, subject
            ),
            (4, "english"): (
                "Choose the noun.",
                "Choose the noun.",
                "Run", "Beautiful", "School", "Quickly", 3, subject
            ),
            (5, "maths"): (
                "1/4 + 1/4 = ?", "1/4 + 1/4 = ?",
                "1/2", "1/4", "2/8", "1", 1, subject
            ),
            (5, "evs"): (
                "ಉಸಿರಾಡಲು ನಾವು ಯಾವ ಅಂಗವನ್ನು ಬಳಸುತ್ತೇವೆ?",
                "Which organs help us breathe?",
                "ಶ್ವಾಸಕೋಶ / Lungs", "ಹೃದಯ / Heart",
                "ಮೂತ್ರಪಿಂಡ / Kidneys", "ಮೆದುಳು / Brain", 1, subject
            ),
            (5, "kannada"): (
                "'ದೊಡ್ಡ' ಪದದ ವಿರುದ್ಧಾರ್ಥಕ ಪದ ಯಾವುದು?",
                "What is the opposite of 'ದೊಡ್ಡ' (big)?",
                "ಸಣ್ಣ", "ಉದ್ದ", "ಎತ್ತರ", "ದಪ್ಪ", 1, subject
            ),
            (5, "english"): (
                "What is the past tense of 'play'?",
                "What is the past tense of 'play'?",
                "Playing", "Played", "Plays", "Play", 2, subject
            ),
        }[(class_no, subject)]

        bank.append(extra)
        banks[(class_no, subject)] = bank

    return banks


def insert_questions(quiz_id, questions):
    """Insert only questions that are missing."""
    existing = db.query(
        "SELECT COUNT(*) AS total FROM questions WHERE quiz_id=?",
        (quiz_id,),
        one=True
    )
    already_added = existing["total"] if existing else 0

    for q in questions[already_added:]:
        db.execute("""
            INSERT INTO questions
            (quiz_id, section, q_kn, q_en, o1, o2, o3, o4, correct)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            quiz_id, q[7], q[0], q[1],
            q[2], q[3], q[4], q[5], q[6]
        ))


def create_lesson_quizzes(banks, subjects):
    chapters = db.query("""
        SELECT c.*, s.code AS subject_code
        FROM chapters c
        JOIN subjects s ON s.id = c.subject_id
        WHERE c.class_no IN (4, 5)
        ORDER BY c.class_no, c.ordr, c.id
    """)

    created = 0

    for chapter in chapters:
        subject = chapter["subject_code"]

        if subject not in CORE_SUBJECTS:
            continue

        class_no = chapter["class_no"]
        chapter_id = chapter["id"]
        bank = banks[(class_no, subject)]

        existing = db.query("""
            SELECT id FROM quizzes
            WHERE chapter_id=? AND kind='chapter'
            LIMIT 1
        """, (chapter_id,), one=True)

        if existing:
            quiz_id = existing["id"]
        else:
            title_kn = "ಪಾಠ ಅಭ್ಯಾಸ - " + chapter["title_kn"]
            title_en = "Lesson Practice - " + chapter["title_en"]

            quiz_id = db.execute("""
                INSERT INTO quizzes
                (title_kn, title_en, kind, class_no, subject_id, chapter_id)
                VALUES (?, ?, 'chapter', ?, ?, ?)
            """, (
                title_kn, title_en, class_no,
                chapter["subject_id"], chapter_id
            ))
            created += 1

        insert_questions(quiz_id, bank[:QUESTIONS_PER_LESSON])

    print("Lesson quizzes created:", created)


def create_full_tests(banks, subjects):
    created = 0

    maths_id = subjects["maths"]

    for class_no in (4, 5):
        for test_no in range(1, 7):
            title_kn = f"ಪೂರ್ಣ ಪಠ್ಯಕ್ರಮ ಪರೀಕ್ಷೆ {test_no}"
            title_en = f"Full Syllabus Test {test_no}"

            existing = db.query("""
                SELECT id FROM quizzes
                WHERE class_no=? AND kind='full' AND title_en=?
                LIMIT 1
            """, (class_no, title_en), one=True)

            if existing:
                quiz_id = existing["id"]
            else:
                quiz_id = db.execute("""
                    INSERT INTO quizzes
                    (title_kn, title_en, kind, class_no, subject_id, chapter_id)
                    VALUES (?, ?, 'full', ?, ?, NULL)
                """, (title_kn, title_en, class_no, maths_id))
                created += 1

            # Select 3 questions from each of the 4 subjects.
            # Different tests start at different positions in each bank.
            test_questions = []

            for subject in CORE_SUBJECTS:
                bank = banks[(class_no, subject)]
                start = (test_no - 1) % len(bank)

                for i in range(3):
                    q = bank[(start + i) % len(bank)]
                    test_questions.append(q)

            insert_questions(
                quiz_id,
                test_questions[:QUESTIONS_PER_FULL_TEST]
            )

    print("Full-syllabus tests created:", created)


def main():
    print("\nStarting Kalika Setu quiz setup...\n")

    add_chapter_id_column()

    subject_rows = db.query("SELECT id, code FROM subjects")
    subjects = {row["code"]: row["id"] for row in subject_rows}

    missing = [s for s in CORE_SUBJECTS if s not in subjects]
    if missing:
        raise Exception(
            "Missing subjects in database: " + ", ".join(missing)
        )

    banks = get_subject_questions()

    create_lesson_quizzes(banks, subjects)
    create_full_tests(banks, subjects)

    print("\nSetup completed successfully!")
    print("Your existing student accounts and records were not deleted.")
    print("You can run this script again without creating duplicate quizzes.")


if __name__ == "__main__":
    from app import app

    with app.app_context():
        main()
