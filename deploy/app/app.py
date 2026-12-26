"""
UAX Unit 5 — E-Commerce App
Rol C — Application & PaaS Lead: Amaia Martín Grande

App Flask del e-commerce desplegada en AWS Elastic Beanstalk.
Hereda la misma interfaz que definió el Rol B:
  - Puerto 8000
  - Variable `app` exportada
  - Endpoint /health

Pipeline: Terraform (Rol A) → Ansible (Rol B) → Elastic Beanstalk (Rol C)
"""

import os
import sqlite3
from flask import Flask, jsonify, render_template_string

app = Flask(__name__)

# Variables de entorno inyectadas por Elastic Beanstalk / .ebextensions
S3_BUCKET   = os.getenv("S3_BUCKET",      "uax-ecommerce-assets-27ce736e")
AWS_REGION  = os.getenv("AWS_REGION",     "eu-west-1")
DB_PATH     = os.getenv("DATABASE_PATH",  "/tmp/ecommerce.db")
FLASK_ENV   = os.getenv("FLASK_ENV",      "production")
APP_VERSION = os.getenv("APP_VERSION",    "1.0.0")

# ---------- Catálogo de productos (datos de demostración) ----------
PRODUCTS = [
    {"id": 1, "name": "Laptop UAX Pro",   "price": 999.99,  "stock": 15, "category": "Electrónica"},
    {"id": 2, "name": "Mochila Campus",   "price": 49.95,   "stock": 42, "category": "Accesorios"},
    {"id": 3, "name": "Teclado Mecánico", "price": 129.00,  "stock": 8,  "category": "Electrónica"},
    {"id": 4, "name": "Ratón Inalámbrico","price": 39.99,   "stock": 27, "category": "Electrónica"},
    {"id": 5, "name": "Libreta UAX",      "price": 8.50,    "stock": 100,"category": "Papelería"},
]

# ---------- Base de datos ----------

def init_db():
    os.makedirs(os.path.dirname(DB_PATH) if os.path.dirname(DB_PATH) else "/tmp", exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id      INTEGER PRIMARY KEY AUTOINCREMENT,
            product TEXT    NOT NULL,
            qty     INTEGER NOT NULL,
            ts      DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()

def get_order_count():
    try:
        conn = sqlite3.connect(DB_PATH)
        count = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        conn.close()
        return count
    except Exception:
        return 0

# ---------- HTML de la tienda ----------
HOME_HTML = """
<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>UAX E-Commerce — Unit 5</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
  <style>
    :root {
      --bg:      #080c14;
      --surface: #0f1623;
      --card:    #141d2e;
      --border:  rgba(255,255,255,.07);
      --border2: rgba(255,255,255,.12);
      --text:    #f0f4ff;
      --muted:   rgba(240,244,255,.45);
      --accent:  #4f8ef7;
      --accent2: #7eb8ff;
      --green:   #22d4a0;
      --amber:   #f5a623;
      --red:     #f05252;
      --r:       16px;
    }
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    html { scroll-behavior: smooth; }
    body {
      font-family: 'Outfit', sans-serif;
      background: var(--bg);
      color: var(--text);
      min-height: 100vh;
      overflow-x: hidden;
    }

    /* ─── NOISE TEXTURE ─────────────────────── */
    body::before {
      content: '';
      position: fixed; inset: 0; z-index: 0;
      background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='0.04'/%3E%3C/svg%3E");
      opacity: .4;
      pointer-events: none;
    }

    /* ─── GLOW ORBS ─────────────────────────── */
    .orb {
      position: fixed; border-radius: 50%;
      pointer-events: none; z-index: 0;
      filter: blur(80px);
    }
    .orb1 { width: 500px; height: 500px; top: -200px; right: -100px; background: rgba(79,142,247,.12); }
    .orb2 { width: 400px; height: 400px; bottom: 10%; left: -150px; background: rgba(34,212,160,.08); }

    /* ─── NAV ───────────────────────────────── */
    nav {
      position: sticky; top: 0; z-index: 100;
      display: flex; align-items: center; justify-content: space-between;
      padding: 0 2.5rem; height: 62px;
      background: rgba(8,12,20,.8);
      backdrop-filter: blur(20px);
      border-bottom: 1px solid var(--border);
    }
    .logo {
      font-size: 1rem; font-weight: 700; letter-spacing: -.01em;
      color: var(--text);
    }
    .logo em { font-style: normal; color: var(--accent); }
    .nav-pills { display: flex; gap: .5rem; }
    .pill {
      font-size: .7rem; font-weight: 500; letter-spacing: .06em; text-transform: uppercase;
      padding: .3rem .8rem; border-radius: 999px;
      border: 1px solid var(--border2);
      color: var(--muted);
    }
    .pill.live {
      border-color: rgba(34,212,160,.4);
      color: var(--green);
      animation: livepulse 2.5s infinite;
    }
    @keyframes livepulse {
      0%,100%  { opacity: 1; }
      50% { opacity: .6; }
    }

    /* ─── HERO ──────────────────────────────── */
    .hero {
      position: relative; z-index: 1;
      padding: 6rem 2.5rem 5rem;
      max-width: 1200px; margin: 0 auto;
    }
    .hero-kicker {
      display: inline-flex; align-items: center; gap: .5rem;
      font-family: 'JetBrains Mono', monospace;
      font-size: .72rem; color: var(--accent2);
      margin-bottom: 1.5rem;
      opacity: 0; animation: fadeUp .6s .1s ease forwards;
    }
    .hero-kicker::before {
      content: '//'; color: rgba(126,184,255,.4); margin-right: .2rem;
    }
    .hero h1 {
      font-size: clamp(2.8rem, 6vw, 5.2rem);
      font-weight: 800; line-height: 1.0; letter-spacing: -.04em;
      color: var(--text);
      margin-bottom: 1.5rem;
      opacity: 0; animation: fadeUp .6s .2s ease forwards;
    }
    .hero h1 .line2 {
      display: block;
      background: linear-gradient(90deg, var(--accent) 0%, var(--accent2) 50%, var(--green) 100%);
      -webkit-background-clip: text; -webkit-text-fill-color: transparent; background-clip: text;
    }
    .hero-desc {
      font-size: 1.05rem; font-weight: 300; color: var(--muted); line-height: 1.7;
      max-width: 520px; margin-bottom: 3rem;
      opacity: 0; animation: fadeUp .6s .3s ease forwards;
    }

    /* pipeline track */
    .pipeline-track {
      display: flex; align-items: center; gap: 0;
      opacity: 0; animation: fadeUp .6s .4s ease forwards;
    }
    .pipe-step {
      display: flex; align-items: center; gap: .6rem;
      background: var(--surface);
      border: 1px solid var(--border2);
      border-radius: 10px;
      padding: .6rem 1.1rem;
      font-size: .82rem; font-weight: 500;
    }
    .pipe-step .dot {
      width: 8px; height: 8px; border-radius: 50%;
    }
    .pipe-step.done .dot  { background: var(--green); box-shadow: 0 0 8px var(--green); }
    .pipe-step.cur  .dot  { background: var(--accent); box-shadow: 0 0 8px var(--accent); }
    .pipe-connector {
      width: 36px; height: 1px;
      background: linear-gradient(90deg, var(--green), var(--accent));
      position: relative;
    }
    .pipe-connector::after {
      content: ''; position: absolute; right: -4px; top: -3px;
      border-left: 6px solid var(--accent);
      border-top: 4px solid transparent;
      border-bottom: 4px solid transparent;
    }

    /* ─── METRICS ROW ───────────────────────── */
    .metrics {
      position: relative; z-index: 1;
      max-width: 1200px; margin: 0 auto;
      padding: 0 2.5rem;
      display: grid; grid-template-columns: repeat(4, 1fr); gap: 1px;
      background: var(--border);
      border: 1px solid var(--border);
      border-radius: var(--r);
      overflow: hidden;
      margin-bottom: 4rem;
    }
    .metric {
      background: var(--surface);
      padding: 1.4rem 1.8rem;
    }
    .metric-label {
      font-family: 'JetBrains Mono', monospace;
      font-size: .65rem; letter-spacing: .1em; text-transform: uppercase;
      color: var(--muted); margin-bottom: .5rem;
    }
    .metric-val {
      font-size: 1.8rem; font-weight: 700; letter-spacing: -.03em;
      color: var(--text); line-height: 1;
    }
    .metric-sub {
      font-size: .75rem; color: var(--muted); margin-top: .3rem;
    }

    /* ─── SECTION ───────────────────────────── */
    .section {
      position: relative; z-index: 1;
      max-width: 1200px; margin: 0 auto;
      padding: 0 2.5rem 5rem;
    }
    .section-head {
      display: flex; align-items: center; justify-content: space-between;
      margin-bottom: 1.5rem;
    }
    .section-title {
      font-size: .7rem; font-weight: 600; letter-spacing: .12em; text-transform: uppercase;
      color: var(--muted);
    }
    .section-count {
      font-family: 'JetBrains Mono', monospace;
      font-size: .72rem; color: var(--accent);
    }

    /* ─── PRODUCT GRID ──────────────────────── */
    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
      gap: 1px;
      background: var(--border);
      border: 1px solid var(--border);
      border-radius: var(--r);
      overflow: hidden;
    }
    .card {
      background: var(--card);
      padding: 1.8rem;
      position: relative;
      transition: background .25s;
      overflow: hidden;
    }
    .card::after {
      content: '';
      position: absolute; inset: 0;
      background: linear-gradient(135deg, rgba(79,142,247,.06), transparent 60%);
      opacity: 0; transition: opacity .25s;
    }
    .card:hover { background: #18233a; }
    .card:hover::after { opacity: 1; }
    .card-num {
      font-family: 'JetBrains Mono', monospace;
      font-size: .65rem; color: rgba(79,142,247,.4);
      margin-bottom: 1.2rem;
      display: block;
    }
    .card-icon {
      font-size: 1.5rem; margin-bottom: 1rem; display: block;
      line-height: 1;
    }
    .card-cat {
      font-size: .65rem; font-weight: 600; letter-spacing: .1em; text-transform: uppercase;
      color: var(--muted); margin-bottom: .4rem;
    }
    .card-name {
      font-size: 1rem; font-weight: 600; line-height: 1.3;
      color: var(--text); margin-bottom: 1.4rem;
    }
    .card-bottom {
      display: flex; align-items: flex-end; justify-content: space-between;
    }
    .price {
      font-size: 1.5rem; font-weight: 800; letter-spacing: -.03em;
      color: var(--text); line-height: 1;
    }
    .price sup { font-size: .65em; vertical-align: super; font-weight: 500; color: var(--muted); }
    .stock {
      font-size: .7rem; font-weight: 600;
      padding: .25rem .6rem; border-radius: 6px;
    }
    .s-hi  { background: rgba(34,212,160,.1);  color: var(--green); border: 1px solid rgba(34,212,160,.2); }
    .s-med { background: rgba(245,166,35,.1);  color: var(--amber); border: 1px solid rgba(245,166,35,.2); }
    .s-lo  { background: rgba(240,82,82,.1);   color: var(--red);   border: 1px solid rgba(240,82,82,.2); }

    /* ─── INFRA TERMINAL ────────────────────── */
    .terminal {
      background: #060a10;
      border: 1px solid var(--border2);
      border-radius: var(--r);
      overflow: hidden;
      margin-top: 1px;
    }
    .terminal-bar {
      background: var(--surface);
      padding: .7rem 1.2rem;
      display: flex; align-items: center; gap: .5rem;
      border-bottom: 1px solid var(--border);
    }
    .tb { width: 10px; height: 10px; border-radius: 50%; }
    .tb1 { background: #ff5f57; }
    .tb2 { background: #febc2e; }
    .tb3 { background: #28c840; }
    .terminal-bar span {
      font-family: 'JetBrains Mono', monospace;
      font-size: .72rem; color: var(--muted); margin-left: .5rem;
    }
    .terminal-body {
      padding: 1.4rem 1.8rem;
      display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
      gap: 1.2rem 2.5rem;
    }
    .t-row {}
    .t-key {
      font-family: 'JetBrains Mono', monospace;
      font-size: .65rem; color: var(--accent2); margin-bottom: .2rem;
    }
    .t-val {
      font-family: 'JetBrains Mono', monospace;
      font-size: .82rem; color: var(--green);
    }
    .t-status {
      display: flex; gap: .6rem; flex-wrap: wrap;
      padding-top: 1.2rem; border-top: 1px solid var(--border);
      margin-top: .2rem;
    }
    .t-badge {
      font-family: 'JetBrains Mono', monospace;
      font-size: .65rem; font-weight: 500;
      padding: .2rem .65rem; border-radius: 5px;
      display: flex; align-items: center; gap: .4rem;
    }
    .t-badge::before { content: ''; width: 5px; height: 5px; border-radius: 50%; background: currentColor; }
    .t-ok   { background: rgba(34,212,160,.1);  color: var(--green); border: 1px solid rgba(34,212,160,.2); }
    .t-info { background: rgba(79,142,247,.1);  color: var(--accent2); border: 1px solid rgba(79,142,247,.2); }

    /* ─── FOOTER ────────────────────────────── */
    footer {
      position: relative; z-index: 1;
      border-top: 1px solid var(--border);
      padding: 1.5rem 2.5rem;
      display: flex; align-items: center; justify-content: space-between;
    }
    .footer-left {
      font-size: .75rem; color: var(--muted);
    }
    .footer-right {
      font-family: 'JetBrains Mono', monospace;
      font-size: .65rem; color: rgba(79,142,247,.5);
    }

    @media (max-width: 760px) { .metrics { grid-template-columns: 1fr 1fr; margin: 0 1rem 3rem; padding: 0; } .pipeline-track { flex-wrap: wrap; gap: .6rem; } .pipe-connector { display: none; } nav { padding: 0 1rem; } .nav-pills .pill:first-child { display: none; } footer { flex-wrap: wrap; gap: .6rem; } }

    /* ─── ANIMATIONS ────────────────────────── */
    @keyframes fadeUp {
      from { opacity: 0; transform: translateY(18px); }
      to   { opacity: 1; transform: translateY(0); }
    }
    .card { opacity: 0; animation: fadeUp .5s ease both; }
    {% for i in range(10) %}.card:nth-child({{ i+1 }}) { animation-delay: {{ 0.5 + i * 0.07 }}s; }
    {% endfor %}
    .metric { opacity: 0; animation: fadeUp .5s ease both; }
    {% for i in range(4) %}.metric:nth-child({{ i+1 }}) { animation-delay: {{ 0.4 + i * 0.08 }}s; }
    {% endfor %}
  </style>
</head>
<body>

  <div class="orb orb1"></div>
  <div class="orb orb2"></div>

  <!-- NAV -->
  <nav>
    <div class="logo"><em>UAX</em> E-Commerce</div>
    <div class="nav-pills">
      <span class="pill">Unit 5 · DevOps</span>
      <span class="pill">v{{ version }}</span>
      <span class="pill live">● Live</span>
    </div>
  </nav>

  <!-- HERO -->
  <section class="hero">
    <div class="hero-kicker">rol_c / application &amp; paas_lead / amaia_martín</div>
    <h1>
      Automated
      <span class="line2">Deployment.</span>
    </h1>
    <p class="hero-desc">
      Pipeline completo Terraform → Ansible → Elastic Beanstalk.
      Infraestructura como código, configuración automatizada y despliegue PaaS.
    </p>
    <div class="pipeline-track">
      <div class="pipe-step done"><span class="dot"></span> Terraform</div>
      <div class="pipe-connector"></div>
      <div class="pipe-step done"><span class="dot"></span> Ansible</div>
      <div class="pipe-connector"></div>
      <div class="pipe-step cur" ><span class="dot"></span> Elastic Beanstalk</div>
    </div>
  </section>

  <!-- METRICS -->
  <div class="metrics">
    <div class="metric">
      <div class="metric-label">productos</div>
      <div class="metric-val">{{ products|length }}</div>
      <div class="metric-sub">en catálogo</div>
    </div>
    <div class="metric">
      <div class="metric-label">pedidos</div>
      <div class="metric-val">{{ orders }}</div>
      <div class="metric-sub">registrados</div>
    </div>
    <div class="metric">
      <div class="metric-label">región AWS</div>
      <div class="metric-val" style="font-size:1.1rem;padding-top:.35rem">{{ region }}</div>
      <div class="metric-sub">localstack :4566</div>
    </div>
    <div class="metric">
      <div class="metric-label">estado</div>
      <div class="metric-val" style="font-size:1rem;color:var(--green);padding-top:.35rem">healthy</div>
      <div class="metric-sub">/health · 200 OK</div>
    </div>
  </div>

  <!-- PRODUCTS -->
  <section class="section">
    <div class="section-head">
      <span class="section-title">Catálogo de productos</span>
      <span class="section-count">{{ products|length }} items</span>
    </div>

    <div class="grid">
      {% set icons = {'Electrónica': '⚡', 'Accesorios': '◈', 'Papelería': '◻'} %}
      {% for p in products %}
      <div class="card">
        <span class="card-num">{{ '%02d'|format(p.id) }}</span>
        <span class="card-icon">{{ icons.get(p.category, '◆') }}</span>
        <div class="card-cat">{{ p.category }}</div>
        <div class="card-name">{{ p.name }}</div>
        <div class="card-bottom">
          <div class="price"><sup>€</sup>{{ "%.2f"|format(p.price) }}</div>
          <span class="stock {% if p.stock > 20 %}s-hi{% elif p.stock > 5 %}s-med{% else %}s-lo{% endif %}">
            {{ p.stock }} stock
          </span>
        </div>
      </div>
      {% endfor %}
    </div>

    <!-- TERMINAL -->
    <div class="terminal">
      <div class="terminal-bar">
        <span class="tb tb1"></span><span class="tb tb2"></span><span class="tb tb3"></span>
        <span>infrastructure_outputs.sh — rol_c</span>
      </div>
      <div class="terminal-body">
        <div class="t-row"><div class="t-key">app_name</div><div class="t-val">uax-ecommerce</div></div>
        <div class="t-row"><div class="t-key">s3_bucket</div><div class="t-val">{{ s3 }}</div></div>
        <div class="t-row"><div class="t-key">aws_region</div><div class="t-val">{{ region }}</div></div>
        <div class="t-row"><div class="t-key">eb_env</div><div class="t-val">uax-ecommerce-prod</div></div>
        <div class="t-row"><div class="t-key">health_check</div><div class="t-val">:8000/health → 200</div></div>
        <div class="t-row"><div class="t-key">version</div><div class="t-val">{{ version }}</div></div>
      </div>
      <div style="padding: 0 1.8rem 1.4rem">
        <div class="t-status">
          <span class="t-badge t-ok">terraform apply complete</span>
          <span class="t-badge t-ok">ansible provisioned</span>
          <span class="t-badge t-ok">eb deploy complete</span>
          <span class="t-badge t-info">localstack :4566</span>
          <span class="t-badge t-ok">0 errors</span>
        </div>
      </div>
    </div>
  </section>

  <footer>
    <div class="footer-left">
      Amaia Martín Grande &nbsp;·&nbsp; Rol C, despliegue &nbsp;·&nbsp; proyecto en equipo, UAX
    </div>
    <div class="footer-right">unit_5 / role_c / paas_lead</div>
  </footer>

</body>
</html>
"""
# ---------- Rutas ----------

@app.route("/")
def home():
    init_db()
    return render_template_string(
        HOME_HTML,
        products=PRODUCTS,
        version=APP_VERSION,
        s3=S3_BUCKET,
        region=AWS_REGION,
        orders=get_order_count(),
    )

@app.route("/health")
def health():
    """Health check endpoint — usado por Elastic Beanstalk."""
    return jsonify({
        "status":     "ok",
        "role":       "C",
        "app":        "uax-ecommerce",
        "version":    APP_VERSION,
        "s3_bucket":  S3_BUCKET,
        "aws_region": AWS_REGION,
        "flask_env":  FLASK_ENV,
        "db_path":    DB_PATH,
        "pipeline":   "Terraform → Ansible → ElasticBeanstalk",
    })

@app.route("/products")
def products():
    """API de productos en JSON."""
    return jsonify({"products": PRODUCTS, "count": len(PRODUCTS)})

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=8000)