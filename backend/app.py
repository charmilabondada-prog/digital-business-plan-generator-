import json
import os
import re
import sqlite3
from datetime import datetime, timezone
from functools import wraps

from flask import Flask, g, jsonify, request, send_file, session
from flask_cors import CORS
from dotenv import load_dotenv
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
os.makedirs(INSTANCE_DIR, exist_ok=True)
DB_PATH = os.environ.get("NORTHSTAR_DB", os.path.join(INSTANCE_DIR, "northstar.sqlite3"))

app = Flask(__name__)
is_render = os.environ.get("RENDER", "").lower() == "true"
is_production = is_render or os.environ.get("APP_ENV", os.environ.get("FLASK_ENV", "")).lower() == "production"
secret_key = os.environ.get("SECRET_KEY")
if is_production and not secret_key:
    raise RuntimeError("SECRET_KEY must be set in the production environment.")
app.secret_key = secret_key or "northstar-local-development-key-change-me"
cookie_samesite = os.environ.get("SESSION_COOKIE_SAMESITE", "None" if is_production else "Lax")
cookie_secure = os.environ.get("SESSION_COOKIE_SECURE", "true" if is_production else "false").lower() == "true"
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE=cookie_samesite,
    SESSION_COOKIE_SECURE=cookie_secure,
)
frontend_origins = {
    "http://localhost:5173",
    "http://127.0.0.1:5173",
}
frontend_url = os.environ.get("FRONTEND_URL", "").strip().rstrip("/")
if frontend_url:
    frontend_origins.add(frontend_url)
CORS(app, supports_credentials=True, origins=sorted(frontend_origins))


def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_error=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.executescript("""
      CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        created_at TEXT NOT NULL
      );
      CREATE TABLE IF NOT EXISTS plans (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        title TEXT NOT NULL,
        industry TEXT NOT NULL DEFAULT '',
        audience TEXT NOT NULL DEFAULT '',
        location TEXT NOT NULL DEFAULT '',
        goal TEXT NOT NULL DEFAULT '',
        idea TEXT NOT NULL,
        startup_budget INTEGER NOT NULL DEFAULT 0,
        summary TEXT NOT NULL DEFAULT '',
        opportunity TEXT NOT NULL DEFAULT '',
        market_analysis TEXT NOT NULL DEFAULT '',
        marketing_strategy TEXT NOT NULL DEFAULT '',
        next_step TEXT NOT NULL DEFAULT '',
        swot TEXT NOT NULL DEFAULT '{}',
        roadmap TEXT NOT NULL DEFAULT '[]',
        financials TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
      );
    """)
    conn.commit()
    conn.close()


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def require_user(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return jsonify(error="Please log in to continue."), 401
        return fn(*args, **kwargs)
    return wrapped


def public_user(row):
    return {"id": row["id"], "name": row["name"], "email": row["email"]}


def plan_dict(row):
    p = dict(row)
    for key in ("swot", "roadmap", "financials"):
        p[key] = json.loads(p[key] or ("{}" if key != "roadmap" else "[]"))
    return p


@app.get("/api/health")
def health():
    return jsonify(status="ok", generator="template")


@app.get("/api/auth/me")
def me():
    if not session.get("user_id"):
        return jsonify(user=None)
    row = db().execute("SELECT id,name,email FROM users WHERE id=?", (session["user_id"],)).fetchone()
    if row is None:
        session.clear()
        return jsonify(user=None)
    return jsonify(user=public_user(row))


@app.post("/api/auth/register")
def register():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    if len(name) < 2:
        return jsonify(error="Please enter your name."), 400
    if not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email):
        return jsonify(error="Please enter a valid email address."), 400
    if len(password) < 8:
        return jsonify(error="Password must be at least 8 characters."), 400
    try:
        cur = db().execute("INSERT INTO users(name,email,password_hash,created_at) VALUES(?,?,?,?)", (name, email, generate_password_hash(password), now()))
        db().commit()
    except sqlite3.IntegrityError:
        return jsonify(error="An account with that email already exists."), 409
    session.clear()
    session["user_id"] = cur.lastrowid
    return jsonify(user={"id": cur.lastrowid, "name": name, "email": email}), 201


@app.post("/api/auth/login")
def login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    row = db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if row is None or not check_password_hash(row["password_hash"], str(data.get("password", ""))):
        return jsonify(error="Email or password wasn’t recognized."), 401
    session.clear()
    session["user_id"] = row["id"]
    return jsonify(user=public_user(row))


@app.post("/api/auth/logout")
def logout():
    session.clear()
    return jsonify(ok=True)


def generate_plan(data):
    idea = str(data.get("idea", "")).strip()
    industry = str(data.get("industry", "")).strip()[:100]
    audience = str(data.get("audience", "")).strip()[:180]
    location = str(data.get("location", "")).strip()[:120]
    goal = str(data.get("goal", "Build a sustainable business")).strip()[:160]
    budget = max(1000, min(250000, int(data.get("budget", 25000) or 25000)))
    words = re.findall(r"[A-Za-z][A-Za-z'-]*", idea)
    title = " ".join(words[:4]).title() if words else "My Business Idea"
    title = title[:80]
    topic = industry or "your chosen market"
    customer = audience or "customers looking for a more convenient, thoughtful solution"
    place = location or "your local community and online"
    monthly = max(3500, round(budget * 0.16))
    revenue = round(max(budget * 2.9, monthly * 12 * 1.35) / 100) * 100
    startup = budget
    ramp = [0.42,0.50,0.59,0.66,0.73,0.79,0.86,0.92,0.97,1.02,1.07,1.12]
    projection = []
    for index, factor in enumerate(ramp):
        projection.append({"month": datetime(2026, index+1, 1).strftime("%b"), "revenue": round(revenue/12*factor), "expenses": round(monthly*(0.88 + index*0.012))})
    lower = idea.lower()
    if any(x in lower for x in ("coffee", "cafe", "café", "restaurant", "food", "bakery")):
        strengths = "A tangible experience can build strong customer habits, word of mouth, and repeat visits."
        risk = "Food and beverage businesses can carry meaningful rent, staffing, inventory, and spoilage costs."
        opportunity = "A focused offer and welcoming experience can help the business become a regular part of customers’ routines."
        channel = "Test a small signature menu, build local partnerships, and invite nearby customers through soft-opening events."
    elif any(x in lower for x in ("app", "software", "platform", "saas", "digital")):
        strengths = "A digital offer can reach customers beyond one neighborhood and improve through fast feedback cycles."
        risk = "The concept may need time and investment to earn trust, acquire users, and prove ongoing retention."
        opportunity = "A clear, narrow use case can win an initial audience before the product expands into adjacent needs."
        channel = "Interview target users, launch a focused prototype, and find initial customers in communities they already trust."
    else:
        strengths = "A clearly defined customer and hands-on founder insight can make the early offer distinctive."
        risk = "As a new business, awareness and repeatable customer acquisition will take deliberate testing."
        opportunity = "A focused niche and attentive service can create a loyal first customer base and a strong referral loop."
        channel = "Start with direct outreach and a small pilot, then use customer stories and referrals to grow efficiently."
    timestamp = now()
    return {
        "title": title, "industry": industry, "audience": audience, "location": location, "goal": goal,
        "idea": idea, "startup_budget": budget,
        "summary": f"{title} is a business concept built around {idea[0].lower()+idea[1:] if idea else 'a clear customer need'}. It aims to serve {customer} in {place}. The strongest first move is to validate the offer with real customers, keep the launch focused, and build repeatable delivery before scaling.",
        "opportunity": f"The opportunity is to solve a specific, recurring need for {customer}. In {topic}, customers value clear benefits, reliability, and an experience that feels designed around them. Begin with a small, well-defined offer and use direct feedback to learn which parts deserve investment.",
        "market_analysis": f"The initial market is {customer} in {place}. Existing alternatives may include established providers, DIY solutions, and newer niche businesses. Validate demand through 10–15 customer conversations, a competitor price and feature review, and a small paid pilot. Track willingness to pay, purchase frequency, and the reasons customers choose an alternative.",
        "marketing_strategy": f"Position the business as a practical, customer-centered option in {topic}. Lead with the concrete outcome customers want, support it with early testimonials, and make the first purchase simple. {channel} Review conversion, repeat purchase, and referral rates monthly before increasing spend.",
        "next_step": "Talk with five prospective customers this week. Ask how they solve this problem today, what frustrates them, and what they would pay for a better option. Use what you hear to define one small paid test.",
        "swot": {
            "strengths": strengths,
            "weaknesses": "Early brand recognition, customer data, and operating routines will be limited. The founder may need to balance delivery, sales, and administration with a lean team.",
            "opportunities": opportunity,
            "threats": risk + " Broader economic shifts and competitive responses could affect demand or margins."
        },
        "roadmap": [
            {"period":"DAYS 1–30 · LEARN","title":"Validate the customer need","description":"Interview prospective customers, map the alternatives they use, and test a clear offer and price with a small landing page or direct outreach."},
            {"period":"DAYS 31–60 · TEST","title":"Run a focused pilot","description":"Serve a small group of paying early customers. Track delivery time, acquisition cost, feedback, and whether customers come back or refer someone."},
            {"period":"DAYS 61–90 · REFINE","title":"Build a repeatable routine","description":"Use pilot results to refine pricing and operations. Set a monthly cash review and choose one reliable channel before expanding the offer."}
        ],
        "financials": {"startup_cost":startup,"monthly_expenses":monthly,"year1_revenue":revenue,"break_even_month":max(4,min(12,round(startup/max(1,revenue/12-monthly))+5)),"growth_rate":20,"monthly_projection":projection},
        "created_at":timestamp, "updated_at":timestamp
    }


@app.get("/api/plans")
@require_user
def list_plans():
    rows = db().execute("SELECT * FROM plans WHERE user_id=? ORDER BY updated_at DESC", (session["user_id"],)).fetchall()
    return jsonify(plans=[plan_dict(row) for row in rows])


@app.post("/api/plans/generate")
@require_user
def create_plan():
    data = request.get_json(silent=True) or {}
    idea = str(data.get("idea", "")).strip()
    if len(idea) < 10:
        return jsonify(error="Please add a little more detail about your idea (at least 10 characters)."), 400
    p = generate_plan(data)
    cols = ["user_id","title","industry","audience","location","goal","idea","startup_budget","summary","opportunity","market_analysis","marketing_strategy","next_step","swot","roadmap","financials","created_at","updated_at"]
    values = [session["user_id"]] + [json.dumps(p[k], ensure_ascii=False) if k in ("swot","roadmap","financials") else p[k] for k in cols[1:]]
    cur = db().execute(f"INSERT INTO plans({','.join(cols)}) VALUES({','.join('?' for _ in cols)})", values)
    db().commit()
    row = db().execute("SELECT * FROM plans WHERE id=? AND user_id=?", (cur.lastrowid, session["user_id"])).fetchone()
    return jsonify(plan=plan_dict(row)), 201


def get_owned_plan(plan_id):
    return db().execute("SELECT * FROM plans WHERE id=? AND user_id=?", (plan_id, session["user_id"])).fetchone()


@app.get("/api/plans/<int:plan_id>")
@require_user
def get_plan(plan_id):
    row = get_owned_plan(plan_id)
    if not row:
        return jsonify(error="Business plan not found."), 404
    return jsonify(plan=plan_dict(row))


@app.put("/api/plans/<int:plan_id>")
@require_user
def update_plan(plan_id):
    row = get_owned_plan(plan_id)
    if not row:
        return jsonify(error="Business plan not found."), 404
    data = request.get_json(silent=True) or {}
    allowed = {"title":"title","industry":"industry","audience":"audience","location":"location","goal":"goal","idea":"idea","startup_budget":"startup_budget","summary":"summary","opportunity":"opportunity","market_analysis":"market_analysis","marketing_strategy":"marketing_strategy","next_step":"next_step","swot":"swot","roadmap":"roadmap","financials":"financials"}
    updates = []
    values = []
    for key, column in allowed.items():
        if key in data:
            value = data[key]
            updates.append(f"{column}=?")
            values.append(json.dumps(value, ensure_ascii=False) if key in ("swot","roadmap","financials") else value)
    updates.append("updated_at=?")
    values.extend([now(), plan_id, session["user_id"]])
    db().execute(f"UPDATE plans SET {','.join(updates)} WHERE id=? AND user_id=?", values)
    db().commit()
    return jsonify(plan=plan_dict(get_owned_plan(plan_id)))


@app.delete("/api/plans/<int:plan_id>")
@require_user
def delete_plan(plan_id):
    cur = db().execute("DELETE FROM plans WHERE id=? AND user_id=?", (plan_id, session["user_id"]))
    db().commit()
    if cur.rowcount == 0:
        return jsonify(error="Business plan not found."), 404
    return jsonify(ok=True)


@app.get("/api/plans/<int:plan_id>/pdf")
@require_user
def plan_pdf(plan_id):
    row = get_owned_plan(plan_id)
    if not row:
        return jsonify(error="Business plan not found."), 404
    try:
        from io import BytesIO
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import inch
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
        p = plan_dict(row)
        stream = BytesIO()
        doc = SimpleDocTemplate(stream, pagesize=letter, rightMargin=.72*inch, leftMargin=.72*inch, topMargin=.7*inch, bottomMargin=.7*inch, title=p["title"]+" — Business Plan", author="Northstar")
        styles = getSampleStyleSheet()
        styles.add(ParagraphStyle(name="Brand", parent=styles["Normal"], textColor=colors.HexColor("#568568"), fontSize=9, leading=14, spaceAfter=8))
        styles.add(ParagraphStyle(name="Section", parent=styles["Heading2"], textColor=colors.HexColor("#263b2d"), spaceBefore=16, spaceAfter=7))
        styles.add(ParagraphStyle(name="BodyNorthstar", parent=styles["BodyText"], leading=16, textColor=colors.HexColor("#56605a"), spaceAfter=7))
        safe = lambda v: str(v or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")
        story = [Paragraph("NORTHSTAR  /  BUSINESS PLAN", styles["Brand"]), Paragraph(safe(p["title"]), styles["Title"]), Paragraph(safe(p.get("industry") or "Business concept")+(" · "+safe(p["location"]) if p.get("location") else ""), styles["BodyNorthstar"]), Spacer(1,10)]
        sections = [("Business overview",p["summary"]),("The opportunity",p["opportunity"]),("Market analysis",p["market_analysis"]),("Marketing strategy",p["marketing_strategy"]),("Next best step",p["next_step"])]
        for heading, content in sections:
            story.extend([Paragraph(safe(heading),styles["Section"]),Paragraph(safe(content),styles["BodyNorthstar"])])
        story.append(Paragraph("SWOT analysis",styles["Section"]))
        swot = p["swot"]
        for k in ("strengths","weaknesses","opportunities","threats"):
            story.append(Paragraph("<b>"+k.title()+"</b> — "+safe(swot.get(k)),styles["BodyNorthstar"]))
        f=p["financials"]
        story.append(Paragraph("Financial snapshot",styles["Section"]))
        table=Table([["Startup cost","Monthly expenses","Year 1 revenue","Break-even"],[f"${f.get('startup_cost',0):,.0f}",f"${f.get('monthly_expenses',0):,.0f}",f"${f.get('year1_revenue',0):,.0f}",f"Month {f.get('break_even_month',8)}"]],colWidths=[1.55*inch]*4)
        table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#edf3ed")),("TEXTCOLOR",(0,0),(-1,0),colors.HexColor("#45664c")),("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),("FONTNAME",(0,1),(-1,1),"Helvetica-Bold"),("FONTSIZE",(0,0),(-1,-1),9),("BOTTOMPADDING",(0,0),(-1,-1),9),("TOPPADDING",(0,0),(-1,-1),9),("GRID",(0,0),(-1,-1),.5,colors.HexColor("#dfe6dd"))]))
        story.append(table)
        story.append(Paragraph("First 90 days",styles["Section"]))
        for step in p.get("roadmap",[]): story.append(Paragraph("<b>"+safe(step.get("period"))+" · "+safe(step.get("title"))+"</b><br/>"+safe(step.get("description")),styles["BodyNorthstar"]))
        story.append(Spacer(1,12)); story.append(Paragraph("Planning estimates are illustrative and should be refined with customer research and actual supplier quotes.",styles["Italic"]))
        doc.build(story)
        stream.seek(0)
        filename = re.sub(r"[^a-z0-9-]+", "-", p["title"].lower()).strip("-") or "business-plan"
        return send_file(stream, mimetype="application/pdf", as_attachment=True, download_name=filename+"-business-plan.pdf")
    except ImportError:
        return jsonify(error="PDF support is unavailable. Install the backend dependencies and restart the server."), 503


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")), debug=os.environ.get("FLASK_DEBUG") == "1")
