from flask import Flask, render_template, request, jsonify, redirect, url_for, session
import sqlite3, requests, json, os
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps

app = Flask(__name__)
app.secret_key = "s.satisfy_secret_2024_changeme"
DB = "satisfaccion.db"
OLLAMA_URL = "http://localhost:11434/api/generate"

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                fecha_registro TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS opiniones (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario_id INTEGER NOT NULL,
                fuente TEXT NOT NULL,
                remitente TEXT,
                asunto TEXT,
                contenido TEXT NOT NULL,
                score REAL,
                sentimiento TEXT,
                categoria TEXT,
                keywords TEXT,
                resumen TEXT,
                fecha TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
            );
        """)
        conn.commit()

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "usuario_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

def analizar_con_ollama(contenido, fuente):
    prompt = f"""Eres un analizador de sentimiento de cliente estricto y preciso. Tu única tarea es clasificar el texto y devolver JSON.

REGLAS DE PUNTUACIÓN (sé fiel al tono real del texto, NO uses Neutro si hay emoción clara):
- 9.0-10.0 → Muy Positivo: elogios explícitos, "excelente", "perfecto", "encantado", muy satisfecho
- 7.0-8.9  → Positivo: satisfecho en general, experiencia buena, pocas quejas
- 5.0-6.9  → Neutro: informativo, sin emoción clara, ni positivo ni negativo
- 3.0-4.9  → Negativo: queja concreta, decepción, problema sin resolver, "malo", "mal"
- 0.0-2.9  → Muy Negativo: enfado, insultos, amenaza de abandono, "pésimo", "horrible", "nunca más"

EJEMPLOS:
- "Estoy muy decepcionado, el producto llegó roto" → score: 2.5, sentimiento: Muy Negativo
- "Todo perfecto, repetiré sin duda" → score: 9.5, sentimiento: Muy Positivo
- "El envío tardó más de lo esperado pero el producto está bien" → score: 6.0, sentimiento: Neutro
- "No me gustó nada el servicio de atención" → score: 3.5, sentimiento: Negativo
- "Muy buen servicio, rápido y sin problemas" → score: 8.0, sentimiento: Positivo

TEXTO A ANALIZAR:
"{contenido}"

Responde SOLO con este JSON exacto, sin texto adicional, sin markdown, sin explicaciones:
{{"score": <0.0-10.0>, "sentimiento": "<Muy Positivo|Positivo|Neutro|Negativo|Muy Negativo>", "categoria": "<Producto|Servicio|Soporte|Precio|Entrega|General>", "keywords": "<3 palabras clave separadas por coma>", "resumen": "<resumen objetivo en máximo 15 palabras>"}}"""
    try:
        r = requests.post(OLLAMA_URL, json={
            "model": "llama3",
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.1, "top_p": 0.9, "num_predict": 200}
        }, timeout=90)
        texto = r.json().get("response", "")
        start = texto.find("{")
        end = texto.rfind("}") + 1
        if start != -1 and end > start:
            return json.loads(texto[start:end])
    except Exception as e:
        print(f"Ollama error: {e}")
    return {"score": 5.0, "sentimiento": "Neutro", "categoria": "General", "keywords": "", "resumen": "Sin análisis disponible"}

# ─── AUTH ─────────────────────────────────────────────────────────────────────

@app.route("/login", methods=["GET", "POST"])
def login():
    if "usuario_id" in session:
        return redirect(url_for("index"))
    error = None
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        with get_db() as conn:
            user = conn.execute("SELECT * FROM usuarios WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password"], password):
            session["usuario_id"] = user["id"]
            session["usuario_nombre"] = user["nombre"]
            return redirect(url_for("index"))
        error = "Email o contraseña incorrectos."
    return render_template("login.html", error=error)

@app.route("/registro", methods=["GET", "POST"])
def registro():
    if "usuario_id" in session:
        return redirect(url_for("index"))
    error = None
    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        password2 = request.form.get("password2", "")
        if not nombre or not email or not password:
            error = "Todos los campos son obligatorios."
        elif password != password2:
            error = "Las contraseñas no coinciden."
        elif len(password) < 6:
            error = "La contraseña debe tener al menos 6 caracteres."
        else:
            try:
                with get_db() as conn:
                    conn.execute(
                        "INSERT INTO usuarios (nombre, email, password) VALUES (?, ?, ?)",
                        (nombre, email, generate_password_hash(password))
                    )
                    conn.commit()
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                error = "Ese email ya está registrado."
    return render_template("registro.html", error=error)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# ─── APP ──────────────────────────────────────────────────────────────────────

@app.route("/")
@login_required
def index():
    uid = session["usuario_id"]
    with get_db() as conn:
        total = conn.execute("SELECT COUNT(*) as c FROM opiniones WHERE usuario_id=?", (uid,)).fetchone()["c"]
        avg = conn.execute("SELECT AVG(score) as a FROM opiniones WHERE usuario_id=?", (uid,)).fetchone()["a"] or 0
        sentimientos = conn.execute("SELECT sentimiento, COUNT(*) as cnt FROM opiniones WHERE usuario_id=? GROUP BY sentimiento", (uid,)).fetchall()
        categorias = conn.execute("SELECT categoria, COUNT(*) as cnt FROM opiniones WHERE usuario_id=? GROUP BY categoria", (uid,)).fetchall()
        recientes = conn.execute("SELECT * FROM opiniones WHERE usuario_id=? ORDER BY fecha DESC LIMIT 6", (uid,)).fetchall()
        tendencia = conn.execute("""
            SELECT DATE(fecha) as dia, AVG(score) as avg_score
            FROM opiniones WHERE usuario_id=? GROUP BY DATE(fecha) ORDER BY dia DESC LIMIT 14
        """, (uid,)).fetchall()
    return render_template("index.html",
        total=total, avg=round(avg, 1),
        sentimientos=[dict(r) for r in sentimientos],
        categorias=[dict(r) for r in categorias],
        recientes=[dict(r) for r in recientes],
        tendencia=[dict(r) for r in tendencia]
    )

@app.route("/nueva", methods=["GET", "POST"])
@login_required
def nueva():
    if request.method == "POST":
        data = request.json
        fuente = data.get("fuente", "Manual")
        remitente = data.get("remitente", "")
        asunto = data.get("asunto", "")
        contenido = data.get("contenido", "")
        if not contenido.strip():
            return jsonify({"error": "Contenido vacío"}), 400
        analisis = analizar_con_ollama(contenido, fuente)
        with get_db() as conn:
            conn.execute("""
                INSERT INTO opiniones (usuario_id, fuente, remitente, asunto, contenido, score, sentimiento, categoria, keywords, resumen)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (session["usuario_id"], fuente, remitente, asunto, contenido,
                  analisis["score"], analisis["sentimiento"], analisis["categoria"],
                  analisis["keywords"], analisis["resumen"]))
            conn.commit()
        return jsonify({"ok": True, "analisis": analisis})
    return render_template("nueva.html")

@app.route("/opinion/<int:oid>")
@login_required
def opinion(oid):
    with get_db() as conn:
        op = conn.execute("SELECT * FROM opiniones WHERE id=? AND usuario_id=?", (oid, session["usuario_id"])).fetchone()
    if not op:
        return redirect(url_for("index"))
    return render_template("opinion.html", op=dict(op))

@app.route("/lista")
@login_required
def lista():
    uid = session["usuario_id"]
    filtro = request.args.get("filtro", "")
    sentimiento = request.args.get("sentimiento", "")
    categoria = request.args.get("categoria", "")
    query = "SELECT * FROM opiniones WHERE usuario_id=?"
    params = [uid]
    if filtro:
        query += " AND (contenido LIKE ? OR remitente LIKE ? OR asunto LIKE ?)"
        params += [f"%{filtro}%"] * 3
    if sentimiento:
        query += " AND sentimiento=?"
        params.append(sentimiento)
    if categoria:
        query += " AND categoria=?"
        params.append(categoria)
    query += " ORDER BY fecha DESC"
    with get_db() as conn:
        opiniones = conn.execute(query, params).fetchall()
    return render_template("lista.html",
        opiniones=[dict(o) for o in opiniones],
        filtro=filtro, sentimiento=sentimiento, categoria=categoria)

@app.route("/api/stats")
@login_required
def api_stats():
    uid = session["usuario_id"]
    with get_db() as conn:
        tendencia = conn.execute("""
            SELECT DATE(fecha) as dia, AVG(score) as avg_score, COUNT(*) as cnt
            FROM opiniones WHERE usuario_id=? GROUP BY DATE(fecha) ORDER BY dia
        """, (uid,)).fetchall()
    return jsonify([dict(r) for r in tendencia])

@app.route("/api/delete/<int:oid>", methods=["DELETE"])
@login_required
def delete_opinion(oid):
    with get_db() as conn:
        conn.execute("DELETE FROM opiniones WHERE id=? AND usuario_id=?", (oid, session["usuario_id"]))
        conn.commit()
    return jsonify({"ok": True})

if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=5000)
