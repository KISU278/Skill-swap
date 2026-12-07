"""SkillSwap - swap skills, not money. AI-matched direct swaps and chain swaps.

Run:  streamlit run app.py
(engine.py and ai.py are unchanged - only the interface was redesigned.)
"""
import html
import os
from concurrent.futures import ThreadPoolExecutor

import streamlit as st

import engine
from ai import KEY_VARS, ai_available, provider

st.set_page_config(page_title="SkillSwap", page_icon="🔄", layout="wide")

RISK_LABEL = {"low": "OK", "medium": "Needs review", "high": "Blocked"}
RISK_CLASS = {"low": "ok", "medium": "warn", "high": "bad"}

# ---------- look and motion ----------
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@600;700&family=Nunito+Sans:wght@400;600;700&display=swap');

:root{
  --ink:#0F3D3E; --leaf:#1B7F3B; --sun:#F5B700; --paper:#F7F9F8;
  --line:#DCE6E2; --muted:#5B706B; --warn:#B7791F; --bad:#B42318;
}
html, body, [class*="css"], .stApp { font-family:'Nunito Sans', system-ui, sans-serif; }

/* explicit colours so the app looks the same in Streamlit light or dark mode */
:root { --text:#14201E; }
.stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] { background:var(--paper) !important; color:var(--text) !important; }
.stApp p, .stApp li, .stApp label, .stApp span, .stApp small, .stApp div[data-testid="stMarkdownContainer"],
.stApp [data-testid="stCaptionContainer"], .stApp summary, .stApp [data-baseweb="tab"] { color:var(--text); }
.stApp [data-testid="stCaptionContainer"], .stApp small { color:var(--muted) !important; }
[data-testid="stMetric"], [data-testid="stMetric"] * { color:var(--ink) !important; }
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] * { color:var(--muted) !important; }
.stApp [data-baseweb="input"], .stApp [data-baseweb="textarea"], .stApp [data-baseweb="select"] > div,
.stApp textarea, .stApp input { background:#fff !important; color:var(--text) !important; }
.stApp [data-baseweb="tab"][aria-selected="true"] { color:var(--leaf) !important; }
section[data-testid="stSidebar"] * { color:var(--text); }
.who, .who * { color:#fff !important; }
.stFormSubmitButton > button, .stFormSubmitButton > button * { color:#fff !important; }
.chip { color:#14532D !important; } .chip.want { color:#7A5600 !important; }
.pill.ok { color:#14532D !important; } .pill.warn { color:#7A5600 !important; } .pill.bad { color:var(--bad) !important; }
.kind, .m-top b { color:var(--ink) !important; }
.arrow, .arrow b { color:var(--leaf) !important; }
.fair, .hours, .m-meta, .m-row { color:var(--muted) !important; }
.fair b { color:var(--leaf) !important; }
h1, h2, h3, h4 { font-family:'Bricolage Grotesque', 'Nunito Sans', sans-serif !important; color:var(--ink); letter-spacing:-0.01em; }
.block-container { padding-top:2rem; max-width:1100px; }
footer, #MainMenu { visibility:hidden; }

/* keyframes */
@keyframes fadeUp   { from{opacity:0; transform:translateY(10px)} to{opacity:1; transform:none} }
@keyframes fadeIn   { from{opacity:0} to{opacity:1} }
@keyframes draw     { from{clip-path:inset(-10px 100% -10px 0)} to{clip-path:inset(-10px -10px -10px 0)} }
@keyframes fill     { from{width:0} }
@keyframes pop      { 0%{transform:scale(.9); opacity:0} 70%{transform:scale(1.04)} 100%{transform:scale(1); opacity:1} }

/* hero */
.hero { animation:fadeUp .6s both; margin-bottom:.5rem; }
.hero h1 { font-size:2.6rem; margin:0; }
.hero p  { color:var(--muted); margin:.2rem 0 0; font-size:1.05rem; max-width:60ch; }

/* tabs: smooth underline + content fades in on every switch */
.stTabs [data-baseweb="tab-list"] { gap:.25rem; border-bottom:1px solid var(--line); }
.stTabs [data-baseweb="tab"] { transition:color .2s, background-color .2s; border-radius:8px 8px 0 0; font-weight:600; }
.stTabs [data-baseweb="tab"]:hover { background:rgba(27,127,59,.07); }
.stTabs [data-baseweb="tab-highlight"] { background-color:var(--leaf) !important; transition:all .3s ease; }
.stTabs [data-baseweb="tab-panel"] { animation:fadeUp .35s both; padding-top:1.2rem; }

/* buttons: respond to the press */
.stButton > button, .stFormSubmitButton > button {
  border-radius:10px; font-weight:700; transition:transform .15s ease, box-shadow .2s ease, background-color .2s;
}
.stButton > button:hover, .stFormSubmitButton > button:hover { transform:translateY(-1px); box-shadow:0 4px 14px rgba(15,61,62,.18); }
.stButton > button:active, .stFormSubmitButton > button:active { transform:scale(.97); box-shadow:none; }
.stFormSubmitButton > button { background:var(--leaf); color:#fff; border:none; }

/* inputs and expanders */
[data-baseweb="input"], [data-baseweb="textarea"], [data-baseweb="select"] > div { transition:box-shadow .2s, border-color .2s; }
[data-baseweb="input"]:focus-within, [data-baseweb="textarea"]:focus-within { box-shadow:0 0 0 3px rgba(27,127,59,.18); }
[data-testid="stExpander"] { border-radius:12px; border:1px solid var(--line); transition:border-color .2s; }
[data-testid="stExpander"]:hover { border-color:#B9CCC6; }
[data-testid="stExpander"] details[open] > div { animation:fadeIn .3s both; }

/* metrics */
[data-testid="stMetric"] { background:#fff; border:1px solid var(--line); border-radius:14px; padding:.8rem 1rem; animation:pop .5s both; }

/* swap card */
.swap { background:#fff; border:1px solid var(--line); border-radius:16px; padding:1.1rem 1.25rem; margin:0 0 .6rem;
        animation:fadeUp .5s var(--d) both; transition:border-color .25s, box-shadow .25s; }
.swap:hover { border-color:var(--leaf); box-shadow:0 6px 22px rgba(15,61,62,.09); }
.swap-head { display:flex; justify-content:space-between; align-items:center; gap:.5rem; flex-wrap:wrap; margin-bottom:.7rem; }
.kind { font-family:'Bricolage Grotesque',sans-serif; font-weight:700; font-size:1.15rem; color:var(--ink); }
.fair { font-size:.9rem; color:var(--muted); }
.fair b { color:var(--leaf); }
.step { display:flex; align-items:center; gap:.6rem; margin:.55rem 0; flex-wrap:wrap; animation:fadeUp .45s var(--d) both; }
.who { background:var(--ink); color:#fff; padding:.3rem .8rem; border-radius:999px; font-weight:700; font-size:.92rem; white-space:nowrap; }
.arrow { flex:1; min-width:110px; display:flex; flex-direction:column; align-items:center; font-size:.82rem; color:var(--leaf); }
.arrow i { display:block; width:100%; height:2px; background:var(--leaf); position:relative; animation:draw .6s var(--d) both; }
.arrow i::after { content:""; position:absolute; right:-1px; top:-4px; border-left:8px solid var(--leaf);
                  border-top:5px solid transparent; border-bottom:5px solid transparent; }
.bar { height:6px; background:#E3ECE9; border-radius:99px; overflow:hidden; margin-top:.9rem; }
.bar span { display:block; height:100%; width:var(--w); background:linear-gradient(90deg,var(--leaf),var(--sun)); border-radius:99px; animation:fill .9s ease-out .25s both; }
.hours { color:var(--muted); font-size:.85rem; margin-top:.4rem; }

/* member cards */
.grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(250px,1fr)); gap:.8rem; }
.member { background:#fff; border:1px solid var(--line); border-radius:14px; padding:.9rem 1rem;
          animation:fadeUp .45s var(--d) both; transition:transform .2s ease, border-color .2s, box-shadow .2s; }
.member:hover { transform:translateY(-3px); border-color:var(--leaf); box-shadow:0 8px 20px rgba(15,61,62,.1); }
.m-top { display:flex; justify-content:space-between; align-items:center; }
.m-top b { font-family:'Bricolage Grotesque',sans-serif; font-size:1.1rem; color:var(--ink); }
.m-meta { color:var(--muted); font-size:.82rem; margin:.1rem 0 .5rem; }
.m-row { margin:.3rem 0; font-size:.8rem; color:var(--muted); }
.chip { display:inline-block; background:#E6F2EA; color:#14532D; border-radius:999px; padding:.1rem .6rem; margin:.15rem .2rem .15rem 0; font-size:.82rem; font-weight:600; }
.chip.want { background:#FFF3CC; color:#7A5600; }
.pill { font-size:.72rem; font-weight:700; padding:.12rem .55rem; border-radius:999px; }
.pill.ok { background:#E6F2EA; color:#14532D; }
.pill.warn { background:#FFF3CC; color:#7A5600; }
.pill.bad { background:#FDE7E4; color:var(--bad); }

/* profile card (shown after joining) */
.profile { background:#fff; border:1px solid var(--leaf); border-radius:16px; padding:1.1rem 1.25rem; margin:.5rem 0 1.2rem;
           animation:pop .5s both; box-shadow:0 6px 22px rgba(27,127,59,.12); }
.profile .m-top b { font-size:1.25rem; }
.p-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(240px,1fr)); gap:1rem; margin-top:.4rem; }
.p-col { animation:fadeUp .5s .2s both; }
.p-title { font-weight:700; color:var(--ink) !important; margin-bottom:.2rem; }
.p-wrote { color:var(--muted) !important; font-size:.8rem; margin-top:.4rem; font-style:italic; }
.p-flag { margin-top:.8rem; padding:.5rem .7rem; background:#FFF3CC; color:#7A5600 !important; border-radius:10px; font-size:.85rem; }

/* sidebar */
section[data-testid="stSidebar"] { background:var(--paper); }

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation:none !important; transition:none !important; }
}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


def esc(x):
    return html.escape(str(x))


# ---------- session state ----------
if "skills" not in st.session_state:
    st.session_state.skills = engine.load_skills()
    st.session_state.profiles = engine.load_profiles()
    st.session_state.analysis = {}
    st.session_state.plans = {}
    st.session_state.flash = None

# ---------- sidebar ----------
with st.sidebar:
    st.header("🔄 SkillSwap")
    st.caption("Swap skills, not money.")
    with st.expander("AI settings"):
        choice = st.selectbox("Provider", ["Auto (from environment)", "gemini", "openai", "anthropic"])
        key = st.text_input("API key (kept in memory only)", type="password")
        if choice != "Auto (from environment)" and key:
            os.environ[KEY_VARS[choice]] = key
            os.environ["SKILLSWAP_PROVIDER"] = choice
    ai_ok = ai_available()
    use_ai = st.toggle("Use AI", value=ai_ok, disabled=not ai_ok) and ai_ok
    st.write(f"AI engine: **{provider()}**" if ai_ok else "AI engine: **offline mode** (no API key)")
    if st.button("Re-analyze everyone"):
        st.session_state.analysis = {}
        st.session_state.plans = {}

skills = st.session_state.skills
profiles = st.session_state.profiles
analysis = st.session_state.analysis


def sn(sid):
    return skills[sid]["name"]


# ---------- analyze any profile not yet read ----------
missing = [p for p in profiles if p["id"] not in analysis]
if missing:
    with st.spinner(f"Reading {len(missing)} profile(s)..."):
        skills_snapshot = dict(skills)  # worker threads must not touch st.session_state
        with ThreadPoolExecutor(max_workers=5) as pool:
            results = list(pool.map(lambda p: engine.analyze_profile(p, skills_snapshot, use_ai), missing))
    for p, r in zip(missing, results):
        engine.ensure_skills(skills, r["teach"] + r["learn"])
        analysis[p["id"]] = r

# ---------- matching ----------
pmap = {p["id"]: p for p in profiles}
names = {p["id"]: p["name"] for p in profiles}
nodes, edges = engine.build_edges(profiles, analysis)
cycles = [engine.describe_cycle(c, edges, skills, pmap) for c in engine.find_cycles(nodes, edges)]
plan = engine.recommend_plan(cycles)
covered = {pid for c in plan for pid in c["people"]}


def cycle_kind(c):
    return {2: "Direct swap", 3: "3-way chain", 4: "4-way chain"}.get(len(c["people"]), f"{len(c['people'])}-way chain")


def cycle_title(c):
    return f"{cycle_kind(c)}: " + " → ".join(names[p] for p in c["people"]) + f" → {names[c['people'][0]]}"


def swap_card(c, idx):
    base = idx * 0.15
    steps = "".join(
        f'<div class="step" style="--d:{base + 0.2 + j * 0.15:.2f}s">'
        f'<span class="who">{esc(names[s["teacher"]])}</span>'
        f'<span class="arrow"><b>{esc(sn(s["skill"]))}</b><i></i></span>'
        f'<span class="who">{esc(names[s["learner"]])}</span></div>'
        for j, s in enumerate(c["steps"]))
    return (f'<div class="swap" style="--d:{base:.2f}s">'
            f'<div class="swap-head"><span class="kind">{esc(cycle_kind(c))}</span>'
            f'<span class="fair">Fairness <b>{c["fairness"]}%</b></span></div>'
            f'{steps}'
            f'<div class="bar"><span style="--w:{c["fairness"]}%"></span></div>'
            f'<div class="hours">{c["hours"]} learning hours exchanged at zero cost</div></div>')


def chips(ids, cls=""):
    return "".join(f'<span class="chip {cls}">{esc(sn(x))}</span>' for x in ids) or '<span class="m-meta">-</span>'


def member_card(p, i):
    a = analysis[p["id"]]
    return (f'<div class="member" style="--d:{min(i * 0.05, 0.6):.2f}s">'
            f'<div class="m-top"><b>{esc(p["name"])}</b>'
            f'<span class="pill {RISK_CLASS[a["risk"]]}">{RISK_LABEL[a["risk"]]}</span></div>'
            f'<div class="m-meta">{esc(p["mode"])} · {esc(p["availability"])}</div>'
            f'<div class="m-row">Teaches<br>{chips(a["teach"])}</div>'
            f'<div class="m-row">Wants to learn<br>{chips(a["learn"], "want")}</div></div>')


def profile_card(p, a):
    """Big 'your profile' card shown right after joining: simple version of what the AI understood."""
    def side(title, written, ids, cls):
        body = chips(ids, cls) if ids else ('<span class="m-meta">Nothing recognised yet. Try short, simple words, '
                                            'for example "Python", "guitar" or "cycle repair".</span>')
        return (f'<div class="p-col"><div class="p-title">{title}</div>{body}'
                f'<div class="p-wrote">You wrote: "{esc(written)}"</div></div>')
    flag = ""
    if a["risk"] != "low":
        flag = f'<div class="p-flag">Status: {RISK_LABEL[a["risk"]]}. ' + esc("; ".join(a["reasons"])) + "</div>"
    guardian = '<span class="pill warn">Guardian approval needed</span>' if p.get("is_minor") else ""
    return (f'<div class="profile"><div class="m-top"><b>{esc(p["name"])}\'s profile</b>{guardian}</div>'
            f'<div class="m-meta">{esc(p["mode"])} · free {esc(p["availability"])} · read by {esc(a["source"])}</div>'
            f'<div class="p-grid">{side("You can teach", p["teach_text"], a["teach"], "")}'
            f'{side("You want to learn", p["learn_text"], a["learn"], "want")}</div>{flag}</div>')


# ---------- header ----------
st.markdown('<div class="hero"><h1>🔄 SkillSwap</h1>'
            '<p>Trade skills with your neighbours instead of money. AI reads what people write, '
            'finds direct and chain swaps, and keeps everyone safe.</p></div>', unsafe_allow_html=True)

tab_swaps, tab_join, tab_people, tab_plan, tab_more = st.tabs(
    ["🔗 Swaps", "➕ Join", "👥 Community", "📅 Lessons", "🛡️ Safety & impact"])

# ---------- Swaps ----------
with tab_swaps:
    m1, m2, m3 = st.columns(3)
    m1.metric("Members", len(profiles))
    m2.metric("Swaps in the plan", len(plan))
    m3.metric("People matched", f"{len(covered)} of {len(nodes)}")

    if not plan:
        st.info("No closed swaps yet. Add more members in the Join tab.")
    for i, c in enumerate(plan):
        st.markdown(swap_card(c, i), unsafe_allow_html=True)
        for pid in c["people"]:
            if pmap[pid].get("is_minor"):
                st.warning(f"{names[pid]} is under 18: a guardian must approve, and sessions stay online or in a public place.")
            if analysis[pid]["risk"] == "medium":
                st.warning(f"{names[pid]}'s profile needs human review: " + "; ".join(analysis[pid]["reasons"]))
        with st.expander("Why this match and time credits"):
            for s in c["steps"]:
                wish = pmap[s["learner"]]["learn_text"]
                wish = wish if len(wish) < 90 else wish[:87] + "..."
                st.write(f"• **{names[s['teacher']]}** teaches **{sn(s['skill'])}** → "
                         f"**{names[s['learner']]}** wants it (\"{wish}\")")
            st.dataframe([{"Member": names[r["id"]], "Teaches": f"{sn(r['teaches'])} ({r['give_h']}h)",
                           "Learns": f"{sn(r['learns'])} ({r['get_h']}h)", "Time credit": f"{r['credit_h']:+d}h"}
                          for r in c["rows"]], hide_index=True)
            for r in c["rows"]:
                if r["credit_h"] > 1:
                    st.caption(f"⏱️ {names[r['id']]} gives {r['credit_h']}h more than they receive and earns "
                               f"{r['credit_h']} time-credit hours, redeemable with any other member.")
            for s in c["steps"]:
                if not engine.slots_overlap(pmap[s["teacher"]], pmap[s["learner"]]):
                    st.caption(f"📅 {names[s['teacher']]} ({pmap[s['teacher']]['availability']}) and "
                               f"{names[s['learner']]} ({pmap[s['learner']]['availability']}) need to agree a time slot.")
            st.graphviz_chart(engine.dot_graph(c["people"], [(s["teacher"], s["learner"], s["skill"]) for s in c["steps"]],
                                               names, skills, {(s["teacher"], s["learner"]) for s in c["steps"]}))

    waiting = engine.one_way_options(profiles, analysis, covered)
    others = [c for c in cycles if c not in plan]
    if waiting or others:
        st.markdown("#### More options")
    if waiting:
        with st.expander(f"Still waiting for a swap ({len(waiting)})"):
            st.caption("These members want a skill but cannot give anything back directly yet. "
                       "They can earn time credits by teaching someone else, then spend them here.")
            for w in waiting:
                if w["teachers"]:
                    tt = ", ".join(names[t] + (" (already in a swap)" if t in covered else "") for t in w["teachers"])
                    st.write(f"• **{names[w['learner']]}** wants {sn(w['skill'])} → possible teacher: {tt}")
                else:
                    st.write(f"• **{names[w['learner']]}** wants {sn(w['skill'])} → nobody teaches this yet. Could you?")
    if others:
        with st.expander(f"Other possible swaps ({len(others)})"):
            for c in others:
                st.write("• " + cycle_title(c))
    with st.expander("Whole-community graph (green = recommended swaps)"):
        all_edges = [(a, b, edges[a][b][0]) for a in edges for b in edges[a]]
        hot = {(s["teacher"], s["learner"]) for c in plan for s in c["steps"]}
        st.graphviz_chart(engine.dot_graph(nodes, all_edges, names, skills, hot))

# ---------- Join ----------
with tab_join:
    st.subheader("Join the community")
    st.caption("Write naturally. The AI turns your words into skills.")
    joined = st.session_state.get("joined")
    if joined in pmap:
        st.success(f"Welcome, {pmap[joined]['name']}! Here is how the AI understood you.")
        st.markdown(profile_card(pmap[joined], analysis[joined]), unsafe_allow_html=True)
        st.caption("Not quite right? Rewrite it below in simpler words and join again, or check the Swaps tab to see your matches.")
    with st.form("join_form", border=False):
        c1, c2, c3 = st.columns(3)
        name = c1.text_input("Your name")
        mode = c2.selectbox("How can you meet?", ["both", "in-person", "online"])
        avail = c3.selectbox("When are you free?", ["weekday evenings", "weekends", "anytime"])
        teach = st.text_area("What can you teach?", placeholder="e.g. I can fix puncture and brakes on cycles")
        learn = st.text_area("What do you want to learn?", placeholder="e.g. I want to learn basic Excel for my job")
        minor = st.checkbox("I am under 18 (a guardian must approve my swaps)")
        submitted = st.form_submit_button("Join and find swaps")
    if submitted:
        if not (name.strip() and teach.strip() and learn.strip()):
            st.warning("Add your name, what you can teach and what you want to learn.")
        else:
            old = next((p for p in profiles if p["name"].lower() == name.strip().lower()), None)
            pid = old["id"] if old else f"U{len(profiles) + 1:02d}"
            new = {"id": pid, "name": name.strip(), "mode": mode, "availability": avail, "is_minor": minor,
                   "teach_text": teach.strip(), "learn_text": learn.strip()}
            with st.spinner("Reading your profile..."):
                res = engine.analyze_profile(new, skills, use_ai)
            engine.ensure_skills(skills, res["teach"] + res["learn"])
            if old:
                profiles[profiles.index(old)] = new
            else:
                profiles.append(new)
            analysis[pid] = res
            st.session_state.joined = pid
            st.rerun()

# ---------- Community ----------
with tab_people:
    st.subheader(f"{len(profiles)} members")
    st.markdown('<div class="grid">' + "".join(member_card(p, i) for i, p in enumerate(profiles)) + "</div>",
                unsafe_allow_html=True)
    with st.expander("See how the AI understood someone"):
        who = st.selectbox("Member", [p["id"] for p in profiles], format_func=lambda i: names[i])
        a1, a2 = st.columns(2)
        a1.info("**They wrote (teach):** " + pmap[who]["teach_text"])
        a1.success("**Understood as:** " + (", ".join(sn(x) for x in analysis[who]["teach"]) or "-"))
        a2.info("**They wrote (learn):** " + pmap[who]["learn_text"])
        a2.success("**Understood as:** " + (", ".join(sn(x) for x in analysis[who]["learn"]) or "-"))

# ---------- Lessons ----------
with tab_plan:
    st.subheader("Lesson plans")
    if not plan:
        st.info("No swaps to plan yet.")
    else:
        idx = st.selectbox("Choose a swap", range(len(plan)), format_func=lambda i: cycle_title(plan[i]))
        chosen = plan[idx]
        if st.button("Generate lesson plans"):
            with st.spinner("Designing lessons..."):
                for s in chosen["steps"]:
                    st.session_state.plans[s["skill"]] = engine.make_session_plan(skills[s["skill"]], use_ai)
        for s in chosen["steps"]:
            data = st.session_state.plans.get(s["skill"])
            if not data:
                continue
            with st.expander(f"{names[s['teacher']]} teaches {names[s['learner']]}: {sn(s['skill'])}", expanded=True):
                for i, sess in enumerate(data["sessions"], 1):
                    st.write(f"**Session {i}: {sess.get('title', '')}** ({sess.get('minutes', '?')} min)")
                    for t in sess.get("topics", []):
                        st.write(f"  - {t}")
                st.write("**Learner goal:** " + str(data.get("learner_goal", "")))
                st.write("**Check yourself:** " + "; ".join(str(x) for x in data.get("check_yourself", [])))
                st.warning(str(data.get("safety_note", "")))
                st.caption(f"Plan written by: {data.get('source', '')}. The teacher adapts it - humans stay in charge.")

# ---------- Safety & impact ----------
with tab_more:
    st.subheader("Impact")
    rate = st.slider("Price of one paid lesson hour (₹, editable estimate)", 100, 1000, 300, 50)
    hours = sum(c["hours"] for c in plan)
    reuse = sum(1 for c in plan for s in c["steps"] if skills[s["skill"]]["reuse"])
    i1, i2, i3, i4 = st.columns(4)
    i1.metric("People learning", len(covered))
    i2.metric("Hours exchanged", hours)
    i3.metric("Lesson fees avoided", f"₹{hours * rate:,}")
    i4.metric("Repair / reuse skills", reuse)
    st.caption("Fees avoided = hours exchanged × the price you set. Repair and reuse skills "
               "(stitching, cycle repair, composting) keep things out of landfill.")

    st.subheader("Safety")
    st.write("Rules block clear problems (asking for money plus private contact, scam promises). "
             "The AI can only raise a review flag. Humans make the final call.")
    st.dataframe([{"Member": p["name"], "Status": RISK_LABEL[analysis[p["id"]]["risk"]],
                   "Why": "; ".join(analysis[p["id"]]["reasons"]) or "-",
                   "Guardian needed": "Yes" if p.get("is_minor") else "No"} for p in profiles], hide_index=True)
    blocked = [p["name"] for p in profiles if analysis[p["id"]]["risk"] == "high"]
    if blocked:
        st.error("Excluded from matching: " + ", ".join(blocked))

    with st.expander("About and ethics"):
        st.markdown("""
**Sustainability challenge.** Knowledge sits unused in every neighbourhood while learning costs money, which leaves many people out
(SDG 4 quality education, SDG 8 decent work, SDG 10 reduced inequalities, SDG 11 sustainable communities). Repair and reuse skills
are fading, which adds to waste. SkillSwap lets neighbours trade skills for free.

**Role of the humans.** Members teach, learn, judge whether they really learned, and decide whether to meet. A human reviewer handles
flagged profiles. People set the skill list and the safety rules, and they can override any suggestion.

**Role of the AI.** It reads messy free text and turns it into skills, flags risky wording, and writes beginner lesson plans.
A graph algorithm then finds direct swaps and chain swaps (A teaches B, B teaches C, C teaches A) among the skills the AI extracted,
and balances effort using time credits. Every match shows *why* it was made.

**Ethical considerations and safeguards.**
- *Privacy:* no personal contact details are collected and nothing is saved to disk.
- *Safety:* under-18 members need guardian approval and meet online or in public places; profiles asking for money or private contact are blocked.
- *Fairness:* matching uses only skills, meeting mode and availability, never gender, caste, religion or income.
- *Transparency and control:* every match is explained; the AI can only raise a review flag, never block anyone; humans decide.
- *Resilience:* if the AI is unavailable, an offline keyword mode keeps the app working.

**Expected environmental and social impact.** Free access to skills, stronger local trust, and more repair and reuse instead of
throwing away.
""")
