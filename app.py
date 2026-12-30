from flask import Flask, request, jsonify
import os
import re
import psycopg2

app = Flask(__name__)

def to5(n):
    if n is None:
        return None
    if n >= 90: return 5
    if n >= 70: return 4
    if n >= 45: return 3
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
        return u + ("&" if "?" in u else "?") + "sslmode=require" if "sslmode=" not in u else u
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
    cur.execute("SELECT value FROM app_meta WHERE key = 'seed_v4'")
    seeded = cur.fetchone()
    if not seeded:
        for student, rows in SEED_STUDENTS.items():
            for subj, g100, g5, st in rows:
                cur.execute("""
                    INSERT INTO student_grades_v2
                    (student, year, quarter, subject, grade100, grade5, status)
                    VALUES (%s, 1, 2, %s, %s, %s, %s)
                    ON CONFLICT (student, year, quarter, subject) DO NOTHING
                """, (student, subj, g100, g5, st))
        cur.execute("INSERT INTO app_meta (key, value) VALUES ('seed_v4', '1') ON CONFLICT DO NOTHING")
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
  body { font-family: 'Segoe UI', system-ui, sans-serif; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); min-height: 100vh; padding: 20px; color: #333; }
  .container { max-width: 1000px; margin: 0 auto; }
  h1 { color: #fff; text-align: center; margin-bottom: 24px; font-size: 26px; }
  .box { background: #fff; border-radius: 16px; padding: 24px; box-shadow: 0 10px 30px rgba(0,0,0,.2); margin-bottom: 20px; }
  .row { display: flex; gap: 12px; flex-wrap: wrap; }
  input, select { padding: 10px 12px; border: 2px solid #e0e0e0; border-radius: 10px; font-size: 15px; width: 100%; }
  button { padding: 12px 22px; background: #667eea; color: #fff; border: none; border-radius: 10px; font-size: 15px; font-weight: 600; cursor: pointer; }
  button:hover { background: #5568d3; }
  .err { color: #e74c3c; margin-top: 10px; font-size: 14px; }
  .year-block { background: #fff; border-radius: 16px; padding: 20px; margin-bottom: 16px; box-shadow: 0 4px 12px rgba(0,0,0,.1); }
  .year-title { font-size: 18px; font-weight: 700; margin-bottom: 14px; color: #667eea; border-bottom: 2px solid #f0f0f0; padding-bottom: 8px; }
  .quarters { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px,1fr)); gap: 12px; }
  .q-card { background: #f8f9ff; border-radius: 12px; padding: 14px; border: 1px solid #e8eaf6; }
  .q-label { font-size: 14px; font-weight: 700; color: #555; margin-bottom: 8px; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td { padding: 6px 4px; border-bottom: 1px solid #e5e7eb; text-align: left; }
  th { color: #888; font-weight: 600; }
  td.num { font-weight: 700; color: #667eea; white-space: nowrap; }
  .badge { display: inline-block; padding: 2px 8px; border-radius: 12px; font-size: 11px; font-weight: 700; white-space: nowrap; }
  .ysv { background: #d4f5dd; color: #1e7e34; }
  .nysv { background: #ffe0e0; color: #c0392b; }
  .left { background: #eee; color: #666; }
  .sub-summary { margin-top: 8px; font-size: 12px; color: #666; background: #eef1ff; padding: 6px 8px; border-radius: 8px; }
  .admin { display: none; background: #1e293b; color: #e2e8f0; border-radius: 16px; padding: 24px; }
  .admin.active { display: block; }
  .admin h2 { margin-bottom: 16px; text-align: center; }
  .admin label { display: block; font-size: 12px; color: #94a3b8; margin: 8px 0 4px; }
  .admin input, .admin select { background: #0f172a; color: #fff; border-color: #475569; }
  .picker { display: flex; gap: 8px; flex-wrap: wrap; margin: 12px 0; }
  .picker button { background: #334155; padding: 8px 14px; font-size: 14px; }
  .picker button.active { background: #6366f1; }
  .subj-row { background: #334155; border-radius: 10px; padding: 12px; margin-bottom: 10px; display: grid; grid-template-columns: 2fr 1fr 1fr 1fr auto; gap: 8px; align-items: end; }
  @media (max-width: 700px) { .subj-row { grid-template-columns: 1fr; } }
  .actions { display: flex; gap: 10px; margin-top: 16px; flex-wrap: wrap; }
  .btn-gray { background: #64748b; }
  .btn-sm { padding: 8px 12px; font-size: 13px; }
  .ok { color: #4ade80; margin-top: 10px; }
</style>
</head>
<body>
<div class="container">
  <h1>📊 Оценки ученика — 2А класс</h1>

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

<script>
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
let currentYear = 1;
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

  try {
    const r = await fetch('/api/student/' + encodeURIComponent(q));
    const data = await r.json();
    if (!r.ok) {
      err.textContent = data.detail || data.error || 'Ученик не найден.';
      return;
    }
    renderStudent(data);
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
      currentYear = 1; currentQuarter = 2;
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
        cur.close(); conn.close()
        return jsonify({"status": "ok", "rows": cnt})
    except Exception as e:
        return jsonify({"status": "error", "detail": str(e)}), 500

@app.route("/api/students", methods=["GET"])
def list_students():
    try:
        ensure_db()
        conn = get_conn(); cur = conn.cursor()
        cur.execute("SELECT DISTINCT student FROM student_grades_v2 ORDER BY student")
        names = [r[0] for r in cur.fetchall()]
        cur.close(); conn.close()
        return jsonify(names)
    except Exception as e:
        return jsonify({"error": "db_error", "detail": str(e)}), 500

@app.route("/api/student/<path:surname>", methods=["GET"])
def get_student(surname):
    try:
        ensure_db()
        conn = get_conn(); cur = conn.cursor()
        cur.execute("""
            SELECT student FROM student_grades_v2
            WHERE LOWER(student) LIKE LOWER(%s)
            GROUP BY student
            ORDER BY LENGTH(student)
            LIMIT 1
        """, (f"%{surname}%",))
        row = cur.fetchone()
        if not row:
            cur.close(); conn.close()
            return jsonify({"error": "not_found", "detail": "Ученик с такой фамилией не найден."}), 404
        found = row[0]
        cur.execute("""
            SELECT year, quarter, subject, grade100, grade5, status
            FROM student_grades_v2
            WHERE student = %s
            ORDER BY year, quarter, id
        """, (found,))
        rows = cur.fetchall()
        cur.close(); conn.close()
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
        year = int(data.get("year", 1))
        quarter = int(data.get("quarter", 1))
        subjects = data.get("subjects") or []

        conn = get_conn(); cur = conn.cursor()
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
        conn.commit(); cur.close(); conn.close()
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"error": "db_error", "detail": str(e)}), 500

@app.route("/api/student/<path:surname>", methods=["DELETE"])
def delete_student(surname):
    try:
        ensure_db()
        conn = get_conn(); cur = conn.cursor()
        cur.execute("DELETE FROM student_grades_v2 WHERE LOWER(student) = LOWER(%s)", (surname,))
        conn.commit(); cur.close(); conn.close()
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"error": "db_error", "detail": str(e)}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
        return jsonify({"error": "db_error", "detail": str(e)}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
