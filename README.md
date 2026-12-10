# ಕಲಿಕಾ ಸೇತು · Kalika Setu

Bilingual (Kannada / English) learning website for **Class 4 and 5** students of Karnataka government schools,
with **Navodaya (JNVST) preparation**, teacher and student logins, marks, attendance, quizzes, PDF downloads,
offline lessons (PWA) and Kannada audio.

## 1. Run it in VS Code (Windows)

1. Unzip the folder, then in VS Code: **File → Open Folder → Kalika_Setu**.
2. Open the terminal (**Ctrl + `**) and run these one by one:

```
python -m venv venv
venv\Scripts\activate
pip install Flask
python init_db.py
python app.py
```

3. Open **http://127.0.0.1:5000** in Chrome.

`pip install Flask` is enough. The default database is SQLite (a single file, no setup).
Run `init_db.py` only once; running it again erases everything and restores the demo data.

### Demo logins (CHANGE THESE before real use)
| Who | Username | Password |
|---|---|---|
| Teacher | `teacher1` | `Teach@123` |
| Class 4 students | `stu4a`, `stu4b`, `stu4c` | `Learn@123` |
| Class 5 students | `stu5a`, `stu5b`, `stu5c` | `Learn@123` |

Teachers can add real students from **Students → Add a student**.

### Use MySQL instead (optional)
```
pip install mysql-connector-python
set DB_TYPE=mysql
set MYSQL_USER=root
set MYSQL_PASSWORD=your_password
python init_db.py
python app.py
```
(Use `export` instead of `set` on Mac/Linux.) Make sure MySQL is running first.

### Open it on a phone (same Wi-Fi)
Find your PC's IP (`ipconfig`), then open `http://<that-ip>:5000` on the phone. Allow Python through the Windows firewall if asked.

## 2. What is inside

**Students:** dashboard, syllabus (Kannada, English, Maths, EVS for their class), chapter pages with audio, practice quizzes
(instant marking), Navodaya preparation + mock test (Mental Ability / Arithmetic / Language), marks, attendance %, PDF downloads.

**Teachers:** add students, take daily attendance, enter marks per exam/subject, view each student's attendance, marks and
quiz results, upload PDFs, add/edit chapters, upload recorded Kannada audio per chapter.

**Offline / PWA:** lightweight pages, no web fonts or images, online/offline banner, service worker, "Save for offline" for
PDFs and lessons, installable on Android, quiz answers saved on the phone and synced safely (no duplicates).

**Audio:** one reusable component (`static/js/audio.js`): Listen / Pause / Resume / Stop / Slow-Normal, checks for a Kannada
voice first, shows a Kannada + English message if none, supports teacher-recorded audio, never plays automatically.

## 3. IMPORTANT: what works offline and what does not

| Works without internet | Needs internet |
|---|---|
| Lessons and PDFs the student saved with **Save for offline** (open from "My downloaded lessons") | Login and logout |
| Finishing a quiz that was already open (answers are kept on the phone) | Opening a quiz, marks, attendance, syllabus pages |
| Audio of saved lessons (if the phone has a voice) | Getting the marks of a quiz, new teacher content, sync |

Marks, attendance, login pages and quiz data are **never** cached by the service worker.
Saved quiz answers live in the browser's local storage until the server confirms them. Sending the same answers twice does not
create two attempts.

**HTTPS is required** for the service worker, PWA install and PDF saving on real phones. `localhost` counts as secure, so it works on
your PC, but `http://192.168.x.x:5000` on a phone does **not**. To test these on a phone, deploy to an HTTPS host
(for example PythonAnywhere), and set `SECRET_KEY` and `HTTPS=1` environment variables. Lesson saving and quiz queueing
still work over plain http; only the service worker, PDF saving and installation need HTTPS.

## 4. Install on Android
Chrome → open the site → ⋮ → **Add to Home screen / Install app** → Install. (The same steps are shown in Kannada and English at `/install`.)

## 5. Syllabus data: please read
`seed_data.py` holds the starter content: 37 chapters (topic areas with short bilingual explanations for Class 4 and 5, plus 5 Navodaya
topics) and 50 practice questions. These are **topic areas written for this project, not the official textbook lessons.**
Teachers must compare them with the current Karnataka textbooks and the latest JNVST notification, then add/edit chapters from
**Syllabus → Add chapter** and upload textbook PDFs under **PDFs**. The Navodaya mock test is only 18 questions; the real exam has 80.
Question content must be proofread by a Kannada teacher before students use it.

## 6. Testing
- `python tests/smoke_test.py` checks logins, permissions, quiz saving/duplicates, marks, attendance, uploads (resets the demo database).
- Section 23 of your requirements (real-device tests) is **not done yet**. Test these on real phones before calling them complete:
  - [ ] Downloaded PDF opens in aeroplane mode
  - [ ] Saved lesson opens in aeroplane mode
  - [ ] Quiz answered offline syncs when internet returns
  - [ ] Kannada voice works (Android Chrome → Settings → Text-to-speech → install Kannada voice data)
  - [ ] Recorded Kannada audio plays when no voice exists
  - [ ] English audio works when English is selected

## 7. Before real use
Change demo passwords, set a long `SECRET_KEY`, use HTTPS, and take regular backups of `kalika_setu.db` and the `uploads` folder.
Login lock-out is basic (5 wrong tries / 10 minutes, kept in memory). Student data is personal data of children: get the school's permission first.
