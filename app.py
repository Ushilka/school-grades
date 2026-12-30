from flask import Flask, request, jsonify, render_template_string
import os
import psycopg2

app = Flask(__name__)

SEED_DATA = {
    "Абдуллаева Виктория Алиевна": (None, None, "выбыла"),
    "Абызов Богдан Анатольевич": (86, 4, "УСВ"),
    "Амелин Артём Константинович": (71, 4, "УСВ"),
    "Белехов Тимофей Иванович": (None, None, "выбыл"),
    "Белобров Алексей Николаевич": (82, 4, "УСВ"),
    "Васильев Лука Алексеевич": (94, 5, "УСВ"),
    "Васильева Мелания Константиновна": (91, 5, "УСВ"),
    "Волога Юна Дмитриевна": (62, 3, "УСВ"),
    "Гарина Ева Константиновна": (60, 3, "УСВ"),
    "Гринев Алексей Николаевич": (67, 3, "УСВ"),
    "Дивиш Лаура Лукашевна": (84, 4, "УСВ"),
    "Душутин Михаил Юрьевич": (66, 3, "УСВ"),
    "Иванов Тимур Максимович": (72, 4, "УСВ"),
    "Кельман Оливия Артемовна": (99, 5, "УСВ"),
    "Ким Анастасия Дмитриевна": (89, 4, "УСВ"),
    "Куркина Ева Андреевна": (79, 4, "УСВ"),
    "Лупова Дарья Артемовна": (81, 4, "УСВ"),
    "Малышева Есения Алексеевна": (80, 4, "УСВ"),
    "Пронин Светослав Алексеевич": (88, 4, "УСВ"),
    "Сидорова Полина Александровна": (69, 3, "УСВ"),
    "Стрельчик Григорий Иванович": (83, 4, "УСВ"),
    "Тарасов Мирон Алексеевич": (45, 3, "УСВ"),
    "Трушин Никита Антонович": (92, 5, "УСВ"),
    "Украинская Варвара Денисовна": (61, 3, "УСВ"),
    "Фирсова Глафира Викторовна": (92, 5, "УСВ"),
    "Царненко Сергей Витальевич": (None, None, "выбыл"),
    "Шевченко Татьяна Андреевна": (67, 3, "УСВ"),
}

def get_db():
    url = os.environ.get("DATABASE_URL", "")
    if url and "sslmode" not in url:
        sep = "&" if "?" in url else "?"
        url += sep + "sslmode=require"
    return psycopg2.connect(url, connect_timeout=10)

def init_db():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS grades (
            student TEXT NOT NULL,
            year INTEGER NOT NULL,
            quarter INTEGER NOT NULL,
            grade100 INTEGER,
            grade5 INTEGER,
            status TEXT,
            PRIMARY KEY (student, year, quarter)
        )
    """)
    cur.execute("SELECT COUNT(*) FROM grades")
    if cur.fetchone()[0] == 0:
        for name, (g100, g5, st) in SEED_DATA.items():
            cur.execute(
                "INSERT INTO grades (student, year, quarter, grade100, grade5, status) VALUES (%s,1,2,%s,%s,%s) ON CONFLICT DO NOTHING",
                (name, g100, g5, st)
            )
    conn.commit()
    cur.close()
    conn.close()

HTML_PAGE = r"""
<!DOCTYPE html>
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
  input, select { padding: 12px; border: 2px solid #e0e0e0; border-radius: 10px; font-size: 16px; width: 100%; }
  button { padding: 12px 26px; background: #667eea; color: #fff; border: none; border-radius: 10px; font-size: 16px; font-weight: 600; cursor: pointer; }
  button:hover { background: #5568d3; }
  .err { color: #e74c3c; margin-top: 10px; font-size: 14px; }
  .year-block { background: #fff; border-radius: 16px; padding: 20px; margin-bottom: 16px; box-shadow: 0 4px 12px rgba(0,0,0,.1); }
  .year-title { font-size: 18px; font-weight: 700; margin-bottom: 14px; color: #667eea; border-bottom: 2px solid #f0f0f0; padding-bottom: 8px; }
  .quarters { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px,1fr)); gap: 12px; }
  .q-card { background: #f8f9ff; border-radius: 12px; padding: 14px; border: 1px solid #e8eaf6; text-align: center; }
  .q-label { font-size: 13px; color: #888; margin-bottom: 6px; }
  .g5 { font-size: 32px; font-weight: 700; color: #667eea; }
  .g100 { font-size: 13px; color: #888; margin-top: 4px; }
  .badge { display: inline-block; margin-top: 8px; padding: 3px 10px; border-radius: 20px; font-size: 12px; font-weight: 700; }
  .ysv { background: #d4f5dd; color: #1e7e34; }
  .nysv { background: #ffe0e0; color: #c0392b; }
  .left { background: #eee; color: #666; }
  .admin { display: none; background: #1e293b; color: #e2e8f0; border-radius: 16px; padding: 24px; }
  .admin.active { display: block; }
  .admin h2 { margin-bottom: 16px; text-align: center; }
  .admin label { display: block; font-size: 12px; color: #94a3b8; margin: 8px 0 4px; }
  .admin-year { background: #334155; border-radius: 12px; padding: 16px; margin-bottom: 14px; }
  .admin-q { background: #1e293b; border-radius: 10px; padding: 12px; }
  .admin input, .admin select { background: #0f172a; color: #fff; border-color: #475569; }
  .actions { display: flex; gap: 10px; margin-top: 16px; flex-wrap: wrap; }
  .btn-gray { background: #64748b; }
  .ok { color: #4ade80; margin-top: 10px; }
</style>
</head>
<body>
<div class="container">
  <h1>📊 Оценки ученика — 2А класс</h1>

  <div class="box" id="searchBox">
    <label style="font-weight:600;display:block;margin-bottom:8px;">Введите фамилию ребёнка:</label>
    <div class="row">
      <input id="surname" type="text" placeholder="Например: Иванов" autocomplete="off" style="flex:1;">
      <button onclick="searchStudent()">Показать оценки</button>
    </div>
    <div id="error" class="err"></div>
  </div>

  <div id="results"></div>

  <div id="adminPanel" class="admin">
    <h2>🛠 Админка — выставление оценок</h2>
    <label>Фамилия ребёнка:</label>
    <input id="adminSurname" type="text" placeholder="Например: Кельман" onchange="loadAdmin()">
    <div id="adminGrades" style="margin-top:16px;"></div>
    <div class="actions">
      <button onclick="saveGrades()">💾 Сохранить</button>
      <button class="btn-gray" onclick="deleteStudent()">🗑 Удалить ученика</button>
      <button class="btn-gray" onclick="exitAdmin()">← Назад к поиску</button>
    </div>
    <div id="adminStatus" class="ok"></div>
  </div>
</div>

<script>
function to5(n) {
  if (n === null || n === undefined || isNaN(n)) return '';
  if (n >= 90) return 5;
  if (n >= 70) return 4;
  if (n >= 45) return 3;
  return 2;
}
function toStatus(n) {
  if (n === null || n === undefined || isNaN(n)) return '';
  return n >= 45 ? 'УСВ' : 'НУСВ';
}
function statusClass(st) {
  if (st === 'УСВ') return 'ysv';
  if (st === 'НУСВ') return 'nysv';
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
    renderAdmin();
    return;
  }

  const r = await fetch('/api/student/' + encodeURIComponent(q));
  if (!r.ok) { err.textContent = 'Ученик с такой фамилией не найден.'; return; }
  const data = await r.json();

  let html = `<div class="box" style="font-size:20px;font-weight:700;">👤 ${data.student}</div>`;
  for (let year = 1; year <= 4; year++) {
    const yd = data.years[year] || {};
    html += `<div class="year-block"><div class="year-title">${year} год обучения</div><div class="quarters">`;
    for (let qtr = 1; qtr <= 4; qtr++) {
      const qd = yd[qtr];
      html += `<div class="q-card"><div class="q-label">${qtr} четверть</div>`;
      if (qd && qd.status && (qd.grade100 === null || qd.grade100 === undefined)) {
        html += `<div class="badge ${statusClass(qd.status)}">${qd.status}</div>`;
      } else if (qd && qd.grade100 != null) {
        const g5 = qd.grade5 != null ? qd.grade5 : to5(qd.grade100);
        html += `<div class="g5">${g5}</div>
                 <div class="g100">100-балльная: ${qd.grade100}</div>
                 <div class="badge ${statusClass(qd.status || toStatus(qd.grade100))}">${qd.status || toStatus(qd.grade100)}</div>`;
      } else {
        html += `<div style="color:#999;font-size:14px;">нет данных</div>`;
      }
      html += `</div>`;
    }
    html += `</div></div>`;
  }
  res.innerHTML = html;
}

function renderAdmin() {
  let html = '';
  for (let y = 1; y <= 4; y++) {
    html += `<div class="admin-year"><h3 style="color:#a5b4fc;margin-bottom:12px;">${y} год обучения</h3><div class="quarters">`;
    for (let q = 1; q <= 4; q++) {
      html += `<div class="admin-q"><div class="q-label">${q} четверть</div>
        <label>100-балльная</label>
        <input type="number" min="0" max="100" id="g100-${y}-${q}" oninput="autoFill(${y},${q})">
        <label>5-балльная</label>
        <select id="g5-${y}-${q}"><option value="">—</option><option>5</option><option>4</option><option>3</option><option>2</option></select>
        <label>Статус (УСВ / НУСВ / выбыл)</label>
        <input type="text" id="st-${y}-${q}">
      </div>`;
    }
    html += `</div></div>`;
  }
  document.getElementById('adminGrades').innerHTML = html;
}

function autoFill(y, q) {
  const val = document.getElementById(`g100-${y}-${q}`).value;
  const num = val === '' ? null : parseInt(val, 10);
  document.getElementById(`g5-${y}-${q}`).value = to5(num);
  document.getElementById(`st-${y}-${q}`).value = toStatus(num);
}

async function loadAdmin() {
  const name = document.getElementById('adminSurname').value.trim();
  if (!name) return;
  const r = await fetch('/api/student/' + encodeURIComponent(name));
  if (!r.ok) {
    for (let y = 1; y <= 4; y++) for (let q = 1; q <= 4; q++) {
      document.getElementById(`g100-${y}-${q}`).value = '';
      document.getElementById(`g5-${y}-${q}`).value = '';
      document.getElementById(`st-${y}-${q}`).value = '';
    }
    return;
  }
  const data = await r.json();
  document.getElementById('adminSurname').value = data.student;
  for (let y = 1; y <= 4; y++) for (let q = 1; q <= 4; q++) {
    const qd = (data.years[y] && data.years[y][q]) || {};
    document.getElementById(`g100-${y}-${q}`).value = qd.grade100 ?? '';
    document.getElementById(`g5-${y}-${q}`).value = qd.grade5 ?? '';
    document.getElementById(`st-${y}-${q}`).value = qd.status ?? '';
  }
}

async function saveGrades() {
  const name = document.getElementById('adminSurname').value.trim();
  const stEl = document.getElementById('adminStatus');
  if (!name) { stEl.textContent = 'Введите фамилию!'; return; }
  for (let y = 1; y <= 4; y++) for (let q = 1; q <= 4; q++) {
    const g100 = document.getElementById(`g100-${y}-${q}`).value;
    const g5 = document.getElementById(`g5-${y}-${q}`).value;
    const st = document.getElementById(`st-${y}-${q}`).value.trim();
    if (!g100 && !g5 && !st) continue;
    await fetch('/api/student', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        student: name, year: y, quarter: q,
        grade100: g100 ? parseInt(g100, 10) : null,
        grade5: g5 ? parseInt(g5, 10) : null,
        status: st || null
      })
    });
  }
  stEl.textContent = `✅ Сохранено для «${name}»`;
}

async function deleteStudent() {
  const name = document.getElementById('adminSurname').value.trim();
  if (!name) return;
  await fetch('/api/student/' + encodeURIComponent(name), { method: 'DELETE' });
  document.getElementById('adminStatus').textContent = `🗑 Удалено: «${name}»`;
}

function exitAdmin() {
  document.getElementById('adminPanel').classList.remove('active');
  document.getElementById('searchBox').style.display = 'block';
  document.getElementById('surname').value = '';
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
    return render_template_string(HTML_PAGE)

@app.route("/health")
def health():
    try:
        conn = get_db(); conn.close()
        return jsonify({"status": "ok"})
    except Exception as e:
        return jsonify({"status": "error", "detail": str(e)}), 500

@app.route("/api/student/<path:surname>", methods=["GET"])
def get_student(surname):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT student FROM grades WHERE LOWER(student) LIKE LOWER(%s)", (f"%{surname}%",))
    row = cur.fetchone()
    if not row:
        cur.close(); conn.close()
        return jsonify({"error": "not found"}), 404
    found = row[0]
    cur.execute("SELECT year, quarter, grade100, grade5, status FROM grades WHERE student=%s", (found,))
    rows = cur.fetchall()
    cur.close(); conn.close()
    result = {"student": found, "years": {}}
    for y, q, g100, g5, st in rows:
        result["years"].setdefault(str(y), {})[str(q)] = {
            "grade100": g100, "grade5": g5, "status": st
        }
    return jsonify(result)

@app.route("/api/student", methods=["POST"])
def save_student():
    data = request.get_json()
    if not data or not data.get("student"):
        return jsonify({"error": "bad request"}), 400
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO grades (student, year, quarter, grade100, grade5, status)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (student, year, quarter) DO UPDATE SET
            grade100 = EXCLUDED.grade100,
            grade5 = EXCLUDED.grade5,
            status = EXCLUDED.status
    """, (
        data["student"], data["year"], data["quarter"],
        data.get("grade100"), data.get("grade5"), data.get("status")
    ))
    conn.commit(); cur.close(); conn.close()
    return jsonify({"ok": True})

@app.route("/api/student/<path:surname>", methods=["DELETE"])
def delete_student(surname):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM grades WHERE LOWER(student) = LOWER(%s)", (surname,))
    conn.commit(); cur.close(); conn.close()
    return jsonify({"ok": True})

try:
    init_db()
except Exception as e:
    print("DB init warning:", e)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
