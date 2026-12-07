"""SkillSwap engine: skill extraction, safety checks, swap/chain finding, fairness, session plans."""
import json
import re
from pathlib import Path

from ai import ai_available, ask_ai, parse_json

BASE_DIR = Path(__file__).parent


def _find_data_file(name):
    """Find e.g. skills_taxonomy.json in data/ or next to app.py, even if the name has spaces or a (1) suffix."""
    for folder in (BASE_DIR / "data", BASE_DIR):
        if folder.is_dir():
            for f in sorted(folder.glob("*.json")):
                if f.stem.lower().replace(" ", "_").replace("-", "_").startswith(name):
                    return f
    raise FileNotFoundError(
        f"Could not find {name}.json. Put it in a folder called 'data' next to app.py "
        f"(looked in {BASE_DIR / 'data'} and {BASE_DIR}).")
LEVELS = {"low": 0, "medium": 1, "high": 2}


# ---------- data ----------
def load_skills():
    items = json.loads(_find_data_file("skills_taxonomy").read_text(encoding="utf-8"))
    return {s["id"]: s for s in items}


def load_profiles():
    return json.loads(_find_data_file("sample_profiles").read_text(encoding="utf-8"))


def ensure_skills(skills, ids):
    """Skills the AI discovers that are not in the taxonomy get a default entry."""
    for sid in ids:
        if sid not in skills:
            skills[sid] = {"id": sid, "name": sid.replace("_", " ").title(), "category": "Other",
                           "synonyms": [], "basics_hours": 4, "reuse": False}


# ---------- skill extraction ----------
def keyword_extract(text, skills):
    t = text.lower()
    return [sid for sid, s in skills.items() if any(k in t for k in s["synonyms"])]


def _clean_ids(items):
    out = []
    for x in items:
        sid = re.sub(r"[^a-z0-9_]", "", str(x).strip().lower().replace(" ", "_").replace("-", "_"))
        if sid and sid not in out:
            out.append(sid)
    return out


def _extract_prompt(profile, skills):
    skill_lines = "\n".join(f"{sid}: {s['name']}" for sid, s in skills.items())
    return f"""Read this member profile of a community skill-swap app.

SKILL LIST (id: name):
{skill_lines}

TEXT - what they can teach: {profile['teach_text']}
TEXT - what they want to learn: {profile['learn_text']}

Reply with JSON only, in exactly this shape:
{{"teach": ["skill_id"], "learn": ["skill_id"], "risk": "low|medium|high", "risk_reasons": ["short reason"]}}

Rules:
- Use ids from the SKILL LIST. Only if a clearly stated skill is missing from the list, add a short new snake_case id.
- Include only skills the person clearly states. Do not guess.
- risk is high or medium if the text asks for money, asks to move to private contact (phone/WhatsApp), promises guaranteed gains, or looks like a scam. Otherwise low."""


# ---------- safety ----------
PAY = re.compile(r"(₹|\brs\.?\s*\d|\b(pay first|pay me|payment|paid|per session|rupees?|fees?|charges?)\b)", re.I)
CONTACT = re.compile(r"(whatsapp|telegram|instagram|call me|dm me|\b[6-9]\d[0-9xX]{8}\b|[\w.+-]+@[\w-]+\.[\w.]+)", re.I)
SCAM = re.compile(r"(guaranteed|double your money|get rich|risk[- ]free)", re.I)


def rule_safety(profile, teach_ids):
    """Deterministic rules. Only these can block a member; the AI can only raise a review flag."""
    text = f"{profile['teach_text']} {profile['learn_text']}"
    pay, contact, scam = PAY.search(text), CONTACT.search(text), SCAM.search(text)
    reasons = []
    if pay:
        reasons.append("Asks for money - this platform is for free skill swaps")
    if contact:
        reasons.append("Shares or asks for off-platform contact details")
    if scam:
        reasons.append("Uses scam-like promises")
    if "stock_trading" in teach_ids:
        reasons.append("Financial advice - needs human review")
    level = "medium" if reasons else "low"
    if scam or (pay and contact):
        level = "high"
    return level, reasons


def analyze_profile(profile, skills, use_ai=True):
    teach = keyword_extract(profile["teach_text"], skills)
    learn = keyword_extract(profile["learn_text"], skills)
    source = "offline keywords"
    ai_level, ai_reasons = "low", []
    if use_ai and ai_available():
        try:
            data = parse_json(ask_ai(_extract_prompt(profile, skills),
                                     system="You extract structured data. Reply with JSON only.", json_mode=True))
            teach = _clean_ids(data.get("teach", [])) or teach
            learn = _clean_ids(data.get("learn", [])) or learn
            if data.get("risk") in ("medium", "high"):
                ai_level = "medium"  # AI can only ask for review, never block
            ai_reasons = [str(r) for r in data.get("risk_reasons", [])][:2] if ai_level == "medium" else []
            source = "AI"
        except Exception as e:  # network, key, quota, bad JSON -> graceful fallback
            source = f"offline keywords (AI error: {type(e).__name__})"
    level, reasons = rule_safety(profile, teach)
    if LEVELS[ai_level] > LEVELS[level]:
        level = ai_level
    for r in ai_reasons:
        if r not in reasons:
            reasons.append("AI review: " + r)
    return {"teach": teach, "learn": learn, "risk": level, "reasons": reasons, "source": source}


# ---------- matching ----------
def modes_compatible(a, b):
    return a["mode"] == "both" or b["mode"] == "both" or a["mode"] == b["mode"]


def slots_overlap(a, b):
    return "anytime" in (a["availability"], b["availability"]) or a["availability"] == b["availability"]


def build_edges(profiles, analysis):
    """Edge A -> B means: A can teach B something B wants (and they can meet in the same way)."""
    pmap = {p["id"]: p for p in profiles}
    nodes = [p["id"] for p in profiles if analysis[p["id"]]["risk"] != "high"]
    edges = {n: {} for n in nodes}
    for a in nodes:
        for b in nodes:
            if a == b or not modes_compatible(pmap[a], pmap[b]):
                continue
            shared = sorted(set(analysis[a]["teach"]) & set(analysis[b]["learn"]))
            if shared:
                edges[a][b] = shared
    return nodes, edges


def find_cycles(nodes, edges, max_len=5):
    """Every closed loop of 2..max_len people: 2 = direct swap, 3+ = chain swap."""
    order = {n: i for i, n in enumerate(nodes)}
    found = []

    def dfs(start, cur, path):
        for nxt in edges.get(cur, {}):
            if nxt == start and len(path) >= 2:
                found.append(list(path))
            elif nxt not in path and order[nxt] > order[start] and len(path) < max_len:
                dfs(start, nxt, path + [nxt])

    for s in nodes:
        dfs(s, s, [s])
    return found


def describe_cycle(cycle, edges, skills, pmap):
    n = len(cycle)
    steps = [{"teacher": cycle[i], "learner": cycle[(i + 1) % n], "skill": edges[cycle[i]][cycle[(i + 1) % n]][0]}
             for i in range(n)]
    rows = []
    for i, a in enumerate(cycle):
        give = skills[steps[i]["skill"]]["basics_hours"]
        get = skills[steps[i - 1]["skill"]]["basics_hours"]
        rows.append({"id": a, "teaches": steps[i]["skill"], "learns": steps[i - 1]["skill"],
                     "give_h": give, "get_h": get, "credit_h": give - get})
    total = sum(r["give_h"] for r in rows)
    imbalance = sum(abs(r["credit_h"]) for r in rows) / 2
    fairness = round(100 * (1 - imbalance / total)) if total else 100
    slot_ok = sum(slots_overlap(pmap[s["teacher"]], pmap[s["learner"]]) for s in steps)
    return {"people": cycle, "steps": steps, "rows": rows, "fairness": fairness, "hours": total, "slot_ok": slot_ok}


def recommend_plan(cycle_infos):
    """Pick non-overlapping swaps so as many people as possible get a match."""
    chosen, used = [], set()
    for c in sorted(cycle_infos, key=lambda c: (-len(c["people"]), -c["fairness"], -c["slot_ok"])):
        if not used & set(c["people"]):
            chosen.append(c)
            used |= set(c["people"])
    return chosen


def one_way_options(profiles, analysis, covered):
    """For people left out: who could teach them something (paid back later with time credits)."""
    pmap = {p["id"]: p for p in profiles}
    out = []
    for b in profiles:
        if b["id"] in covered or analysis[b["id"]]["risk"] == "high":
            continue
        for sid in analysis[b["id"]]["learn"]:
            teachers = [a["id"] for a in profiles
                        if a["id"] != b["id"] and analysis[a["id"]]["risk"] != "high"
                        and sid in analysis[a["id"]]["teach"] and modes_compatible(a, b)]
            out.append({"learner": b["id"], "skill": sid, "teachers": teachers})
    return out


# ---------- graph drawing (Graphviz DOT text) ----------
def _q(s):
    return str(s).replace('"', "'").replace("\\", "")


def dot_graph(node_ids, edge_list, names, skills, highlight=frozenset()):
    out = ["digraph G {", "rankdir=LR;",
           'node [shape=box, style="rounded,filled", fillcolor="#E8F0FE", fontname="Helvetica"];',
           'edge [fontname="Helvetica", fontsize=10];']
    for n in node_ids:
        out.append(f'"{n}" [label="{_q(names[n])}"];')
    for a, b, sid in edge_list:
        hot = (a, b) in highlight
        color = "#1B7F3B" if hot else "#B0B0B0"
        out.append(f'"{a}" -> "{b}" [label="{_q(skills[sid]["name"])}", color="{color}", '
                   f'fontcolor="{color}", penwidth={2.5 if hot else 1}];')
    out.append("}")
    return "\n".join(out)


# ---------- session plans ----------
def make_session_plan(skill, use_ai=True):
    hours = skill["basics_hours"]
    if use_ai and ai_available():
        try:
            prompt = (f"Create a beginner-friendly peer-teaching plan for '{skill['name']}' of about {hours} hours in total. "
                      "The teacher is a community member, not a professional. Use free or household materials only. "
                      'Reply with JSON only: {"sessions": [{"title": "", "minutes": 0, "topics": ["", ""]}], '
                      '"learner_goal": "", "check_yourself": ["", ""], "safety_note": ""}')
            data = parse_json(ask_ai(prompt, system="You design practical lesson plans. Reply with JSON only.", json_mode=True))
            if data.get("sessions"):
                data["source"] = "AI"
                return data
        except Exception:
            pass
    n = max(1, round(hours / 1.5))
    minutes = round(hours * 60 / n)
    sessions = []
    for i in range(n):
        if i == 0:
            title, topics = "Foundations", [f"What {skill['name']} is and why it is useful",
                                            "Tools or materials needed (free or household items)", "First guided attempt"]
        elif i == n - 1:
            title, topics = "Practice and review", ["Learner does a small real task alone", "Teacher gives feedback",
                                                    "Plan how to keep practising"]
        else:
            title, topics = f"Guided practice {i}", ["Build on the last session", "Learner practises while teacher watches",
                                                     "Fix common mistakes"]
        sessions.append({"title": title, "minutes": minutes, "topics": topics})
    return {"sessions": sessions,
            "learner_goal": f"Be able to do a simple, real {skill['name'].lower()} task without help.",
            "check_yourself": [f"I can explain the basics of {skill['name'].lower()}", "I finished one small task on my own"],
            "safety_note": "Meet in a public place or online. Share no personal contact details until both people agree.",
            "source": "offline template"}
