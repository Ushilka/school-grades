from flask import Flask, request, jsonify
import os
import re
import psycopg2

app = Flask(__name__)


def to5(n):
    if n is None:
        return None
    if n >= 90:
        return 5
    if n >= 70:
        return 4
    if n >= 45:
        return 3
    return 2


def to_status(n):
    if n is None:
        return None
    return "УСВ" if n >= 45 else "НУСВ"


def make_subjects(eng_teacher, eng100, math100, rus100, lit100, okr100):
    rows = []
    if eng100 is not None:
        rows.append((f"Английский язык ({eng_teacher})", eng100, to5(eng100), to_status(eng100)))
    if math100 is not None:
        rows.append(("Математика (Матвеева Н.В.)", math100, to5(math100), to_status(math100)))
    if rus100 is not None:
        rows.append(("Русский язык (Захарова Н.Д.)", rus100, to5(rus100), to_status(rus100)))
    if lit100 is not None:
        rows.append(("Литературное чтение (Захарова Н.Д.)", lit100, to5(lit100), to_status(lit100)))
    if okr100 is not None:
        rows.append(("Окружающий мир (Матвеева Н.В.)", okr100, to5(okr100), to_status(okr100)))
    rows.append(("Физическая культура (С.Е. Шагинян)", None, None, "УСВ"))
    rows.append(("Технология (труд) (Бабайлова Е.А.)", None, None, "УСВ"))
    rows.append(("Изобразительное искусство (Бабайлова Е.А.)", None, None, "УСВ"))
    rows.append(("Музыка (Баталова Я.Р.)", None, None, "УСВ"))
    return rows


SEED_STUDENTS = {
    "Абдуллаева Виктория Алиевна": [("Итоговый статус", None, None, "выбыла")],
    "Абызов Богдан Анатольевич": make_subjects("Лощинина Л.А.", 61, 35, 41, 73, 63),
    "Амелин Артём Константинович": make_subjects("Трубецких М.А.", 86, 71, 56, 62, 69),
    "Белехов Тимофей Иванович": [("Итоговый статус", None, None, "выбыл")],
    "Белобров Алексей Николаевич": make_subjects("Лощинина Л.А.", 82, 90, 82, 92, 91),
    "Васильев Лука Алексеевич": make_subjects("Трубецких М.А.", 94, 85, 79, 96, 83),
    "Васильева Мелания Константиновна": make_subjects("Лощинина Л.А.", 91, 58, 66, 88, 75),
    "Волога Юна Дмитриевна": make_subjects("Лощинина Л.А.", 62, 77, 84, 96, 91),
    "Гарина Ева Константиновна": make_subjects("Трубецких М.А.", 94, 76, 93, 93, 87),
    "Гринев Алексей Николаевич": make_subjects("Трубецких М.А.", 60, 64, 51, 65, 84),
    "Дивиш Лаура Лукашевна": make_subjects("Трубецких М.А.", 53, 64, 79, 94, 81),
    "Душутин Михаил Юрьевич": make_subjects("Лощинина Л.А.", 84, 66, 50, 68, 75),
    "Иванов Тимур Максимович": make_subjects("Трубецких М.А.", 61, 72, 48, 78, 80),
    "Кельман Оливия Артемовна": make_subjects("Трубецких М.А.", 100, 99, 99, 96, 92),
    "Ким Анастасия Дмитриевна": make_subjects("Трубецких М.А.", 98, 89, 72, 92, 80),
    "Куркина Ева Андреевна": make_subjects("Лощинина Л.А.", 84, 79, 81, 93, 75),
    "Лупова Дарья Артемовна": make_subjects("Лощинина Л.А.", 78, 81, 87, 92, 91),
    "Малышева Есения Алексеевна": make_subjects("Трубецких М.А.", 46, 80, 74, 53, 68),
    "Пронин Светослав Алексеевич": make_subjects("Лощинина Л.А.", 75, 88, 84, 92, 86),
    "Сидорова Полина Александровна": make_subjects("Лощинина Л.А.", 75, 69, 69, 78, 67),
    "Стрельчик Григорий Иванович": make_subjects("Лощинина Л.А.", 94, 85, 90, 72, 80),
    "Тарасов Мирон Алексеевич": make_subjects("Лощинина Л.А.", 83, 45, 69, 90, 65),
    "Трушин Никита Антонович": make_subjects("Лощинина Л.А.", 92, 78, 79, 82, 80),
    "Украинская Варвара Денисовна": make_subjects("Трубецких М.А.", 63, 61, 70, 94, 72),
    "Фирсова Глафира Викторовна": make_subjects("Трубецких М.А.", 92, 91, 96, 94, 95),
    "Царненко Сергей Витальевич": [("Итоговый статус", None, None, "выбыл")],
    "Шевченко Татьяна Андреевна": make_subjects("Трубецких М.А.", 67, 67, 63, 76, 83),
}

DEFAULT_SUBJECTS = [
    "Английский язык (Трубецких М.А.)",
    "Английский язык (Лощинина Л.А.)",
    "Математика (Матвеева Н.В.)",
    "Русский язык (Захарова Н.Д.)",
    "Литературное чтение (Захарова Н.Д.)",
    "Окружающий мир (Матвеева Н.В.)",
    "Физическая культура (С.Е. Шагинян)",
    "Технология (труд) (Бабайлова Е.А.)",
    "Изобразительное искусство (Бабайлова Е.А.)",
    "Музыка (Баталова Я.Р.)",
]


def build_db_urls():
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        return []
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)

    def with_ssl(u):
        if "sslmode=" in u:
            return u
        return u + ("&" if "?" in u else "?") + "sslmode=require"

    urls = [with_ssl(url)]
    m = re.match(r"postgresql://postgres:([^@]+)@db\.([a-z0-9]+)\.supabase\.co(?::\d+)?/(.*)", url)
    if m:
        pwd, ref, dbname = m.groups()
        urls.append(with_ssl(f"postgresql://postgres.{ref}:{pwd}@aws-0-eu-west-1.pooler.supabase.com:6543/{dbname}"))
        urls.append(with_ssl(f"postgresql://postgres.{ref}:{pwd}@aws-0-eu-west-1.pooler.supabase.com:5432/{dbname}"))
    return urls


def get_conn():
    errs = []
    for u in build_db_urls():
        try:
            return psycopg2.connect(u, connect_timeout=8)
        except Exception as e:
            errs.append(str(e))
    raise RuntimeError("Нет подключения к Supabase. " + " | ".join(errs))


def ensure_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS student_grades_v2 (
            id SERIAL PRIMARY KEY,
            student TEXT NOT NULL,
            year INTEGER NOT NULL,
            quarter INTEGER NOT NULL,
            subject TEXT NOT NULL,
            grade100 INTEGER,
            grade5 INTEGER,
            status TEXT,
            UNIQUE(student, year, quarter, subject)
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS app_meta (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    """)
    cur.execute("SELECT value FROM app_meta WHERE key = 'seed_v5'")
    seeded = cur.fetchone()
    if not seeded:
        cur.execute("DELETE FROM student_grades_v2 WHERE year = 1 AND quarter = 2")
        for student, rows in SEED_STUDENTS.items():
            for subj, g100, g5, st in rows:
                cur.execute("""
                    INSERT INTO student_grades_v2
                    (student, year, quarter, subject, grade100, grade5, status)
                    VALUES (%s, 2, 2, %s, %s, %s, %s)
                    ON CONFLICT (student, year, quarter, subject) DO NOTHING
                """, (student, subj, g100, g5, st))
        cur.execute("INSERT INTO app_meta (key, value) VALUES ('seed_v5', '1') ON CONFLICT DO NOTHING")
    conn.commit()
    cur.close()
    conn.close()


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Оценки ученика — 2А</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: 'Segoe UI', system-ui, sans-serif;
    background: linear-gradient(180deg, #1d2b53 0%, #3b5998 35%, #7ca1d8 68%, #dceaff 100%);
    min-height: 100vh;
    padding: 20px 20px 240px;
    color: #333;
    overflow-x: hidden;
    position: relative;
  }
  #snowCanvas {
    position: fixed;
    inset: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
    z-index: 50;
  }
  .container { max-width: 1000px; margin: 0 auto; position: relative; z-index: 2; }
  h1 {
    color: #ffffff;
    text-align: center;
    margin-bottom: 24px;
    font-size: 28px;
    text-shadow: 0 2px 10px rgba(20, 35, 80, 0.55);
  }
  .box {
    background: rgba(255, 255, 255, 0.93);
    backdrop-filter: blur(8px);
    border-radius: 20px;
    padding: 24px;
    box-shadow: 0 12px 32px rgba(15, 30, 70, 0.25);
    margin-bottom: 20px;
    border: 1px solid rgba(255,255,255,0.85);
  }
  .row { display: flex; gap: 12px; flex-wrap: wrap; }
  input, select {
    padding: 12px 14px;
    border: 2px solid #d6e4fa;
    border-radius: 12px;
    font-size: 15px;
    width: 100%;
    background: #fff;
    transition: border-color .2s, box-shadow .2s;
  }
  input:focus, select:focus {
    outline: none;
    border-color: #7ca1d8;
    box-shadow: 0 0 0 3px rgba(124, 161, 216, 0.25);
  }
  button {
    padding: 12px 24px;
    background: linear-gradient(135deg, #e63946 0%, #c1121f 100%);
    color: #fff;
    border: none;
    border-radius: 12px;
    font-size: 15px;
    font-weight: 600;
    cursor: pointer;
    transition: transform .15s, box-shadow .2s;
    box-shadow: 0 4px 12px rgba(193, 18, 31, 0.3);
  }
  button:hover {
    transform: translateY(-1px);
    box-shadow: 0 6px 16px rgba(193, 18, 31, 0.4);
  }
  .err { color: #e74c3c; margin-top: 10px; font-size: 14px; }
  .year-block {
    background: rgba(255,255,255,0.94);
    border-radius: 20px;
    padding: 20px;
    margin-bottom: 16px;
    box-shadow: 0 8px 24px rgba(15, 35, 80, 0.18);
  }
  .year-title {
    font-size: 18px;
    font-weight: 700;
    margin-bottom: 14px;
    color: #2c4a8a;
    border-bottom: 2px solid #e6effc;
    padding-bottom: 8px;
  }
  .quarters {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(290px, 1fr));
    gap: 14px;
  }
  .q-card {
    background: #f7fbff;
    border-radius: 14px;
    padding: 14px;
    border: 1px solid #e1ecfa;
  }
  .q-label { font-size: 14px; font-weight: 700; color: #365088; margin-bottom: 8px; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td { padding: 6px 4px; border-bottom: 1px solid #e8f0fb; text-align: left; }
  th { color: #7a8ba8; font-weight: 600; }
  td.num { font-weight: 700; color: #2c4a8a; white-space: nowrap; }
  .badge {
    display: inline-block;
    padding: 2px 8px;
    border-radius: 12px;
    font-size: 11px;
    font-weight: 700;
    white-space: nowrap;
  }
  .ysv { background: #d4f5dd; color: #1e7e34; }
  .nysv { background: #ffe0e0; color: #c0392b; }
  .left { background: #eee; color: #666; }
  .sub-summary {
    margin-top: 8px;
    font-size: 12px;
    color: #365088;
    background: #eaf2ff;
    padding: 6px 10px;
    border-radius: 8px;
  }

  /* Админка */
  .admin {
    display: none;
    background: #1e293b;
    color: #e2e8f0;
    border-radius: 20px;
    padding: 0 24px 24px;
    box-shadow: 0 12px 32px rgba(0,0,0,.4);
    overflow: hidden;
  }
  .admin.active { display: block; }
  .garland-wrap {
    margin: 0 -24px 18px;
    padding: 8px 12px 0;
    background: linear-gradient(180deg, rgba(15,23,42,0.9) 0%, transparent 100%);
  }
  .bulb {
    transform-origin: center top;
    animation: bulbGlow 1.8s ease-in-out infinite;
  }
  @keyframes bulbGlow {
    0%, 100% { opacity: 0.45; }
    50% { opacity: 1; filter: drop-shadow(0 0 6px currentColor); }
  }
  .admin h2 { margin-bottom: 16px; text-align: center; color: #fff; }
  .admin label { display: block; font-size: 12px; color: #94a3b8; margin: 8px 0 4px; }
  .admin input, .admin select { background: #0f172a; color: #fff; border-color: #475569; }
  .picker { display: flex; gap: 8px; flex-wrap: wrap; margin: 12px 0; }
  .picker button { background: #334155; padding: 8px 14px; font-size: 14px; box-shadow: none; }
  .picker button.active { background: #6366f1; }
  .subj-row {
    background: #334155;
    border-radius: 10px;
    padding: 12px;
    margin-bottom: 10px;
    display: grid;
    grid-template-columns: 2fr 1fr 1fr 1fr auto;
    gap: 8px;
    align-items: end;
  }
  @media (max-width: 700px) { .subj-row { grid-template-columns: 1fr; } }
  .actions { display: flex; gap: 10px; margin-top: 16px; flex-wrap: wrap; }
  .btn-gray { background: #64748b; box-shadow: none; }
  .btn-sm { padding: 8px 12px; font-size: 13px; }
  .ok { color: #4ade80; margin-top: 10px; }

  /* ================= СНЕЖНАЯ ПОЛЯНА И КОЗОЧКА ================= */
  .meadow {
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    height: 220px;
    pointer-events: none;
    z-index: 3;
    overflow: hidden;
  }
  .snowdrift-back {
    position: absolute;
    bottom: -55px;
    left: -10%;
    width: 120%;
    height: 170px;
    background: radial-gradient(ellipse at 50% 0%, #ffffff 0%, #dce9fb 65%, #c3d9f6 100%);
    border-radius: 50% 50% 0 0;
    opacity: 0.9;
  }
  .snowdrift-front {
    position: absolute;
    bottom: -65px;
    left: -5%;
    width: 110%;
    height: 145px;
    background: radial-gradient(ellipse at 50% 0%, #ffffff 0%, #e8f1fd 70%, #d2e3fa 100%);
    border-radius: 50% 50% 0 0;
    box-shadow: inset 0 12px 24px rgba(255,255,255,0.9);
  }
  .snow-sparkle {
    position: absolute;
    width: 6px;
    height: 6px;
    background: #fff;
    border-radius: 50%;
    box-shadow: 0 0 8px #fff;
    opacity: 0.8;
  }

  #sheepActor {
    position: absolute;
    bottom: 18px;
    left: 120px;
    width: 175px;
    height: 168px;
    pointer-events: auto;
    cursor: pointer;
    will-change: transform;
    z-index: 6;
    user-select: none;
  }
  .sheep-dir {
    width: 100%;
    height: 100%;
    transform-origin: center bottom;
    transition: transform 0.25s;
  }
  .sheep-rig {
    width: 100%;
    height: 100%;
    transform-origin: 50% 92%;
    transition: transform 0.35s cubic-bezier(.34,1.56,.64,1);
  }

  .state-sit .sheep-rig { transform: translateY(14px) scaleY(0.87) scaleX(1.07); }
  .state-sit .leg-back-l, .state-sit .leg-back-r { opacity: 0; }
  .state-sit .leg-front-l, .state-sit .leg-front-r { transform: translateY(-8px) scaleY(0.7); }

  .state-lie .sheep-rig { transform: translateY(28px) scaleY(0.76) scaleX(1.14); }
  .state-lie .leg-back-l, .state-lie .leg-back-r,
  .state-lie .leg-front-l, .state-lie .leg-front-r { opacity: 0; }

  .state-sleep .sheep-rig {
    transform: translateY(30px) scaleY(0.74) scaleX(1.16);
    animation: breathe 2.4s ease-in-out infinite;
  }
  .state-sleep .leg-back-l, .state-sleep .leg-back-r,
  .state-sleep .leg-front-l, .state-sleep .leg-front-r { opacity: 0; }

  .state-jump .sheep-rig { animation: jumpBounce 0.65s cubic-bezier(.34,1.56,.64,1); }

  .state-walk .sheep-rig { animation: walkBob 0.38s ease-in-out infinite; }
  .state-walk .leg-front-l { animation: legStep 0.38s infinite; }
  .state-walk .leg-front-r { animation: legStep 0.38s infinite reverse; }
  .state-walk .leg-back-l { animation: legStep 0.38s infinite reverse; }
  .state-walk .leg-back-r { animation: legStep 0.38s infinite; }

  .state-run .sheep-rig { animation: runBob 0.22s ease-in-out infinite; }
  .state-run .leg-front-l { animation: legStepFast 0.22s infinite; }
  .state-run .leg-front-r { animation: legStepFast 0.22s infinite reverse; }
  .state-run .leg-back-l { animation: legStepFast 0.22s infinite reverse; }
  .state-run .leg-back-r { animation: legStepFast 0.22s infinite; }

  @keyframes breathe {
    0%, 100% { transform: translateY(30px) scaleY(0.74) scaleX(1.16); }
    50% { transform: translateY(28px) scaleY(0.78) scaleX(1.13); }
  }
  @keyframes walkBob {
    0%, 100% { transform: translateY(0) rotate(-1.5deg); }
    50% { transform: translateY(-5px) rotate(1.5deg); }
  }
  @keyframes runBob {
    0%, 100% { transform: translateY(-2px) rotate(-3deg) scaleY(1.02); }
    50% { transform: translateY(-12px) rotate(3deg) scaleY(0.96); }
  }
  @keyframes jumpBounce {
    0% { transform: translateY(10px) scaleY(0.86) scaleX(1.1); }
    35% { transform: translateY(-36px) scaleY(1.08) scaleX(0.95) rotate(-4deg); }
    65% { transform: translateY(-28px) scaleY(1.04) scaleX(0.97) rotate(4deg); }
    100% { transform: translateY(0) scaleY(1) scaleX(1); }
  }
  @keyframes legStep {
    0%, 100% { transform: rotate(-10deg); }
    50% { transform: rotate(10deg); }
  }
  @keyframes legStepFast {
    0%, 100% { transform: rotate(-20deg); }
    50% { transform: rotate(20deg); }
  }

  .eyes-happy, .eyes-sleepy { opacity: 0; }
  .state-jump .eyes-open, .state-happy .eyes-open { opacity: 0; }
  .state-jump .eyes-happy, .state-happy .eyes-happy { opacity: 1; }
  .state-sleep .eyes-open { opacity: 0; }
  .state-sleep .eyes-sleepy { opacity: 1; }

  .zzz {
    position: absolute;
    top: -4px;
    right: 22px;
    font-weight: 800;
    color: #fff;
    text-shadow: 0 1px 4px #3b5998;
    opacity: 0;
    pointer-events: none;
    font-size: 16px;
  }
  .state-sleep .zzz { opacity: 1; }
  .state-sleep .zzz span { display: inline-block; animation: floatZ 2.2s ease-in-out infinite; }
  .state-sleep .zzz span:nth-child(2) { animation-delay: .5s; font-size: 19px; }
  .state-sleep .zzz span:nth-child(3) { animation-delay: 1s; font-size: 22px; }
  @keyframes floatZ {
    0% { transform: translate(0, 10px) scale(0.6); opacity: 0; }
    30% { opacity: 1; }
    100% { transform: translate(14px, -26px) scale(1.15); opacity: 0; }
  }

  .heart-pop {
    position: fixed;
    pointer-events: none;
    font-size: 20px;
    z-index: 99;
    animation: heartUp 0.9s ease-out forwards;
  }
  @keyframes heartUp {
    0% { transform: translateY(0) scale(0.6); opacity: 1; }
    100% { transform: translateY(-55px) scale(1.3); opacity: 0; }
  }
</style>
</head>
<body>

<canvas id="snowCanvas"></canvas>

<div class="container">
  <h1>❄️ Оценки ученика — 2А класс 🎄</h1>

  <div class="box" id="searchBox">
    <label style="font-weight:600;display:block;margin-bottom:8px;">Введите фамилию ребёнка:</label>
    <div class="row">
      <input id="surname" type="text" placeholder="Например: Петров" autocomplete="off" style="flex:1;">
      <button onclick="searchStudent()">Показать оценки</button>
    </div>
    <div id="error" class="err"></div>
  </div>

  <div id="results"></div>

  <div id="adminPanel" class="admin">
    <div class="garland-wrap">
      <svg viewBox="0 0 900 74" width="100%" height="64" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M 0 12 Q 225 62 450 16 Q 675 62 900 12" fill="none" stroke="#475569" stroke-width="3"/>
        <g>
          <circle cx="70" cy="27" r="8" fill="#ff4d4d" class="bulb" style="animation-delay: 0s; color:#ff4d4d;"/>
          <circle cx="145" cy="36" r="8" fill="#ffd166" class="bulb" style="animation-delay: .25s; color:#ffd166;"/>
          <circle cx="220" cy="42" r="8" fill="#06d6a0" class="bulb" style="animation-delay: .5s; color:#06d6a0;"/>
          <circle cx="295" cy="43" r="8" fill="#4cc9f0" class="bulb" style="animation-delay: .75s; color:#4cc9f0;"/>
          <circle cx="370" cy="37" r="8" fill="#f72585" class="bulb" style="animation-delay: 1s; color:#f72585;"/>
          <circle cx="450" cy="25" r="8" fill="#ffd166" class="bulb" style="animation-delay: 1.25s; color:#ffd166;"/>
          <circle cx="530" cy="37" r="8" fill="#06d6a0" class="bulb" style="animation-delay: 1.5s; color:#06d6a0;"/>
          <circle cx="605" cy="43" r="8" fill="#ff4d4d" class="bulb" style="animation-delay: 1.75s; color:#ff4d4d;"/>
          <circle cx="680" cy="43" r="8" fill="#4cc9f0" class="bulb" style="animation-delay: 2s; color:#4cc9f0;"/>
          <circle cx="755" cy="36" r="8" fill="#f72585" class="bulb" style="animation-delay: .35s; color:#f72585;"/>
          <circle cx="830" cy="27" r="8" fill="#ffd166" class="bulb" style="animation-delay: .7s; color:#ffd166;"/>
        </g>
      </svg>
    </div>

    <h2>🛠 Админка — выставление оценок</h2>
    <label>Фамилия ученика (выбери из списка или впиши новую):</label>
    <div class="row">
      <input id="adminSurname" list="studentList" placeholder="Например: Петров" onchange="loadAdminStudent()" style="flex:1;">
      <datalist id="studentList"></datalist>
      <button onclick="loadAdminStudent()">Загрузить</button>
    </div>

    <div class="picker" id="yearPicker"></div>
    <div class="picker" id="quarterPicker"></div>

    <div id="adminSubjects"></div>

    <div class="actions">
      <button class="btn-sm" onclick="addSubjectRow()">+ Добавить предмет</button>
      <button onclick="saveGrades()">💾 Сохранить четверть</button>
      <button class="btn-gray" onclick="deleteStudent()">🗑 Удалить ученика</button>
      <button class="btn-gray" onclick="exitAdmin()">← Назад к поиску</button>
    </div>
    <div id="adminStatus" class="ok"></div>
  </div>
</div>

<div class="meadow" id="meadow">
  <div class="snowdrift-back"></div>
  <div class="snowdrift-front"></div>
  <div class="snow-sparkle" style="left:15%;bottom:52px;"></div>
  <div class="snow-sparkle" style="left:42%;bottom:38px;"></div>
  <div class="snow-sparkle" style="left:68%;bottom:64px;"></div>
  <div class="snow-sparkle" style="left:85%;bottom:44px;"></div>

  <div id="sheepActor" title="Нажми на козочку!">
    <div class="sheep-dir" id="sheepDir">
      <div class="sheep-rig" id="sheepRig">
        <div class="zzz"><span>z</span><span>z</span><span>Z</span></div>

        <!-- Милая козочка по референсу + новогодняя шапка -->
        <svg viewBox="0 0 220 215" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg">
          <defs>
            <linearGradient id="goatFur" x1="0%" y1="0%" x2="0%" y2="100%">
              <stop offset="0%" stop-color="#fff9eb"/>
              <stop offset="65%" stop-color="#fdf0d4"/>
              <stop offset="100%" stop-color="#f6e0b8"/>
            </linearGradient>
            <linearGradient id="hornGrad" x1="0%" y1="0%" x2="0%" y2="100%">
              <stop offset="0%" stop-color="#cca17d"/>
              <stop offset="100%" stop-color="#a87d5b"/>
            </linearGradient>
            <linearGradient id="hatGrad" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stop-color="#ef233c"/>
              <stop offset="100%" stop-color="#b51226"/>
            </linearGradient>
          </defs>

          <!-- Задние ножки -->
          <g class="leg-back-l" style="transform-origin: 82px 168px;">
            <path d="M72 162 L72 188 Q72 194 80 194 Q88 194 88 188 L88 162 Z"
                  fill="url(#goatFur)" stroke="#947053" stroke-width="3.6" stroke-linejoin="round"/>
            <path d="M73 183 Q80 181 87 183 L87 189 Q87 194 80 194 Q73 194 73 189 Z" fill="#b38867"/>
          </g>
          <g class="leg-back-r" style="transform-origin: 146px 162px;">
            <path d="M136 156 L136 182 Q136 188 144 188 Q152 188 152 182 L152 156 Z"
                  fill="#f7e3be" stroke="#947053" stroke-width="3.6" stroke-linejoin="round"/>
            <path d="M137 177 Q144 175 151 177 L151 183 Q151 188 144 188 Q137 188 137 183 Z" fill="#a67c5b"/>
          </g>

          <!-- Хвостик-торчок -->
          <g>
            <path d="M168 122 Q186 112 190 92 Q202 98 198 116 Q194 130 180 136 Z"
                  fill="url(#goatFur)" stroke="#947053" stroke-width="3.6" stroke-linejoin="round"/>
          </g>

          <!-- Тело козочки -->
          <path d="M68 122 Q74 98 112 98 Q158 100 170 126 Q176 154 156 168 Q122 176 86 168 Q58 156 68 122 Z"
                fill="url(#goatFur)" stroke="#947053" stroke-width="3.8"/>

          <!-- Пушистая шёрстка на грудке -->
          <path d="M82 138 Q88 146 96 142 M92 150 Q100 158 110 153 M114 144 Q122 150 130 143"
                fill="none" stroke="#d9b691" stroke-width="2.6" stroke-linecap="round"/>

          <!-- Передние ножки -->
          <g class="leg-front-l" style="transform-origin: 102px 170px;">
            <path d="M90 166 L90 192 Q90 198 98 198 Q106 198 106 192 L106 166 Z"
                  fill="url(#goatFur)" stroke="#947053" stroke-width="3.6" stroke-linejoin="round"/>
            <path d="M91 187 Q98 185 105 187 L105 193 Q105 198 98 198 Q91 198 91 193 Z" fill="#b38867"/>
          </g>
          <g class="leg-front-r" style="transform-origin: 152px 168px;">
            <path d="M140 162 L140 188 Q140 194 148 194 Q156 194 156 188 L156 162 Z"
                  fill="url(#goatFur)" stroke="#947053" stroke-width="3.6" stroke-linejoin="round"/>
            <path d="M141 183 Q148 181 155 183 L155 189 Q155 194 148 194 Q141 194 141 189 Z" fill="#b38867"/>
          </g>

          <!-- Ушки -->
          <g>
            <!-- Левое ушко -->
            <path d="M58 72 Q26 70 16 86 Q28 100 58 94 Z"
                  fill="url(#goatFur)" stroke="#947053" stroke-width="3.6" stroke-linejoin="round"/>
            <path d="M50 79 Q32 79 26 86 Q34 93 50 90 Z" fill="#f6c7b6"/>
            <!-- Правое ушко -->
            <path d="M126 70 Q158 68 172 84 Q160 98 128 92 Z"
                  fill="url(#goatFur)" stroke="#947053" stroke-width="3.6" stroke-linejoin="round"/>
            <path d="M134 77 Q152 77 162 84 Q152 91 134 88 Z" fill="#f6c7b6"/>
          </g>

          <!-- Рожки с полосочками -->
          <g>
            <!-- Левый рожок -->
            <path d="M68 56 Q60 34 68 24 Q78 20 86 30 Q88 44 84 56 Z"
                  fill="url(#hornGrad)" stroke="#947053" stroke-width="3.4" stroke-linejoin="round"/>
            <path d="M66 42 Q74 40 86 42 M67 32 Q74 31 82 33" fill="none" stroke="#8f6647" stroke-width="2.4" stroke-linecap="round"/>
            <!-- Правый рожок -->
            <path d="M108 54 Q108 36 116 26 Q126 22 132 34 Q134 46 124 58 Z"
                  fill="url(#hornGrad)" stroke="#947053" stroke-width="3.4" stroke-linejoin="round"/>
            <path d="M111 42 Q120 41 131 44 M113 32 Q121 31 128 35" fill="none" stroke="#8f6647" stroke-width="2.4" stroke-linecap="round"/>
          </g>

          <!-- Голова -->
          <path d="M42 94 Q40 62 74 54 Q104 50 122 66 Q134 82 128 106 Q122 126 94 130 Q62 130 48 116 Q40 108 42 94 Z"
                fill="url(#goatFur)" stroke="#947053" stroke-width="3.8" stroke-linejoin="round"/>

          <!-- Чубчик на макушке -->
          <path d="M84 54 Q90 44 98 52 Q96 48 104 54" fill="none" stroke="#947053" stroke-width="3.2" stroke-linecap="round"/>

          <!-- Новогодняя шапка (на макушке между рожками) -->
          <g>
            <!-- Конус шапки -->
            <path d="M78 46 Q102 14 158 20 Q136 32 134 48 Z" fill="url(#hatGrad)" stroke="#8f0c1a" stroke-width="2.6" stroke-linejoin="round"/>
            <!-- Складка -->
            <path d="M92 42 Q114 26 142 27" fill="none" stroke="#9e0b1c" stroke-width="2.6" opacity="0.45" stroke-linecap="round"/>
            <!-- Белый пушистый отворот -->
            <path d="M68 48 Q76 36 102 36 Q126 36 140 48 Q142 57 128 58 Q102 52 80 58 Q64 58 68 48 Z"
                  fill="#ffffff" stroke="#d7e5fa" stroke-width="2"/>
            <!-- Помпон -->
            <circle cx="160" cy="20" r="11" fill="#ffffff" stroke="#d7e5fa" stroke-width="2"/>
          </g>

          <!-- Румянец -->
          <ellipse cx="58" cy="106" rx="11" ry="6.5" fill="#ffa3a3" opacity="0.58"/>
          <ellipse cx="116" cy="105" rx="11" ry="6.5" fill="#ffa3a3" opacity="0.58"/>

          <!-- Глаза открытые -->
          <g class="eyes-open">
            <ellipse cx="70" cy="92" rx="8.2" ry="11" fill="#3a2117"/>
            <circle cx="67.5" cy="87.5" r="3.2" fill="#ffffff"/>
            <circle cx="73" cy="95.5" r="1.5" fill="#ffffff" opacity="0.85"/>

            <ellipse cx="106" cy="91" rx="8.2" ry="11" fill="#3a2117"/>
            <circle cx="103.5" cy="86.5" r="3.2" fill="#ffffff"/>
            <circle cx="109" cy="94.5" r="1.5" fill="#ffffff" opacity="0.85"/>
          </g>

          <!-- Глаза счастливые -->
          <g class="eyes-happy">
            <path d="M61 93 Q70 83 79 93" fill="none" stroke="#7d583d" stroke-width="3.8" stroke-linecap="round"/>
            <path d="M97 92 Q106 82 115 92" fill="none" stroke="#7d583d" stroke-width="3.8" stroke-linecap="round"/>
          </g>

          <!-- Глаза сонные -->
          <g class="eyes-sleepy">
            <path d="M62 92 Q70 98 78 92" fill="none" stroke="#7d583d" stroke-width="3.5" stroke-linecap="round"/>
            <path d="M98 91 Q106 97 114 91" fill="none" stroke="#7d583d" stroke-width="3.5" stroke-linecap="round"/>
          </g>

          <!-- Носик и милая улыбка (как на референсе) -->
          <ellipse cx="88" cy="99" rx="3.2" ry="2.2" fill="#8c6144"/>
          <path d="M88 101 L88 107 Q82 112 77 106 M88 107 Q94 112 99 106"
                fill="none" stroke="#8c6144" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
      </div>
    </div>
  </div>
</div>

<script>
const snowCanvas = document.getElementById('snowCanvas');
const snowCtx = snowCanvas.getContext('2d');
let snowflakes = [];

function resizeSnow() {
  snowCanvas.width = window.innerWidth;
  snowCanvas.height = window.innerHeight;
}
window.addEventListener('resize', resizeSnow);
resizeSnow();

function initSnow() {
  snowflakes = [];
  const count = Math.min(140, Math.floor(window.innerWidth / 9));
  for (let i = 0; i < count; i++) {
    snowflakes.push({
      x: Math.random() * window.innerWidth,
      y: Math.random() * window.innerHeight,
      r: 1.5 + Math.random() * 3.2,
      speedY: 0.6 + Math.random() * 1.6,
      speedX: -0.6 + Math.random() * 1.2,
      alpha: 0.45 + Math.random() * 0.55,
      phase: Math.random() * Math.PI * 2
    });
  }
}
initSnow();

function drawSnow() {
  snowCtx.clearRect(0, 0, snowCanvas.width, snowCanvas.height);
  for (const f of snowflakes) {
    f.y += f.speedY;
    f.phase += 0.015;
    f.x += f.speedX + Math.sin(f.phase) * 0.45;

    if (f.y > snowCanvas.height + 5) {
      f.y = -5;
      f.x = Math.random() * snowCanvas.width;
    }
    if (f.x > snowCanvas.width + 5) f.x = -5;
    if (f.x < -5) f.x = snowCanvas.width + 5;

    snowCtx.beginPath();
    snowCtx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
    snowCtx.fillStyle = `rgba(255, 255, 255, ${f.alpha})`;
    snowCtx.fill();
  }
  requestAnimationFrame(drawSnow);
}
drawSnow();

/* ================= КОЗОЧКА ================= */
const sheepActor = document.getElementById('sheepActor');
const sheepDir = document.getElementById('sheepDir');
let sheepX = 120;
let sheepDirX = 1;
let sheepState = 'idle';
let targetX = 120;
let stateTimer = null;
let moveRaf = null;

function maxSheepX() {
  return Math.max(20, window.innerWidth - 195);
}

function setSheepState(st, durationMs) {
  sheepActor.classList.remove('state-walk', 'state-run', 'state-sit', 'state-lie', 'state-sleep', 'state-jump');
  sheepState = st;
  if (st !== 'idle') sheepActor.classList.add('state-' + st);

  clearTimeout(stateTimer);
  if (durationMs) {
    stateTimer = setTimeout(() => {
      nextRandomAction();
    }, durationMs);
  }
}

function nextRandomAction() {
  const actions = [
    () => {
      targetX = 40 + Math.random() * (maxSheepX() - 40);
      setSheepState('run', 1800 + Math.random() * 1000);
    },
    () => {
      targetX = 40 + Math.random() * (maxSheepX() - 40);
      setSheepState('walk', 2600 + Math.random() * 1200);
    },
    () => setSheepState('sit', 3200),
    () => setSheepState('lie', 3600),
    () => setSheepState('sleep', 4800),
    () => setSheepState('jump', 750)
  ];
  actions[Math.floor(Math.random() * actions.length)]();
}

function tickSheep() {
  const dx = targetX - sheepX;
  if ((sheepState === 'walk' || sheepState === 'run') && Math.abs(dx) > 4) {
    const speed = sheepState === 'run' ? 5.2 : 2.1;
    const step = Math.sign(dx) * Math.min(Math.abs(dx), speed);
    sheepX += step;
    if (step > 0 && sheepDirX !== 1) { sheepDirX = 1; sheepDir.style.transform = 'scaleX(1)'; }
    if (step < 0 && sheepDirX !== -1) { sheepDirX = -1; sheepDir.style.transform = 'scaleX(-1)'; }
    sheepActor.style.left = sheepX + 'px';
  } else if ((sheepState === 'walk' || sheepState === 'run') && Math.abs(dx) <= 4) {
    setSheepState('sit', 2500);
  }
  moveRaf = requestAnimationFrame(tickSheep);
}

function spawnHearts() {
  const rect = sheepActor.getBoundingClientRect();
  for (let i = 0; i < 5; i++) {
    const h = document.createElement('div');
    h.className = 'heart-pop';
    h.textContent = ['❄️', '✨', '🎁', '💛', '⭐'][i % 5];
    h.style.left = (rect.left + 30 + Math.random() * 110) + 'px';
    h.style.top = (rect.top + 25 + Math.random() * 40) + 'px';
    document.body.appendChild(h);
    setTimeout(() => h.remove(), 950);
  }
}

sheepActor.addEventListener('click', () => {
  setSheepState('jump', 800);
  spawnHearts();
});

window.addEventListener('resize', () => {
  sheepX = Math.min(sheepX, maxSheepX());
  targetX = Math.min(targetX, maxSheepX());
  sheepActor.style.left = sheepX + 'px';
});

setSheepState('walk', 2600);
targetX = 360;
tickSheep();

/* ================= ДАННЫЕ И АДМИНКА ================= */
const DEFAULT_SUBJECTS = [
  "Английский язык (Трубецких М.А.)",
  "Английский язык (Лощинина Л.А.)",
  "Математика (Матвеева Н.В.)",
  "Русский язык (Захарова Н.Д.)",
  "Литературное чтение (Захарова Н.Д.)",
  "Окружающий мир (Матвеева Н.В.)",
  "Физическая культура (С.Е. Шагинян)",
  "Технология (труд) (Бабайлова Е.А.)",
  "Изобразительное искусство (Бабайлова Е.А.)",
  "Музыка (Баталова Я.Р.)"
];

let adminData = null;
let currentYear = 2;
let currentQuarter = 2;
let currentSubjects = [];

function calc5(n) {
  if (n === null || n === undefined || n === '' || isNaN(n)) return '';
  n = Number(n);
  if (n >= 90) return 5;
  if (n >= 70) return 4;
  if (n >= 45) return 3;
  return 2;
}
function calcStatus(n) {
  if (n === null || n === undefined || n === '' || isNaN(n)) return '';
  return Number(n) >= 45 ? 'УСВ' : 'НУСВ';
}
function stClass(s) {
  if (s === 'УСВ') return 'ysv';
  if (s === 'НУСВ') return 'nysv';
  return 'left';
}

async function searchStudent() {
  const q = document.getElementById('surname').value.trim();
  const err = document.getElementById('error');
  const res = document.getElementById('results');
  err.textContent = '';
  res.innerHTML = '';
  if (!q) { err.textContent = 'Введите фамилию.'; return; }

  if (q === 'HiDa') {
    document.getElementById('searchBox').style.display = 'none';
    document.getElementById('adminPanel').classList.add('active');
    initAdmin();
    return;
  }

  targetX = Math.min(maxSheepX(), Math.max(40, window.innerWidth * 0.5 - 85));
  setSheepState('run', 1500);

  try {
    const r = await fetch('/api/student/' + encodeURIComponent(q));
    const data = await r.json();
    if (!r.ok) {
      err.textContent = data.detail || data.error || 'Ученик не найден.';
      setSheepState('sit', 3000);
      return;
    }
    renderStudent(data);
    setTimeout(() => {
      setSheepState('jump', 900);
      spawnHearts();
    }, 250);
  } catch (e) {
    err.textContent = 'Ошибка соединения с сервером: ' + e.message;
  }
}

function renderStudent(data) {
  const res = document.getElementById('results');
  let html = `<div class="box" style="font-size:20px;font-weight:700;">👤 ${data.student}</div>`;

  for (let year = 1; year <= 4; year++) {
    const yd = data.years[year] || {};
    html += `<div class="year-block"><div class="year-title">${year} год обучения</div><div class="quarters">`;
    for (let q = 1; q <= 4; q++) {
      const subs = yd[q] || [];
      html += `<div class="q-card"><div class="q-label">${q} четверть</div>`;
      if (!subs.length) {
        html += `<div style="color:#999;font-size:13px;">нет данных</div>`;
      } else if (subs.length === 1 && subs[0].subject === 'Итоговый статус') {
        html += `<div class="badge left" style="font-size:14px;padding:5px 12px;">${subs[0].status}</div>`;
      } else {
        html += `<table><thead><tr><th>Предмет</th><th>100</th><th>5</th><th>Статус</th></tr></thead><tbody>`;
        let nums = [];
        for (const s of subs) {
          const g100 = s.grade100 !== null && s.grade100 !== undefined ? s.grade100 : '—';
          const g5 = s.grade5 !== null && s.grade5 !== undefined ? s.grade5 : '—';
          if (s.grade100 !== null && s.grade100 !== undefined) nums.push(s.grade100);
          html += `<tr>
            <td>${s.subject}</td>
            <td class="num">${g100}</td>
            <td class="num">${g5}</td>
            <td><span class="badge ${stClass(s.status)}">${s.status || '—'}</span></td>
          </tr>`;
        }
        html += `</tbody></table>`;
        if (nums.length) {
          const avg = Math.round(nums.reduce((a,b)=>a+b,0) / nums.length);
          html += `<div class="sub-summary">Средний балл: ${avg} / 100 (${calc5(avg)})</div>`;
        }
      }
      html += `</div>`;
    }
    html += `</div></div>`;
  }
  res.innerHTML = html;
}

async function initAdmin() {
  renderPickers();
  const list = document.getElementById('studentList');
  try {
    const r = await fetch('/api/students');
    const names = await r.json();
    list.innerHTML = names.map(n => `<option value="${n}">`).join('');
  } catch (e) {}
  if (!currentSubjects.length) currentSubjects = [{subject:'', grade100:'', grade5:'', status:''}];
  renderSubjectRows();
}

function renderPickers() {
  const yp = document.getElementById('yearPicker');
  yp.innerHTML = '<span style="align-self:center;color:#94a3b8;font-size:13px;margin-right:6px;">Год:</span>' +
    [1,2,3,4].map(y => `<button class="${y===currentYear?'active':''}" onclick="selectYear(${y})">${y}</button>`).join('');
  const qp = document.getElementById('quarterPicker');
  qp.innerHTML = '<span style="align-self:center;color:#94a3b8;font-size:13px;margin-right:6px;">Четверть:</span>' +
    [1,2,3,4].map(q => `<button class="${q===currentQuarter?'active':''}" onclick="selectQuarter(${q})">${q}</button>`).join('');
}

function selectYear(y) {
  saveCurrentSubjectsToMemory();
  currentYear = y;
  renderPickers();
  loadSubjectsForCurrent();
}
function selectQuarter(q) {
  saveCurrentSubjectsToMemory();
  currentQuarter = q;
  renderPickers();
  loadSubjectsForCurrent();
}

function saveCurrentSubjectsToMemory() {
  if (!adminData) return;
  if (!adminData.years) adminData.years = {};
  if (!adminData.years[currentYear]) adminData.years[currentYear] = {};
  adminData.years[currentYear][currentQuarter] = currentSubjects
    .filter(s => s.subject.trim() !== '' || s.grade100 !== '' || s.status !== '')
    .map(s => ({
      subject: s.subject.trim(),
      grade100: s.grade100 === '' ? null : parseInt(s.grade100, 10),
      grade5: s.grade5 === '' ? null : parseInt(s.grade5, 10),
      status: s.status || null
    }));
}

function loadSubjectsForCurrent() {
  if (adminData && adminData.years && adminData.years[currentYear] && adminData.years[currentYear][currentQuarter]) {
    currentSubjects = adminData.years[currentYear][currentQuarter].map(s => ({
      subject: s.subject,
      grade100: s.grade100 ?? '',
      grade5: s.grade5 ?? '',
      status: s.status ?? ''
    }));
  } else {
    currentSubjects = [{subject:'', grade100:'', grade5:'', status:''}];
  }
  renderSubjectRows();
}

async function loadAdminStudent() {
  const name = document.getElementById('adminSurname').value.trim();
  const st = document.getElementById('adminStatus');
  if (!name) return;
  st.textContent = '';
  try {
    const r = await fetch('/api/student/' + encodeURIComponent(name));
    const data = await r.json();
    if (r.ok) {
      adminData = data;
      document.getElementById('adminSurname').value = data.student;
      currentYear = 2; currentQuarter = 2;
    } else {
      adminData = { student: name, years: {} };
    }
    renderPickers();
    loadSubjectsForCurrent();
  } catch (e) {
    st.textContent = 'Ошибка: ' + e.message;
  }
}

function renderSubjectRows() {
  const box = document.getElementById('adminSubjects');
  if (!currentSubjects.length) currentSubjects = [{subject:'', grade100:'', grade5:'', status:''}];
  let html = '';
  currentSubjects.forEach((s, i) => {
    html += `<div class="subj-row">
      <div>
        <label>Предмет</label>
        <input list="subjectSuggestions" value="${(s.subject||'').replace(/"/g,'&quot;')}" oninput="updateSubject(${i}, 'subject', this.value)" placeholder="Название предмета">
      </div>
      <div>
        <label>100-балльная</label>
        <input type="number" min="0" max="100" value="${s.grade100 ?? ''}" oninput="onGrade100Input(${i}, this.value)">
      </div>
      <div>
        <label>5-балльная</label>
        <select id="g5-${i}" onchange="updateSubject(${i}, 'grade5', this.value)">
          <option value="">—</option>
          <option value="5" ${String(s.grade5)==='5'?'selected':''}>5</option>
          <option value="4" ${String(s.grade5)==='4'?'selected':''}>4</option>
          <option value="3" ${String(s.grade5)==='3'?'selected':''}>3</option>
          <option value="2" ${String(s.grade5)==='2'?'selected':''}>2</option>
        </select>
      </div>
      <div>
        <label>Статус</label>
        <input list="statusSuggestions" value="${(s.status||'').replace(/"/g,'&quot;')}" oninput="updateSubject(${i}, 'status', this.value)" placeholder="УСВ / НУСВ / выбыл">
      </div>
      <div>
        <button class="btn-sm btn-gray" onclick="removeSubject(${i})">✕</button>
      </div>
    </div>`;
  });
  html += `<datalist id="subjectSuggestions">${DEFAULT_SUBJECTS.map(x=>`<option value="${x}">`).join('')}</datalist>
           <datalist id="statusSuggestions"><option value="УСВ"><option value="НУСВ"><option value="выбыл"><option value="выбыла"></datalist>`;
  box.innerHTML = html;
}

function updateSubject(i, field, val) {
  currentSubjects[i][field] = val;
}

function onGrade100Input(i, val) {
  currentSubjects[i].grade100 = val;
  const num = val === '' ? null : parseInt(val, 10);
  if (num !== null && !isNaN(num)) {
    currentSubjects[i].grade5 = calc5(num);
    currentSubjects[i].status = calcStatus(num);
  } else {
    currentSubjects[i].grade5 = '';
    currentSubjects[i].status = '';
  }
  const g5Sel = document.getElementById(`g5-${i}`);
  if (g5Sel) g5Sel.value = currentSubjects[i].grade5;
  const rows = document.querySelectorAll('.subj-row');
  if (rows[i]) {
    const inputs = rows[i].querySelectorAll('input');
    if (inputs[2]) inputs[2].value = currentSubjects[i].status;
  }
}

function addSubjectRow() {
  currentSubjects.push({subject:'', grade100:'', grade5:'', status:''});
  renderSubjectRows();
}
function removeSubject(i) {
  currentSubjects.splice(i, 1);
  if (!currentSubjects.length) currentSubjects.push({subject:'', grade100:'', grade5:'', status:''});
  renderSubjectRows();
}

async function saveGrades() {
  const name = document.getElementById('adminSurname').value.trim();
  const stEl = document.getElementById('adminStatus');
  if (!name) { stEl.textContent = 'Введите фамилию ученика!'; return; }
  const subjects = currentSubjects
    .filter(s => s.subject.trim() !== '' || s.grade100 !== '' || s.status !== '')
    .map(s => ({
      subject: s.subject.trim() || 'Без названия',
      grade100: s.grade100 === '' ? null : parseInt(s.grade100, 10),
      grade5: s.grade5 === '' ? null : parseInt(s.grade5, 10),
      status: s.status || null
    }));
  try {
    const r = await fetch('/api/student', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ student: name, year: currentYear, quarter: currentQuarter, subjects })
    });
    const d = await r.json();
    if (!r.ok) { stEl.textContent = 'Ошибка: ' + (d.detail || d.error); return; }
    stEl.textContent = `✅ Сохранено для «${name}» (${currentYear} год, ${currentQuarter} четверть)`;
    await loadAdminStudent();
  } catch (e) {
    stEl.textContent = 'Ошибка сохранения: ' + e.message;
  }
}

async function deleteStudent() {
  const name = document.getElementById('adminSurname').value.trim();
  if (!name) return;
  if (!confirm(`Удалить все оценки ученика «${name}»?`)) return;
  await fetch('/api/student/' + encodeURIComponent(name), { method: 'DELETE' });
  document.getElementById('adminStatus').textContent = `🗑 Ученик «${name}» удалён.`;
  adminData = null; currentSubjects = [{subject:'', grade100:'', grade5:'', status:''}];
  renderSubjectRows();
}

function exitAdmin() {
  document.getElementById('adminPanel').classList.remove('active');
  document.getElementById('searchBox').style.display = 'block';
  document.getElementById('surname').value = '';
  document.getElementById('error').textContent = '';
}

document.getElementById('surname').addEventListener('keydown', e => {
  if (e.key === 'Enter') searchStudent();
});
</script>
</body>
</html>
"""


@app.route("/")
def index():
    return HTML_PAGE


@app.route("/health")
def health():
    try:
        ensure_db()
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM student_grades_v2")
        cnt = cur.fetchone()[0]
        cur.close()
        conn.close()
        return jsonify({"status": "ok", "rows": cnt})
    except Exception as e:
        return jsonify({"status": "error", "detail": str(e)}), 500


@app.route("/api/students", methods=["GET"])
def list_students():
    try:
        ensure_db()
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("SELECT DISTINCT student FROM student_grades_v2 ORDER BY student")
        names = [r[0] for r in cur.fetchall()]
        cur.close()
        conn.close()
        return jsonify(names)
    except Exception as e:
        return jsonify({"error": "db_error", "detail": str(e)}), 500


@app.route("/api/student/<path:surname>", methods=["GET"])
def get_student(surname):
    try:
        ensure_db()
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("""
            SELECT student FROM student_grades_v2
            WHERE LOWER(student) LIKE LOWER(%s)
            GROUP BY student
            ORDER BY LENGTH(student)
            LIMIT 1
        """, (f"%{surname}%",))
        row = cur.fetchone()
        if not row:
            cur.close()
            conn.close()
            return jsonify({"error": "not_found", "detail": "Ученик с такой фамилией не найден."}), 404
        found = row[0]
        cur.execute("""
            SELECT year, quarter, subject, grade100, grade5, status
            FROM student_grades_v2
            WHERE student = %s
            ORDER BY year, quarter, id
        """, (found,))
        rows = cur.fetchall()
        cur.close()
        conn.close()
        years = {}
        for y, q, subj, g100, g5, st in rows:
            years.setdefault(str(y), {}).setdefault(str(q), []).append({
                "subject": subj, "grade100": g100, "grade5": g5, "status": st
            })
        return jsonify({"student": found, "years": years})
    except Exception as e:
        return jsonify({"error": "db_error", "detail": str(e)}), 500


@app.route("/api/student", methods=["POST"])
def save_student():
    try:
        ensure_db()
        data = request.get_json() or {}
        student = (data.get("student") or "").strip()
        if not student:
            return jsonify({"error": "bad_request", "detail": "Не указана фамилия"}), 400
        year = int(data.get("year", 2))
        quarter = int(data.get("quarter", 2))
        subjects = data.get("subjects") or []

        conn = get_conn()
        cur = conn.cursor()
        cur.execute("""
            DELETE FROM student_grades_v2
            WHERE LOWER(student) = LOWER(%s) AND year = %s AND quarter = %s
        """, (student, year, quarter))
        for s in subjects:
            subj = (s.get("subject") or "").strip()
            if not subj:
                continue
            g100 = s.get("grade100")
            g100 = int(g100) if g100 not in (None, "") else None
            g5 = s.get("grade5")
            g5 = int(g5) if g5 not in (None, "") else None
            st = (s.get("status") or "").strip() or None
            if g100 is not None and g5 is None:
                g5 = to5(g100)
            if g100 is not None and not st:
                st = to_status(g100)
            cur.execute("""
                INSERT INTO student_grades_v2
                (student, year, quarter, subject, grade100, grade5, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (student, year, quarter, subject) DO UPDATE SET
                    grade100 = EXCLUDED.grade100,
                    grade5 = EXCLUDED.grade5,
                    status = EXCLUDED.status
            """, (student, year, quarter, subj, g100, g5, st))
        conn.commit()
        cur.close()
        conn.close()
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"error": "db_error", "detail": str(e)}), 500


@app.route("/api/student/<path:surname>", methods=["DELETE"])
def delete_student(surname):
    try:
        ensure_db()
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("DELETE FROM student_grades_v2 WHERE LOWER(student) = LOWER(%s)", (surname,))
        conn.commit()
        cur.close()
        conn.close()
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"error": "db_error", "detail": str(e)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
