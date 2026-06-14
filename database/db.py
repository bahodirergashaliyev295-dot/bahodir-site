# database/db.py
import sqlite3
import json
import os

DB_NAME = "foydalanuvchilar.db"
JSON_FILE = "savollar.json"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            icon TEXT,
            description TEXT
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_id INTEGER,
            question_text TEXT NOT NULL,
            option_a TEXT NOT NULL,
            option_b TEXT NOT NULL,
            option_c TEXT NOT NULL,
            option_d TEXT NOT NULL,
            correct_option TEXT NOT NULL,
            FOREIGN KEY (subject_id) REFERENCES subjects(id)
        )
    """)
    
    # results jadvaliga yechilgan savollar ID'larini saqlash uchun 'solved_q_ids' ustunini qo'shamiz
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            subject_name TEXT NOT NULL,
            score INTEGER NOT NULL,
            total_questions INTEGER NOT NULL,
            solved_q_ids TEXT, 
            date TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # --- FANLARNI QO'SHISH ---
    cursor.execute("SELECT COUNT(*) FROM subjects")
    if cursor.fetchone()[0] == 0:
        subjects = [
            ('Matematika', 'fa-calculator', 'Mantiqiy fikrlash va hisob-kitoblar olami.'),
            ('Fizika', 'fa-atom', 'Tabiat qonuniyatlari va energiya sirlari.'),
            ('Ingliz tili', 'fa-language', 'Xalqaro muloqot va yangi imkoniyatlar.'),
            ('Informatika', 'fa-code', 'Dasturlash va zamonaviy texnologiyalar.'),
            ('Tarix', 'fa-timeline', 'O\'tmish sahifalari va buyuk sivilizatsiyalar.'),
            ('Biologiya', 'fa-dna', 'Tirik organizmlar va hayot sirlari.')
        ]
        cursor.executemany("INSERT INTO subjects (name, icon, description) VALUES (?, ?, ?)", subjects)
        conn.commit()

    # --- JSON FAYLDAN SAVOLLARNI O'QISH ---
    cursor.execute("SELECT COUNT(*) FROM questions")
    if cursor.fetchone()[0] == 0:
        cursor.execute("SELECT id, name FROM subjects")
        all_subs = cursor.fetchall()
        
        json_data = {}
        if os.path.exists(JSON_FILE):
            with open(JSON_FILE, "r", encoding="utf-8") as f:
                try:
                    json_data = json.load(f)
                except json.JSONDecodeError:
                    json_data = {}

        all_generated_questions = []
        for sub_id, sub_name in all_subs:
            json_questions = json_data.get(sub_name, [])
            for i in range(1, 31):
                if i - 1 < len(json_questions):
                    jq = json_questions[i - 1]
                    q_text = jq.get("savol")
                    opt_a = jq.get("A")
                    opt_b = jq.get("B")
                    opt_c = jq.get("C")
                    opt_d = jq.get("D")
                    correct = jq.get("javob")
                else:
                    q_text = f"{sub_name} fani bo'yicha {i}-darajali mantiqiy masala: Berilgan qonuniyatning to'g'ri modelini aniqlang."
                    opt_a = f"Tizimli optimallashgan yechim {i}"
                    opt_b = f"Muqobil asimmetrik yondashuv {i}"
                    opt_c = f"Klassik empirik tahlil varianti"
                    opt_d = f"Noto'g'ri gipoteza va xato model"
                    correct = "A"
                all_generated_questions.append((sub_id, q_text, opt_a, opt_b, opt_c, opt_d, correct))
                
        cursor.executemany("""
            INSERT INTO questions (subject_id, question_text, option_a, option_b, option_c, option_d, correct_option)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, all_generated_questions)
        conn.commit()
    conn.close()

def add_user(username, password):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, password))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def check_user(username, password):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ? AND password = ?", (username, password))
    user = cursor.fetchone()
    conn.close()
    return user

def get_subjects():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM subjects")
    subs = cursor.fetchall()
    conn.close()
    return subs

# --- ENGI AQLLI FUNKSIYA: FAQAT YECHILMAGAN SAVOLLARNI CHIQARADI ---
def get_questions_by_subject(subject_name, username):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # 1. Foydalanuvchi shu fandan oldin yechgan barcha savollar ID-larini yig'ib chiqamiz
    cursor.execute("SELECT solved_q_ids FROM results WHERE username = ? AND subject_name = ?", (username, subject_name))
    rows = cursor.fetchall()
    
    solved_ids = set()
    for row in rows:
        if row[0]:
            # "1,2,5" ko'rinishidagi matnni alohida ID'larga ajratamiz
            for q_id in row[0].split(","):
                if q_id.strip():
                    solved_ids.add(int(q_id))
                    
    # 2. Fandagi barcha savollarni olamiz
    cursor.execute("""
        SELECT q.id, q.question_text, q.option_a, q.option_b, q.option_c, q.option_d 
        FROM questions q
        JOIN subjects s ON q.subject_id = s.id
        WHERE s.name = ?
    """, (subject_name,))
    all_questions = cursor.fetchall()
    
    # 3. Oldin yechilganlarini filtrlab (olib tashlab) faqat yangilarini qoldiramiz
    fresh_questions = [q for q in all_questions if q[0] not in solved_ids]
    
    conn.close()
    return fresh_questions

# --- ENGI AQLLI FUNKSIYA: JAVOBLAR BILAN BIRGA QAYSI ID'LAR YECHILGANINI SAQLAYDI ---
def check_answers_and_save(username, subject_name, user_answers):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    score = 0
    total = len(user_answers)
    solved_q_list = []
    
    for q_id, chosen_opt in user_answers.items():
        solved_q_list.append(str(q_id)) # ID'larni matnga o'tkazish
        cursor.execute("SELECT correct_option FROM questions WHERE id = ?", (q_id,))
        correct = cursor.fetchone()
        if correct and correct[0] == chosen_opt:
            score += 1
            
    # ID'larni vergul bilan ajratilgan matn holatiga keltiramiz: "12,13,14"
    solved_q_str = ",".join(solved_q_list)
            
    if total > 0:
        cursor.execute("""
            INSERT INTO results (username, subject_name, score, total_questions, solved_q_ids) 
            VALUES (?, ?, ?, ?, ?)
        """, (username, subject_name, score, total, solved_q_str))
        conn.commit()
        
    conn.close()
    return score, total

def get_user_results(username):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT subject_name, score, total_questions, date FROM results WHERE username = ? ORDER BY id DESC", (username,))
    res = cursor.fetchall()
    conn.close()
    return res

def update_password(username, old_pass, new_pass):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ? AND password = ?", (username, old_pass))
    if cursor.fetchone():
        cursor.execute("UPDATE users SET password = ? WHERE username = ?", (new_pass, username))
        conn.commit()
        conn.close()
        return True
    conn.close()
    return False
# database/db.py faylining oxiriga qo'shing
def get_cursor():
    conn = sqlite3.connect(DB_NAME)
    return conn, conn.cursor()