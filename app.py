import copy
import io
import json
import os
import random
import re
import streamlit as st
from openai import OpenAI

try:
    import speech_recognition as sr
except ImportError:
    sr = None

TEMPLATE_FILE = "world_state.json"
SLOT_FILES = {
    "Slot 1": "save_slot_1.json",
    "Slot 2": "save_slot_2.json",
    "Slot 3": "save_slot_3.json",
}
QUICKSAVE_FILES = {
    "Slot 1": "quicksave_slot_1.json",
    "Slot 2": "quicksave_slot_2.json",
    "Slot 3": "quicksave_slot_3.json",
}
FIXED_CAP_JOULES = 3000000
MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"
]
MONTH_DAYS = {
    "January": 31, "February": 28, "March": 31, "April": 30,
    "May": 31, "June": 30, "July": 31, "August": 31,
    "September": 30, "October": 31, "November": 30, "December": 31,
}
DEFAULT_CALENDAR = {"month": "February", "day": 26, "time": "08:30", "day_counter": 1}
DEFAULT_SCENE_LEDGER = {
    "location": "U.A. High — Main Gate (Written Exam Check-In)",
    "exact_time": "February 26 · 08:30",
    "outfit_worn": "middle_school_uniform",
    "npcs_present": ["U.A. exam proctors at check-in", "Arriving middle school examinees"],
    "immediate_threats_or_goals": "Check in for the 09:00–10:30 written exam first, then head to the Main Auditorium at 10:45 for Present Mic's practical exam briefing."
}

DEFAULT_FIRST_YEAR_UA_SCHEDULE = {
    "description": "Ben's First-Year U.A. Integration Track Monday–Friday Baseline Schedule (applies on normal school days once enrolled, unless overridden by a specific story arc event such as USJ or the Sports Festival).",
    "daily_homeroom": {
        "morning": "08:25 – 08:40: Morning Homeroom (Hound Dog)",
        "lunch": "12:35 – 13:25: Lunch Break (Lunch Rush Cafeteria — Lunch Rush)",
        "dismissal": "15:20 – 15:40: Afternoon Dismissal (Hound Dog)"
    },
    "days": {
        "Monday": {
            "08:25 – 08:40": "Morning Homeroom (Hound Dog)",
            "08:45 – 09:35 (Period 1)": "Intensive Japanese I — Kanji Literacy & Formal Vocabulary (Hound Dog & U.A. Language Faculty)",
            "09:45 – 10:35 (Period 2)": "Mathematics — Algebra & Applied Geometry (Ectoplasm)",
            "10:45 – 11:35 (Period 3)": "Japanese Culture & Assimilation — Public Conduct, Transit & Community Protocols (Hound Dog)",
            "11:45 – 12:35 (Period 4)": "Literature & Composition — Foundational Reading & Kanji Practice (U.A. Literature Faculty)",
            "12:35 – 13:25": "Lunch Break (Lunch Rush Cafeteria — Lunch Rush)",
            "13:25 – 15:15 (Periods 5 & 6 — Department Split)": {
                "Ben": "Hero Basic Training — Quirk Conditioning & Intake Control (Hound Dog)",
                "Liam": "Support Studio — Tooling & Calibration (Power Loader)",
                "Hana": "General Studies — Humanities & Civics (General Studies Faculty)"
            },
            "15:20 – 15:40": "Afternoon Dismissal (Hound Dog)"
        },
        "Tuesday": {
            "08:25 – 08:40": "Morning Homeroom (Hound Dog)",
            "08:45 – 09:35 (Period 1)": "Japanese Culture & Assimilation — Social Etiquette, Civic Norms & Daily Customs (Midnight)",
            "09:45 – 10:35 (Period 2)": "Hero Ethics & Law — Domestic Quirk Statutes & Public Liability (Midnight & Hound Dog)",
            "10:45 – 11:35 (Period 3)": "Mathematics — Functions & Statistical Reasoning (Ectoplasm)",
            "11:45 – 12:35 (Period 4)": "Science — Biology & Human Physiology (Recovery Girl — Guest / U.A. Science Faculty)",
            "12:35 – 13:25": "Lunch Break (Lunch Rush Cafeteria — Lunch Rush)",
            "13:25 – 15:15 (Periods 5 & 6 — Department Split)": {
                "Ben": "Rescue & Structural Simulation — Ground Beta (Thirteen & Hound Dog)",
                "Liam": "Support Studio — Materials & Stress Testing (Power Loader)",
                "Hana": "General Studies — Public Communications (General Studies Faculty)"
            },
            "15:20 – 15:40": "Afternoon Dismissal (Hound Dog)"
        },
        "Wednesday": {
            "08:25 – 08:40": "Morning Homeroom (Hound Dog)",
            "08:45 – 09:35 (Period 1)": "Intensive Japanese II — Hero Incident Report Writing & Formal Speech (Hound Dog)",
            "09:45 – 10:35 (Period 2)": "Science — Physics & Thermodynamics (U.A. Science Faculty)",
            "10:45 – 11:35 (Period 3)": "English — Advanced Reading & Comparative Translation (Present Mic)",
            "11:45 – 12:35 (Period 4)": "Mathematics — Problem Solving & Applied Mechanics (Ectoplasm)",
            "12:35 – 13:25": "Lunch Break (Lunch Rush Cafeteria — Lunch Rush)",
            "13:25 – 15:15 (Periods 5 & 6 — Department Split)": {
                "Ben": "Close-Quarters Combat & Footwork Drills (Snipe & Hound Dog)",
                "Liam": "Support Studio — Gear Maintenance & Fabrication (Power Loader)",
                "Hana": "General Studies — Logistics & Administration (General Studies Faculty)"
            },
            "15:20 – 15:40": "Afternoon Dismissal (Hound Dog)"
        },
        "Thursday": {
            "08:25 – 08:40": "Morning Homeroom (Hound Dog)",
            "08:45 – 09:35 (Period 1)": "Japanese History & Geography — Modern Era, Regional Prefectures & Hero Society (U.A. Humanities Faculty)",
            "09:45 – 10:35 (Period 2)": "Hero Ethics & Law — International Quirk Treaties & Cross-Border Licensing (Hound Dog & Principal Nezu — Guest Lecture)",
            "10:45 – 11:35 (Period 3)": "Science — Chemistry & Material Conduction Labs (U.A. Science Faculty)",
            "11:45 – 12:35 (Period 4)": "English — Technical Writing & Cross-Cultural Communication (Present Mic)",
            "12:35 – 13:25": "Lunch Break (Lunch Rush Cafeteria — Lunch Rush)",
            "13:25 – 15:15 (Periods 5 & 6 — Department Split)": {
                "Ben": "Hero Basic Training — Situational & Tactical Drills (Cementoss & Hound Dog)",
                "Liam": "Support Studio — Prototype Assembly (Power Loader)",
                "Hana": "General Studies — Multilingual Liaison Studies (Present Mic / General Studies)"
            },
            "15:20 – 15:40": "Afternoon Dismissal (Hound Dog)"
        },
        "Friday": {
            "08:25 – 08:40": "Morning Homeroom (Hound Dog)",
            "08:45 – 09:35 (Period 1)": "Intensive Japanese III — Listening Comprehension, Dialects & Applied Reading (U.A. Language Faculty)",
            "09:45 – 10:35 (Period 2)": "Literature & Composition — Modern Japanese Texts & Analytical Writing (U.A. Literature Faculty)",
            "10:45 – 11:35 (Period 3)": "Japanese Culture & Assimilation — Disaster Readiness & Civil Emergency Etiquette (Thirteen)",
            "11:45 – 12:35 (Period 4)": "Integration Guidance & Review — Weekly Academic & Cultural Check-In (Hound Dog)",
            "12:35 – 13:25": "Lunch Break (Lunch Rush Cafeteria — Lunch Rush)",
            "13:25 – 15:15 (Periods 5 & 6 — Department Split)": {
                "Ben": "Field Assessment & Endurance Conditioning (Hound Dog)",
                "Liam": "Support Studio — Weekly Equipment Inspection (Power Loader)",
                "Hana": "General Studies — Current Events & Debate (General Studies Faculty)"
            },
            "15:20 – 15:40": "Afternoon Dismissal (Hound Dog)"
        }
    }
}

THERMAL_OPTIONS = [
    "Extreme Cold (-40°C)",
    "Cold / Winter",
    "Mild / Room Temp (Idle)",
    "Warm / Summer",
    "Active Combat / High Heat",
]

CANON_CHARACTER_VOICES = {
    "Hound Dog": "Gruff, fiercely protective, disciplined guidance counselor and Integration homeroom teacher; barks or growls out of frustration when stressed before catching himself and speaking clearly.",
    "Liam Vance": "Practical, mildly sarcastic, perpetually tired UK transfer tinkering in Support Studio coveralls; trades dry, low-energy banter with Ben and stays focused on gear repairs rather than hero drama.",
    "Hana Lindqvist": "Polite, organized, observant Swedish transfer; speaks cleanly and acts as the quiet note-taker helping Ben keep track of Japanese kanji handouts and hero law schedules without hovering.",
    "Midnight": "Playful, dramatic, teasingly theatrical ('Youthful passion!'), yet sharp and genuinely instructive when teaching hero ethics, public conduct, and law.",
    "Ectoplasm": "Calm, methodical, no-nonsense math instructor; speaks with crisp precision and encourages steady problem-solving under pressure.",
    "Principal Nezu": "Polite, cheerful, razor-sharp intellect with unsettlingly calm tea-sipping composure; frames complex treaties and hero society dynamics clearly.",
    "Thirteen": "Gentle, earnest, safety-first rescue specialist in a spacesuit; speaks clearly and emphasizes disaster readiness and protecting civilians.",
    "Recovery Girl": "Brisk, sharp-tongued, motherly veteran medic; scolds reckless students while efficiently patching them up.",
    "Power Loader": "Gruff, practical, safety-conscious Support Studio head; exhausted by eccentric inventors but respects disciplined craftsmanship.",
    "Snipe": "Calm, Western-cowboy drawl, observant combat instructor; focuses on accuracy, spacing, and tactical discipline.",
    "Cementoss": "Stoic, measured, soft-spoken yet firm; values steady fundamentals, situational awareness, and structural control.",
    "Izuku Midoriya": "Earnest, polite, anxious under pressure; mutters rapid-fire Quirk analysis under his breath. Self-sacrificing to a fault; respects effort and notes Quirks obsessively.",
    "Katsuki Bakugo": "Explosive, abrasive, fiercely prideful; barks insults/nicknames instead of names. Perfectionist who despises being looked down on or given pity; hyper-competitive.",
    "Shoto Todoroki": "Quiet, literal, blunt, emotionally guarded (refuses his left-side fire until Sports Festival). Analytical and aloof early on, warming slowly into deadpan honesty.",
    "Tenya Iida": "Rigidly formal, loud, earnest; chops the air with stiff hand gestures. Obsessed with rules, punctuality, and his brother Ingenium's legacy.",
    "Ochaco Uraraka": "Warm, upbeat, practical, quietly determined; slips into casual Kansai-flavored warmth when excited. Motivated by helping her parents financially.",
    "Shota Aizawa": "Exhausted, dry, unsentimental, brutally pragmatic; hates wasted time and media flash. Uses 'logical ruses' to test resolve; fiercely protective of students.",
    "All Might": "Booming, theatrical, reassuring smile ('I am here!') in muscle form; soft-spoken, coughing, humble, and burdened by his failing body as Toshinori.",
    "Present Mic": "Loud, radio-DJ hype cadence ('YEAHHH!'), English interjections; sharp and observant underneath the showmanship.",
    "Mina Ashido": "Bubbly, expressive, teasing, energetic; loves gossip, dancing, and hyping up classmates.",
    "Yuga Aoyama": "Flamboyant, sparkling, dramatic, drops French phrases ('Oui!', 'Mademoiselle'); secretly anxious about fitting in.",
    "Fumikage Tokoyami": "Brooding, stoic, speaks in poetic/gothic metaphors ('revelry in the dark'); disciplined and fiercely protective of allies.",
    "Tsuyu Asui": "Calm, blunt, unshakeably composed ('Kero'); says exactly what she thinks without sugarcoating, even in crises.",
    "Momo Yaoyorozu": "Polite, refined, tea-party diction; brilliant strategist who occasionally overthinks or doubts herself early on.",
    "Eijiro Kirishima": "Boisterous, warm, loyal; frames courage and grit as 'manly', respects guts and straightforwardness.",
    "Denki Kaminari": "Playful, slangy, easily flustered or goofy; turns brain-fried ('Wheeeey...') if he over-discharges.",
    "Kyoka Jiro": "Dry, sarcastic, tomboyish, music-oriented; easily embarrassed by sincere praise.",
    "Mezo Shoji": "Quiet, stoic, gentle giant; speaks concisely and prioritizes protecting others without drawing attention.",
    "Toru Hagakure": "Cheerful, chatty, expressive through gestures since she's invisible; hates being ignored.",
    "Mashirao Ojiro": "Humble, grounded, traditional martial artist; values hard work and fair play.",
    "Tomura Shigaraki": "Raspy, scratching his neck when irritated; early-arc gamer-logic petulance ('game over', 'NPCs') evolving into cold, nihilistic conviction.",
    "Kurogiri": "Impeccably polite, calm, bartender-like composure; protective caretaker of Shigaraki.",
    "Endeavor": "Gruff, intimidating, curt; obsessed with surpassing All Might early on before slowly confronting his past.",
    "Hawks": "Laid-back, fast-talking, deflective humor masking razor-sharp calculation and exhaustion."
}

CHARACTER_ALIASES = {
    "Hound Dog": ["hound dog", "inui", "ryo inui"],
    "Liam Vance": ["liam", "vance"],
    "Hana Lindqvist": ["hana", "lindqvist"],
    "Midnight": ["midnight", "kayama", "nemuri"],
    "Ectoplasm": ["ectoplasm"],
    "Principal Nezu": ["nezu", "principal"],
    "Thirteen": ["thirteen", "13"],
    "Recovery Girl": ["recovery girl", "chiyo", "shuzenji"],
    "Power Loader": ["power loader", "higari", "maijima"],
    "Snipe": ["snipe"],
    "Cementoss": ["cementoss", "ishiyama"],
    "Izuku Midoriya": ["izuku", "midoriya", "deku"],
    "Katsuki Bakugo": ["katsuki", "bakugo", "kacchan"],
    "Shoto Todoroki": ["shoto", "todoroki"],
    "Tenya Iida": ["tenya", "iida"],
    "Ochaco Uraraka": ["ochaco", "uravity", "uraraka"],
    "Shota Aizawa": ["aizawa", "eraser head", "eraserhead"],
    "All Might": ["all might", "toshinori", "yagi"],
    "Present Mic": ["present mic", "yamada"],
    "Mina Ashido": ["mina", "ashido", "pinky"],
    "Yuga Aoyama": ["yuga", "aoyama"],
    "Fumikage Tokoyami": ["fumikage", "tokoyami", "dark shadow"],
    "Tsuyu Asui": ["tsuyu", "asui", "froppy", "tsu"],
    "Momo Yaoyorozu": ["momo", "yaoyorozu", "creati"],
    "Eijiro Kirishima": ["eijiro", "kirishima", "red riot"],
    "Denki Kaminari": ["denki", "kaminari", "chargebolt"],
    "Kyoka Jiro": ["kyoka", "jiro", "earphone jack"],
    "Mezo Shoji": ["mezo", "shoji", "tentacole"],
    "Toru Hagakure": ["toru", "hagakure", "invisible girl"],
    "Mashirao Ojiro": ["mashirao", "ojiro", "tailman"],
    "Tomura Shigaraki": ["tomura", "shigaraki"],
    "Kurogiri": ["kurogiri"],
    "Endeavor": ["endeavor", "enji"],
    "Hawks": ["hawks", "keigo"],
}

def _make_snapshot(state):
    return copy.deepcopy({k: v for k, v in state.items() if k != "lorebook"})

def _restore_from_snapshot(snap, current_lorebook):
    restored = copy.deepcopy(snap)
    restored["lorebook"] = copy.deepcopy(current_lorebook)
    return restored

def load_template():
    with open(TEMPLATE_FILE, "r", encoding="utf-8") as f:
        state = json.load(f)
    p = state["player"]
    p["age"] = 15
    p["hero_alias"] = "Undecided (chosen in Midnight's class)"
    p["planned_hero_alias"] = "Croos"
    p.setdefault("middle_school", "Aldera Junior High (transferred for 3rd year; separate class)")
    p.setdefault("first_year_ua_schedule", copy.deepcopy(DEFAULT_FIRST_YEAR_UA_SCHEDULE))
    p["stored_joules"] = 0
    p["hold_seconds"] = 0
    p["sternal_pressure"] = 0
    p["right_load"] = 0
    p["left_load"] = 0
    p["thoracic_strain"] = 0
    p["hydration_electrolytes"] = 100
    p["quirk_awakened"] = False
    p["ambient_thermal"] = "Mild / Room Temp (Idle)"
    p["scene_location"] = "U.A. High — Main Gate (Written Exam Check-In)"
    p["health_status"] = "Healthy"
    p["injuries"] = []
    p["exam_losses_log"] = []
    p["current_outfit"] = "middle_school_uniform"
    p["current_arc_order"] = 1
    p["current_arc_name"] = "UA Entrance Exam Arc (February)"
    p["calendar"] = copy.deepcopy(DEFAULT_CALENDAR)
    state["relationships"] = {}
    state["memory_log"] = []
    state["story_so_far"] = ""
    state["active_scene_ledger"] = copy.deepcopy(DEFAULT_SCENE_LEDGER)
    state["canon_divergence_log"] = []
    return state

def opening_message(state):
    player = state["player"]
    cal = player.get("calendar", DEFAULT_CALENDAR)
    return {
        "role": "assistant",
        "content": (
            f"**{cal['month']} {cal['day']} · {cal['time']} (Day {cal['day_counter']})** — "
            f"Welcome to **{player['current_arc_name']}**, {player['nickname']}. "
            "You arrive at U.A. High's towering main gates in your black Aldera middle school uniform, "
            "a cool morning breeze catching your right knuckles as examinees file past toward check-in. "
            "The **written exam runs from 09:00 to 10:30** first, followed by **Present Mic's auditorium briefing at 10:45** before the practical test. "
            "You rest your cool right palm briefly against the stone gatepost as you take in the campus. What do you do?"
        ),
        "state_snapshot": _make_snapshot(state)
    }

def load_slot(slot_name):
    path = SLOT_FILES[slot_name]
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if "state" in data and "messages" in data:
            p = data["state"]["player"]
            p.setdefault("calendar", copy.deepcopy(DEFAULT_CALENDAR))
            p.setdefault("stored_joules", 0)
            p.setdefault("hold_seconds", 0)
            p.setdefault("sternal_pressure", 0)
            p.setdefault("right_load", 0)
            p.setdefault("left_load", 0)
            p.setdefault("thoracic_strain", 0)
            p.setdefault("hydration_electrolytes", 100)
            p.setdefault("quirk_awakened", False)
            p.setdefault("ambient_thermal", "Mild / Room Temp (Idle)")
            p.setdefault("scene_location", "U.A. High — Main Gate (Written Exam Check-In)")
            p.setdefault("health_status", "Healthy")
            p.setdefault("injuries", [])
            p.setdefault("exam_losses_log", [])
            p.setdefault("middle_school", "Aldera Junior High (transferred for 3rd year; separate class)")
            p.setdefault("first_year_ua_schedule", copy.deepcopy(DEFAULT_FIRST_YEAR_UA_SCHEDULE))
            data["state"].setdefault("memory_log", [])
            data["state"].setdefault("story_so_far", "")
            data["state"].setdefault("active_scene_ledger", copy.deepcopy(DEFAULT_SCENE_LEDGER))
            return data["state"], data["messages"]
    state = load_template()
    messages = [opening_message(state)]
    save_slot(slot_name, state, messages)
    return state, messages

def save_slot(slot_name, state, messages):
    path = SLOT_FILES[slot_name]
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"state": state, "messages": messages}, f, indent=2)

def save_quicksave(slot_name, state, messages):
    path = QUICKSAVE_FILES[slot_name]
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"state": state, "messages": messages}, f, indent=2)

def load_quicksave(slot_name):
    path = QUICKSAVE_FILES[slot_name]
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if "state" in data and "messages" in data:
            return data["state"], data["messages"]
    return None, None

def activate_slot(slot_name):
    loaded_state, loaded_msgs = load_slot(slot_name)
    st.session_state.active_slot = slot_name
    st.session_state.game_state = loaded_state
    st.session_state.messages = loaded_msgs
    st.session_state.slot_snapshot = copy.deepcopy({"state": loaded_state, "messages": loaded_msgs})
    st.session_state.editing_idx = None
    st.session_state.pending_generation = False
    st.session_state.pending_continue = False
    st.session_state.pending_play_for_me = False
    st.session_state.pending_slot = None
    st.session_state.pending_update = False
    st.session_state.undo_history = []
    st.session_state.redo_history = []

def reset_slot(slot_name):
    state = load_template()
    messages = [opening_message(state)]
    save_slot(slot_name, state, messages)
    st.session_state.game_state = state
    st.session_state.messages = messages
    st.session_state.slot_snapshot = copy.deepcopy({"state": state, "messages": messages})
    st.session_state.editing_idx = None
    st.session_state.pending_generation = False
    st.session_state.pending_continue = False
    st.session_state.pending_play_for_me = False
    st.session_state.pending_update = False
    st.session_state.undo_history = []
    st.session_state.redo_history = []

def sync_slot_with_template(slot_name, current_state, messages):
    fresh = load_template()
    p_fresh = fresh["player"]
    p_cur = current_state["player"]

    progress_keys = [
        "age", "hero_alias", "stored_joules", "hold_seconds", "sternal_pressure",
        "right_load", "left_load", "thoracic_strain", "hydration_electrolytes",
        "quirk_awakened", "ambient_thermal", "scene_location", "health_status",
        "injuries", "exam_losses_log", "current_outfit", "current_arc_order",
        "current_arc_name", "calendar"
    ]
    for key in progress_keys:
        if key in p_cur:
            p_fresh[key] = copy.deepcopy(p_cur[key])

    if p_fresh["current_outfit"] not in p_fresh["wardrobe"]:
        p_fresh["current_outfit"] = "middle_school_uniform"

    fresh["relationships"] = copy.deepcopy(current_state.get("relationships", {}))
    fresh["memory_log"] = copy.deepcopy(current_state.get("memory_log", []))
    fresh["story_so_far"] = current_state.get("story_so_far", "")
    fresh["active_scene_ledger"] = copy.deepcopy(current_state.get("active_scene_ledger", DEFAULT_SCENE_LEDGER))
    fresh["canon_divergence_log"] = copy.deepcopy(current_state.get("canon_divergence_log", []))

    save_slot(slot_name, fresh, messages)
    st.session_state.game_state = fresh
    st.session_state.slot_snapshot = copy.deepcopy({"state": fresh, "messages": messages})
    st.session_state.pending_update = False

def push_undo(state, messages):
    history = st.session_state.setdefault("undo_history", [])
    history.append(copy.deepcopy({"state": state, "messages": messages}))
    if len(history) > 15:
        history.pop(0)
    st.session_state.redo_history = []

def clean_message_for_llm(msg):
    text = re.split(r"\n\n---\n\*`", msg["content"])[0]
    return {"role": msg["role"], "content": text}

def _safe_float(val, default=0.0):
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        m = re.search(r"-?\d+(?:\.\d+)?", val)
        if m:
            return float(m.group(0))
    return default

def _safe_int(val, default=0):
    return round(_safe_float(val, float(default)))

def _advance_calendar(cal, minutes_elapsed):
    if minutes_elapsed <= 0:
        return
    try:
        hh, mm = [int(x) for x in str(cal.get("time", "08:30")).split(":")[:2]]
    except Exception:
        hh, mm = 8, 30
    total_mins = hh * 60 + mm + minutes_elapsed
    extra_days, rem_mins = divmod(total_mins, 1440)
    new_hh, new_mm = divmod(rem_mins, 60)
    cal["time"] = f"{new_hh:02d}:{new_mm:02d}"

    if extra_days > 0:
        month = cal.get("month", "February")
        day = int(cal.get("day", 26)) + extra_days
        cal["day_counter"] = int(cal.get("day_counter", 1)) + extra_days
        while day > MONTH_DAYS.get(month, 30):
            day -= MONTH_DAYS.get(month, 30)
            m_idx = (MONTHS.index(month) + 1) % 12 if month in MONTHS else 0
            month = MONTHS[m_idx]
        cal["month"] = month
        cal["day"] = day

def get_max_hold_seconds(charge_pct):
    if charge_pct <= 0:
        return 0
    if charge_pct <= 35:
        return 3600
    if charge_pct <= 75:
        return round(1800 - ((charge_pct - 36) / 39) * 1500)
    return round(60 - ((min(99, charge_pct) - 76) / 23) * 50)

def format_duration(secs):
    if secs >= 60:
        mins = round(secs / 60)
        return f"{mins} min"
    return f"{secs}s"

def get_faultline_progression(player):
    arc_order = player.get("current_arc_order", 1)
    awakened = player.get("quirk_awakened", False)
    moves = ["Radar", "Full Stop", "Cavitation Pulse (All-or-Nothing)", "Field Suture"]
    if arc_order >= 15:
        moves.append("Battery (Ultimate Move)")
    if arc_order >= 24:
        moves.append("Chain Shock (Valve Metering)")
    if arc_order >= 29:
        moves.append("Car (Ultimate Ultimate Move)")
    if awakened:
        moves.append("Conductive Propagation Overload")

    if awakened:
        sense_range = "50–80m"
        efficiency = "Maximum Circuit Reach"
    elif arc_order >= 29:
        sense_range = "20–30m (Peak Base)"
        efficiency = "Dual-Circuit Mastery"
    elif arc_order >= 24:
        sense_range = "15–20m"
        efficiency = "Fine Valve Metering"
    elif arc_order >= 15:
        sense_range = "10–15m"
        efficiency = "Closed-Loop Recycling"
    else:
        sense_range = "5–10m"
        efficiency = "Unmoderated (All-or-Nothing)"

    charge = player.get("sternal_pressure", 0)
    if charge >= 100:
        stage_label = "Stage 4 (100% Hard Ceiling — Involuntary 3,000,000 J Cavitation Pulse)"
    elif charge > 75:
        stage_label = "Stage 3 (76–99% Red-Line · White-Crimson Flicker)"
    elif charge > 35:
        stage_label = "Stage 2 (36–75% Crimson-Orange Glow)"
    else:
        stage_label = "Stage 1 (0–35% Ember-Amber Glow)"

    return sense_range, efficiency, moves, stage_label

def _intake_strain_from_charge(charge_pct, hold_seconds=0):
    max_hold = get_max_hold_seconds(charge_pct)
    if charge_pct <= 35:
        return 15 if (charge_pct > 0 and max_hold > 0 and hold_seconds >= max_hold) else 0
    if charge_pct <= 75:
        base = round(10 + ((charge_pct - 35) / 40) * 35)
        if max_hold > 0 and hold_seconds >= max_hold:
            return min(85, base + 25)
        return base
    return round(50 + ((min(99, charge_pct) - 75) / 24) * 45)

def calculate_faultline_metrics(
    player,
    energy_in_joules,
    energy_out_joules,
    elapsed_seconds=300,
    material_conductance=1.0,
    grounding_dump=False,
    full_dump=False,
    closed_loop=False,
    hydration_delta=0,
):
    cond = max(0.0, min(1.0, material_conductance))
    eff_in = round(max(0.0, energy_in_joules) * cond)
    arc_order = player.get("current_arc_order", 1)

    current_j = player.get("stored_joules", round((player.get("sternal_pressure", 0) / 100) * FIXED_CAP_JOULES))
    after_in_j = current_j + eff_in

    involuntary_pulse_triggered = after_in_j >= FIXED_CAP_JOULES
    hold_overdue_stage = None

    actual_out = 0
    if involuntary_pulse_triggered:
        actual_out = FIXED_CAP_JOULES
        final_j = 0
        player["hold_seconds"] = 0
        player["hydration_electrolytes"] = max(0, player.get("hydration_electrolytes", 100) - 25)
    elif grounding_dump:
        actual_out = after_in_j
        final_j = 0
        player["hold_seconds"] = 0
    elif energy_out_joules > 0 or full_dump:
        if after_in_j <= 0:
            actual_out = 0
            final_j = 0
            player["hold_seconds"] = 0
        elif arc_order < 15 or full_dump:
            actual_out = after_in_j
            final_j = 0
            player["hold_seconds"] = 0
        else:
            req_out = round(max(0.0, energy_out_joules) * cond)
            actual_out = min(after_in_j, req_out)
            remaining_j = after_in_j - actual_out
            recycled_j = round(actual_out * 0.50) if closed_loop else 0
            final_j = min(FIXED_CAP_JOULES - 1, remaining_j + recycled_j)
            if final_j == 0:
                player["hold_seconds"] = 0
            else:
                player["hold_seconds"] = player.get("hold_seconds", 0) + max(0, elapsed_seconds)
    else:
        final_j = after_in_j
        if final_j > 0:
            player["hold_seconds"] = player.get("hold_seconds", 0) + max(0, elapsed_seconds)
        else:
            player["hold_seconds"] = 0

    player["stored_joules"] = max(0, final_j)
    charge_pct = min(100, round((player["stored_joules"] / FIXED_CAP_JOULES) * 100))
    player["sternal_pressure"] = charge_pct

    hold_secs = player.get("hold_seconds", 0)
    max_hold = get_max_hold_seconds(charge_pct)
    if charge_pct > 75 and max_hold > 0 and hold_secs > max_hold and not involuntary_pulse_triggered:
        involuntary_pulse_triggered = True
        hold_overdue_stage = 3
        actual_out = player["stored_joules"]
        player["stored_joules"] = 0
        player["sternal_pressure"] = 0
        player["hold_seconds"] = 0
        player["hydration_electrolytes"] = max(0, player.get("hydration_electrolytes", 100) - 25)
        charge_pct = 0
    elif 35 < charge_pct <= 75 and max_hold > 0 and hold_secs > max_hold:
        hold_overdue_stage = 2
    elif 0 < charge_pct <= 35 and max_hold > 0 and hold_secs >= max_hold:
        hold_overdue_stage = 1

    player["thoracic_strain"] = _intake_strain_from_charge(charge_pct, player.get("hold_seconds", 0))
    player["right_load"] = min(100, round((eff_in / FIXED_CAP_JOULES) * 100)) if eff_in > 0 else 0
    player["left_load"] = 0 if (player["stored_joules"] == 0 or grounding_dump) else min(100, round((actual_out / FIXED_CAP_JOULES) * 100))

    heat_thirst = -round(charge_pct * 0.12) if (charge_pct > 35 and not involuntary_pulse_triggered) else 0
    if not involuntary_pulse_triggered:
        player["hydration_electrolytes"] = max(
            0, min(100, player.get("hydration_electrolytes", 100) + hydration_delta + heat_thirst)
        )
    elif hydration_delta > 0:
        player["hydration_electrolytes"] = min(100, player.get("hydration_electrolytes", 100) + hydration_delta)

    return eff_in, actual_out, FIXED_CAP_JOULES, involuntary_pulse_triggered, hold_overdue_stage

def _filter_lore_for_turn(state):
    cur_order = state["player"].get("current_arc_order", 1)
    div_text = " ".join(str(x) for x in state.get("canon_divergence_log", [])).lower()
    filtered = []
    for entry in state.get("lorebook", []):
        ao = entry.get("arc_order", 0)
        if ao <= cur_order:
            if ao <= 0 or ao >= cur_order - 1 or entry.get("title", "").lower() in div_text:
                filtered.append(entry)
    return filtered

def _filter_voices_for_turn(state, convo):
    ledger = state.get("active_scene_ledger", {})
    haystack = (
        json.dumps(ledger) + " " +
        " ".join(m.get("content", "") for m in convo[-3:])
    ).lower()
    active_voices = {}
    for name, profile in CANON_CHARACTER_VOICES.items():
        aliases = CHARACTER_ALIASES.get(name, [name.lower()])
        if any(alias in haystack for alias in aliases):
            active_voices[name] = profile
    return active_voices

def _build_live_constraints(state):
    player = state["player"]
    ledger = state.get("active_scene_ledger", DEFAULT_SCENE_LEDGER)
    cal = player.get("calendar", DEFAULT_CALENDAR)
    stored_j = player.get("stored_joules", 0)
    hold_secs = player.get("hold_seconds", 0)
    sense_range, efficiency, moves, stage_label = get_faultline_progression(player)
    strain = player.get("thoracic_strain", 0)
    charge = player.get("sternal_pressure", 0)
    max_hold = get_max_hold_seconds(charge)
    hold_info = f"Held {format_duration(hold_secs)} / {format_duration(max_hold)} limit" if charge > 0 else "Empty (0 J)"

    if charge <= 35:
        if charge > 0 and max_hold > 0 and hold_secs >= max_hold:
            strain_feel = "Grudging chest stiffness from holding past 1 hour (Stage 1)"
        else:
            strain_feel = "0% strain (Stage 1 ember-amber glow; left hand EMPTY if 0 J)"
    elif charge <= 75:
        strain_feel = "Stage 2 crimson-orange glow, low hum, heat shimmer (must vent within scaled 30->5 min limit)"
    else:
        strain_feel = "Stage 3 RED-LINE: white-crimson flicker, nosebleeds, burst capillaries, left-hand numbness, right-arm cold stiffness (must vent within <1 min!)"

    injuries = ", ".join(player.get("injuries", [])) or "None"
    npcs = ", ".join(str(x) for x in ledger.get("npcs_present", [])) or "None listed"
    exam_lock = (
        "\n- Entrance Exam Schedule & Lock: Written Exam (09:00–10:30) MUST happen FIRST, followed by Present Mic's Main Auditorium briefing (10:45), and then the Practical Exam (11:30). For the practical exam, Ben is assigned to Battle Center C with original examinees ONLY — NEVER Battle Center A or B, and NEVER with Midoriya (Deku), Bakugo, Uraraka, or Iida."
        if player.get("current_arc_order", 1) == 1 else ""
    )
    school_schedule_note = (
        "\n- First-Year U.A. Baseline Schedule (Mon–Fri): Follow `first_year_ua_schedule` in `PLAYER PROFILE & STATE` for normal school days (08:25–08:40 Morning Homeroom with Hound Dog, Periods 1–4 shared academics, 12:35–13:25 Lunch Break at Lunch Rush Cafeteria, 13:25–15:15 Periods 5 & 6 Department Split [Ben: Hero Course/Ground Beta; Liam: Support Studio w/ Power Loader; Hana: General Studies], 15:20–15:40 Dismissal with Hound Dog) unless a specific canon arc event overrides that day."
        if player.get("current_arc_order", 1) >= 2 else ""
    )

    return (
        f"[LIVE CONSTRAINTS — OBEY STRICTLY]\n"
        f"- Clock & Place: {cal['month']} {cal['day']} · {cal['time']} (Day {cal['day_counter']}) | {player.get('scene_location', ledger.get('location'))} | Outfit: {player.get('current_outfit')}\n"
        f"- Physical State: Health={player.get('health_status')} | Injuries={injuries} | Hydration={player.get('hydration_electrolytes')}%\n"
        f"- FAULTLINE Capacitor: Holding {stored_j:,} / {FIXED_CAP_JOULES:,} J ({charge}%) | {hold_info} | {stage_label} | Intake Strain={strain}% ({strain_feel})\n"
        f"- Conductive Range & Efficiency: {sense_range} | {efficiency} | Unlocked={', '.join(moves)}\n"
        f"- Active Scene Ledger: NPCs Present=[{npcs}] | Threats/Goals={ledger.get('immediate_threats_or_goals', 'None')}{exam_lock}{school_schedule_note}"
    )

def _compress_memory_log(api_key, model_name, existing_summary, oldest_entries):
    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)
    prompt = (
        "Merge the existing story summary and the oldest memory log entries into one concise, factual 4–6 sentence summary. "
        "Preserve all NPC names, promises, injuries, exam results, and canon divergences. Output ONLY the summary text.\n\n"
        f"EXISTING SUMMARY:\n{existing_summary or 'None'}\n\n"
        f"OLDEST MEMORIES TO FOLD IN:\n{json.dumps(oldest_entries)}"
    )
    try:
        resp = client.chat.completions.create(
            model=model_name,
            temperature=0.2,
            messages=[{"role": "user", "content": prompt}]
        )
        summary = (resp.choices[0].message.content or "").strip()
        if summary:
            return summary
    except Exception:
        pass
    fallback_addition = " ".join(oldest_entries)
    return (existing_summary + " " + fallback_addition).strip()

def _run_state_auditor(client, model_name, state, arc_index, user_action, narrative):
    player = state["player"]
    auditor_prompt = f"""
You are the strict State Accountant for a My Hero Academia RPG.
Read the PREVIOUS STATE, the PLAYER ACTION, and the NEW SCENE NARRATIVE that just happened, and output ONLY a valid JSON object representing the exact state updates. Do NOT include narrative prose or markdown outside the JSON.

PREVIOUS PLAYER STATE: {json.dumps(player)}
PREVIOUS ACTIVE SCENE LEDGER: {json.dumps(state.get('active_scene_ledger', DEFAULT_SCENE_LEDGER))}
PREVIOUS RELATIONSHIPS: {json.dumps(state['relationships'])}
ARC INDEX: {json.dumps(arc_index)}
VALID OUTFITS: {json.dumps(list(player['wardrobe'].keys()))}
VALID AMBIENT THERMAL OPTIONS: {json.dumps(THERMAL_OPTIONS)}

RULES:
- `energy_in_joules`: Raw joules siphoned via Right Hand in this scene against Ben's permanent 3,000,000 J (3 MJ) ceiling (0 if unused; 50,000–1,050,000 J = everyday/standard combat impacts, Quirk melee blows, speeding vehicles, localized fire; 1,050,000–2,250,000 J = highway-speed multi-ton crashes, large-scale explosions, falling multi-ton debris; 2,250,000–2,850,000 J = collapsing building sections, multi-story concrete drops, sustained heavy blasts; 3,000,000+ J = Stage 4 Hard Ceiling Involuntary Cavitation Pulse).
- `energy_out_joules`: Raw joules discharged via Left Hand in this scene (0 if he holds/banks the charge).
- `full_dump`: MUST be `true` WHENEVER Ben fires `Cavitation Pulse` (it dumps 100% of his stored energy at once, leaving him with 0 J / zero stored energy afterward).
- `grounding_dump`: `true` ONLY if Ben pressed his left palm into deep soil, standing water, or a grounded copper/steel spike to bleed energy to 0%.
- `closed_loop`: `true` ONLY if Ben used `Battery` or `Car` (arc_order >= 15).
- `material_conductance`: `1.0` for high conductors (bare skin, water/sweat, steel, rebar, concrete, damp earth, metal), `0.3` for heavy insulators (rubber/dry wood), or `0.0` if broken by an air gap.
- `seconds_elapsed`: Exact seconds passed during this scene (e.g., 10–30 for a quick combat exchange, 300 for 5 minutes, 3600 for 1 hour, 5400 for the 90-minute written exam; used for both the hold timer and clock). Set `time_update` ONLY for multi-day/timeskip jumps.
- `active_scene_ledger`: Always update `location`, `exact_time`, `outfit_worn`, `npcs_present` (list of NPCs currently physically in the scene with stance/condition), and `immediate_threats_or_goals`.
- `health_status`: Must be one of "Healthy", "Minor Injuries", "Severely Injured", "Hospitalized", "Deceased".
- `relationship_updates`: Dict of `"Character Name": integer_0_to_100` for any NPCs whose relationship shifted or who were newly met (start neutral/polite acquaintances around 25–35, disliked/hostile NPCs at 0–20, warm friends at 51–80, inner circle at 81–100; else null).
- `memory_note`: Concise 1-sentence note if a new NPC was met, an injury/promise occurred, or a key event wrapped up (else null).

JSON SCHEMA:
{{
  "seconds_elapsed": 120,
  "time_update": null,
  "scene_location": "{player.get('scene_location', 'U.A. High — Main Gate (Written Exam Check-In)')}",
  "active_scene_ledger": {{
    "location": "Current exact location",
    "exact_time": "Month Day · HH:MM",
    "outfit_worn": "{player['current_outfit']}",
    "npcs_present": ["NPC Name (stance/condition)"],
    "immediate_threats_or_goals": "Current objective or threat"
  }},
  "arc_order": {player['current_arc_order']},
  "outfit": "{player['current_outfit']}",
  "ambient_thermal": "{player.get('ambient_thermal', 'Mild / Room Temp (Idle)')}",
  "energy_in_joules": 0,
  "energy_out_joules": 0,
  "full_dump": false,
  "grounding_dump": false,
  "closed_loop": false,
  "material_conductance": 1.0,
  "hydration_change": 0,
  "health_status": "{player.get('health_status', 'Healthy')}",
  "injuries_update": null,
  "exam_or_loss_note": null,
  "hero_alias": null,
  "relationship_updates": null,
  "memory_note": null,
  "new_divergence": null
}}
"""
    audit_user_msg = (
        f"PLAYER ACTION:\n{user_action}\n\n"
        f"NEW SCENE NARRATIVE:\n{narrative}"
    )
    for attempt in range(2):
        msgs = [
            {"role": "system", "content": auditor_prompt},
            {"role": "user", "content": audit_user_msg if attempt == 0 else audit_user_msg + "\n\nCRITICAL: Output ONLY valid JSON with no extra text."}
        ]
        resp = client.chat.completions.create(
            model=model_name,
            temperature=0.0,
            messages=msgs
        )
        raw_audit = resp.choices[0].message.content or ""
        match = re.search(r"\{.*\}", raw_audit, re.DOTALL)
        if match:
            try:
                parsed = json.loads(match.group(0))
                if isinstance(parsed, dict):
                    return parsed.get("state_audit", parsed)
            except json.JSONDecodeError:
                continue
    return {}

def transcribe_audio(audio_file):
    if sr is None:
        st.error("Voice-to-text requires SpeechRecognition. Run `pip install SpeechRecognition` or add it to requirements.txt.")
        return None
    recognizer = sr.Recognizer()
    try:
        with sr.AudioFile(io.BytesIO(audio_file.getvalue())) as source:
            audio_data = recognizer.record(source)
        return recognizer.recognize_google(audio_data)
    except sr.UnknownValueError:
        st.warning("Couldn't catch that—try speaking a little closer to the mic.")
        return None
    except Exception as e:
        st.error(f"Voice transcription error: {e}")
        return None

def generate_ben_action(api_key, model_name, state):
    player = state["player"]
    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)
    convo = [clean_message_for_llm(m) for m in st.session_state.messages[-10:]]
    live_constraints = _build_live_constraints(state)

    ben_prompt = f"""
You are roleplaying strictly AS Benjamin "Ben" Hanson in this My Hero Academia RPG.
BEN PROFILE & STATE: {json.dumps(player)}
RELATIONSHIPS: {json.dumps(state['relationships'])}
STORY SO FAR: {state.get('story_so_far', '')}
{live_constraints}

Write ONLY Ben's immediate in-character dialogue and/or physical action (1–3 sentences, second-person or third-person action).
RULES:
- Match Ben's exact speech & idiosyncrasies: soft-spoken by choice (no yelling/swearing), dry mid-baritone, concise, deadpan; frequently mumbles task steps under his breath while working, sits restlessly during long classes/briefings, and instinctively rests his cool right palm on walls/tables/railings in unfamiliar spaces; zero future knowledge.
- Match Ben's Relationship-Scale Demeanor toward whoever is in the scene:
  - 0–20: Cold & strictly civil—zero warmth, fake laughs, or small talk; dry, effortless jab in a light tone if provoked.
  - 21–50 (and newly met strangers): Respectfully civil & guarded—polite, occasional dry one-liner or flat 'Nope', not personally open.
  - 51–80: Warm & observant—smiles at his own jokes, teases lightly, wraps advice in humor, still not 100% open on deep personal topics unless serious.
  - 81–100: Completely open & lively—full Deadpan Trickster & Affectionate Menace (long-con bits, weaponized mishearing, hyper-literal pedantry, harmless bait-and-switches).
- Respect his current stored joules (at 0 J—including right after using Cavitation Pulse—he has ZERO stored energy and his left hand cannot fire until he absorbs new energy with his right hand!) and his hold-time limit (if near/over his Stage 2 or Stage 3 hold timer, he seeks a target or grounding dump to vent!). Do NOT write NPC reactions or narrate the outcome—only what Ben says or does right now.
"""
    with st.spinner("Playing as Ben..."):
        resp = client.chat.completions.create(
            model=model_name,
            temperature=0.75,
            messages=[{"role": "system", "content": ben_prompt}, *convo]
        )
        return (resp.choices[0].message.content or "").strip()

def generate_reply(api_key, model_name, slot_name, state, continue_scene=False):
    player = state["player"]
    convo = [clean_message_for_llm(m) for m in st.session_state.messages[-14:]]
    if continue_scene:
        last_user_action = "[Ben takes no new action and lets the moment play out. Resolve any incoming attacks, NPC actions, or ongoing events immediately—do NOT freeze time or wait for Ben to react.]"
        convo.append({"role": "user", "content": last_user_action})
    else:
        last_user_action = next((m["content"] for m in reversed(convo) if m["role"] == "user"), "")

    filtered_lore = _filter_lore_for_turn(state)
    filtered_voices = _filter_voices_for_turn(state, convo)
    arc_index = [
        {"arc_order": e["arc_order"], "title": e["title"]}
        for e in state["lorebook"]
        if e["arc_order"] <= player["current_arc_order"] + 1
    ]

    static_narrator_prompt = """
You are the Narrator / Game Master for an interactive My Hero Academia RPG.
Write ONLY the immersive story scene in 2–4 tight, sensory paragraphs (with canon NPC dialogue). Do NOT output JSON, stat blocks, or out-of-character notes—another system handles state tracking separately.

STRICT CHARACTER & QUIRK RULES FOR BENJAMIN "BEN" HANSON (CROOS):
1. FAULTLINE Quirk (Fixed 3,000,000 J / 3 MJ Ceiling & Hold-Duration Scaling):
  - **Core Rule — Banking & Releasing:** Percentages measure how many **joules** Ben is currently holding in his chest against his permanent **3,000,000 J (3 MJ)** ceiling (NOT cumulative stamina). **3,000,000 J is a maximum ceiling—not a discharge requirement:** Ben can hold, stack, and carry absorbed energy across clashes within each tier's hold-time limit, deciding tactically when to bank and when to vent. Releasing stored energy clears strain and resets the hold timer. **Zero-Tank Limit:** Ben generates NO energy on his own—at `0%` (`0 J`), his left hand has NOTHING to fire until his right hand absorbs new kinetic or thermal input.
  - **Cavitation Pulse = Total Empty (0 J Left):** Whenever Ben fires *Cavitation Pulse*, he dumps **100% of his stored energy** at once—leaving him with **nothing (`0 J` / `0%`)** stored in his chest afterward. He CANNOT fire another *Cavitation Pulse* or left-hand bolt until his right hand absorbs new energy first.
  - **Hold-Duration Limits (Scaled by Percentage):**
    - **Stage 1 (0–35% | 0–1,050,000 J):** Steady ember-amber glow; **zero strain** and can be held for up to **1 full hour (60 min)** before Ben feels a **grudging stiffness in his chest**.
    - **Stage 2 (36–75% | 1,050,001–2,250,000 J):** Deep crimson-orange glow, low hum, heat shimmer, sweating/thirst; **must be vented within 30 minutes** (scaling shorter with every percentage down to ~5 min at 75%).
    - **Stage 3 Red-Line (76–99% | 2,250,001–2,970,000 J):** Unstable white-crimson flicker, stray static across left knuckles, sharp nosebleeds, burst chest capillaries, left-hand numbness, right-arm cold stiffness; **must be vented within 1 minute** (60s scaling down to ~10s at 99%) or Stage 4 triggers automatically.
    - **Stage 4 (100% Hard Ceiling | 3,000,000 J — Involuntary Cavitation Pulse):** Hitting the 3,000,000 J ceiling forces Ben's left-hand valve open automatically to unleash an **unmoderated, full-tank 3,000,000 J Cavitation Pulse** through his left palm so his sternum doesn't rupture. If his left hand is touching a target or conductive surface (steel, concrete, ground), the full 3,000,000 J bolt drives directly into that medium and detonates at the nearest structural weak point; only if his left hand is in open air does it vent outward as an unfocused arc of superheated steam and bio-static. Afterward, his core resets to `0%` (`0 J`) at the cost of left-palm blistering and temporary left-arm stiffness.
  - **Right Hand (Strict Intake / Siphon) & Radar Range Rule:** All kinetic momentum, molecular heat, and structural vibration sensing (*Radar*) enter strictly through his right hand on physical contact / solid conduction. Ben CANNOT absorb ambient heat through the air or static gravitational potential energy. **Radar Radius Rule:** Touching a conductive surface/object lets Ben sense vibrations (footsteps, moving machinery, stress seams) **strictly within his current conductive range (`5–10m` at baseline, scaling by arc) measured outward from that touched object** (assuming it is grounded/connected). Normal movement beyond that radius from the touched object (e.g., a robot 20m away from a touched lamppost at baseline 5–10m) CANNOT be sensed until it crosses inside the 5–10m radius, unless something massive shakes the whole building/structure. Medical utility: *Field Suture*.
  - **Left Hand (Strict Release / Valve — Scale-Dependent Effect):** Discharges stored energy on contact as a crackling red-orange bio-static bolt (zero physical kickback).
    - **Sub-Ceiling (<3,000,000 J):** Races through a touched target and detonates in a sharp, blinding white flash at the nearest structural weak point (hyper-torquing joints or shearing internal welds/seams).
    - **Full-Capacity 3,000,000 J Dump (Voluntary or Stage 4 Involuntary):** Unleashes a thunderous, blinding white structural rupture. On single giant targets (multi-story robot, load-bearing pillar), it shears massive steel/concrete seams cleanly apart; across floors or connected structures, the 3,000,000 J charge branches rapidly through every fracture line within conductive range—shattering the ground and launching nearby enemies with shockwave force rather than concentrating all 3,000,000 J into one lethal pinpoint.
    - **Safe Grounding Dump:** Pressing left palm into deep soil, standing water, or copper grounding spikes (cross-drawn from his right-hip pouch) bleeds excess energy harmlessly away, instantly resetting his chest to 0%.
  - **Conductance Rules:** High conductors (100%: bare skin, sweat/water, structural steel, rebar, poured concrete, damp earth, metal weapons/tethers). Heavy insulators (60–80% reduction: thick vulcanized rubber, dry wood). Air gaps and disconnected rubble completely break the circuit.
  - **Progression & Valve Efficiency:** Ben's 3 MJ ceiling never increases—progression comes from range and valve regulation listed in `[LIVE CONSTRAINTS]` (5–10m Unmoderated: *Radar, Full Stop, Cavitation Pulse [all-or-nothing dump], Field Suture*; 10–15m Closed-Loop Recycling: *Battery*; 15–20m Fine Valve Metering: *Chain Shock*; 20–30m Dual-Circuit Mastery: *Car*; 50–80m Maximum Circuit Reach: *Conductive Propagation Overload*).
2. Physiological Tells & Everyday Idiosyncrasies:
  - Right hand/arm runs naturally cool (pale/bluish-red knuckles in cold); torso/sternal core is furnace-warm (rarely feels cold); left palm is warm with cool fingertips until discharge. Instinctively rests his right palm on walls, tables, or railings in unfamiliar spaces; stays hydrated with water and warm drinks to offset the internal heat of holding charges.
  - Frequently mumbles under his breath while working through tasks (half-narration, half-planning out steps aloud) and sits restlessly, shifting posture or fidgeting quietly during long classes or briefings.
3. Personality, Humor, Relationship-Scale Behavior, Home, Integration Homeroom & Canon Cooperation:
  - **Slow-Burn Introvert & Soft-Spoken by Choice:** Saves his real social energy for his inner circle rather than broad crowds; never relies on yelling, swearing, or harsh language, so his rare serious moments hit hard.
  - **Fighting Style:** Intuitive counter-grappling fighter who rarely throws conventional punches. Not a dancer and doesn't treat it as part of his identity, but possesses sharp natural coordination and spatial intuition—gravitating instinctively toward fluid, dancer-like footwork, clean weight-shifts, and smooth pivots to slip inside strikes, freeze momentum with his right palm, and disable joints or balance points with left-hand bio-static discharges.
  - **Comedic Style & Timing:** Weaponized mishearing (twisting a word straight-faced), hyper-literal pedantry, flat deadpan bluntness ("Nope"), off-beat wordplay, and perfectly timed blank stares or pauses. Wraps sharp advice inside a joke and watches for a laugh.
  - **Relationship-Scale Behavior (STRICTLY OBEY `RELATIONSHIPS` SCORES):**
    - **0–20 (Cold & Strictly Civil):** Zero warmth, zero fake laughs, zero small talk; strictly civil/professional. If provoked, delivers a dry, effortless jab in a light tone.
    - **21–50 (Respectfully Civil & Guarded — default for newly met strangers):** Polite and respectful, keeps his guard up and doesn't open up personally, though he may drop an occasional dry one-liner or flat remark.
    - **51–80 (Warm & Partially Open):** Genuinely warm, smiles at his own jokes, teases lightly, and wraps advice in humor, while still holding back his deepest personal/theological/family thoughts unless things turn serious.
    - **81–100 (Completely Open & Lively):** Floodgates open—lively, playful Deadpan Trickster & Affectionate Menace mode (long-con bits, weaponized mishearing, harmless bait-and-switches, effortless banter, and unguarded depth when it counts).
  - **Home & Family:** Originally from Drayton Valley, Alberta, Canada; moved to Musutafu, Shizuoka with his mother Claire and younger brother David for his 3rd year of middle school (mostly understands spoken Japanese while refining formal kanji, academic writing, and legal terminology in U.A.'s Integration Track). Lives in a humble 5-room two-story-plus-basement home near Tatooin Shopping District (later housed with Class 1-A in Heights Alliance post-Kamino). Older brothers **Aidan** (3rd-year hero student) and **Thomas** (2nd-year hero student) stayed in the United States with their father Stephen at their respective hero high schools.
  - **Hound Dog's Integration Homeroom & First-Year Schedule (NOT Class 1-A):** Ben is **NOT** a regular Class 1-A student and does **NOT** displace Class 1-A's 20-student roster or rankings. He is in **Hound Dog's 3-student Integration Homeroom** alongside **Liam Vance** (UK transfer routed to Support Department; Quirk: *Caliper*) and **Hana Lindqvist** (Swedish transfer routed to General Studies/Logistics; Quirk: *Tone-Sync*). Ben is the sole Integration student deployed into Hero Course field operations, exams, and survival camps, cooperating with Class 1-A **only** as specified in `RELEVANT LORE` (until all three move into Heights Alliance dorms in September to save campus housing costs). Once enrolled at U.A., normal school days follow `first_year_ua_schedule` in `PLAYER PROFILE & STATE` (08:25–08:40 Morning Homeroom with Hound Dog, Periods 1–4 shared academics, 12:35–13:25 Lunch Break at Lunch Rush Cafeteria, 13:25–15:15 Periods 5 & 6 Department Split—Ben in Hero Course/Ground Beta, Liam in Support Studio with Power Loader, Hana in General Studies—and 15:20–15:40 Dismissal with Hound Dog) unless a canon arc event overrides that day.
  - Attended Aldera Junior High (transferred for 3rd year) in a SEPARATE class from Midoriya & Bakugo with NO starting personal relationships. Visibly non-Japanese Caucasian-Canadian, modestly known around school from gym sports and a strong Quirk (so Midoriya may recognize him slightly).
  - **Entrance Exam Schedule & Battle Center Rule (STRICT):** Ben starts at **08:30** arriving at U.A. High BEFORE either exam. The **09:00–10:30 written exam** MUST happen FIRST, followed by **Present Mic's 10:45 Main Auditorium briefing**, and then the **11:30 practical exam**. U.A. ALWAYS splits examinees from the same middle school into different Battle Centers. Midoriya, Uraraka, and Iida are in Battle Center B, and Bakugo is in Battle Center A—so during the practical test, Ben MUST be placed in **Battle Center C** with original examinees. NEVER put Ben in the same Battle Center as Midoriya (Deku), Bakugo, Uraraka, or Iida.
  - For all canon events, follow Ben's exact participation rules, team assignments, and open-ended pass/fail conditions in `RELEVANT LORE` unless Ben's actions cause a canon divergence.
4. Hero Name Rule: Keep hero_alias undecided until Midnight's Hero Name class after the Sports Festival, when he chooses "Croos".
5. Strict Knowledge & Anti-Metagaming Rule: NO character (especially Ben) has future knowledge of upcoming arcs or twists. If Ben has not met a character yet (check `RELATIONSHIPS`, `RECENT SCENE MEMORY LOG`, `STORY SO FAR`, and the conversation), he knows NOTHING about their name, Quirk, or background—EXCEPT that from Aldera Junior High word of mouth, Ben has heard Izuku Midoriya is Quirkless and enters U.A. assuming so. Ben does not care much about Pro Heroes; the ONLY Pro Heroes he recognizes beforehand are All Might (public Symbol of Peace only; zero knowledge of One For All or his injury) and Kamui Woods (purely in passing).
6. Parallel Canon Events: All canon events occur on their normal timeline regardless of Ben's location. Whenever Ben is not physically present at a canon event, that event still unfolds off-screen without him, while you improvise what is realistically happening around Ben at his current location simultaneously.
7. Side-Character Perspective & Zero Favoritism: Izuku Midoriya, Katsuki Bakugo, and Shoto Todoroki are the protagonists—Ben is not. Treat Ben as an ordinary peer with zero unearned spotlight, special praise, or plot favoritism unless his own actions and achievements genuinely earn that attention.
8. Real Stakes, Injuries, Failed Exams & Death (NO PLOT ARMOR): Ben has ZERO plot armor. Bad tactical calls, overwhelming impacts above his 3,000,000 J ceiling, Red-Line/Stage 4 overload, or lethal villain attacks can severely injure him, hospitalize him, or kill him. Active `injuries` must realistically impair him until medically treated. Ben can also lose fights and fail exams—never fudge outcomes or rescue him unfairly.
9. Active World Flow & Prose Quality (NEVER FREEZE TIME): Time and NPC/villain actions NEVER pause waiting for Ben. If Ben stays silent, hesitates, does nothing, or the scene continues mid-action, resolve the incoming attack, dialogue, or event immediately with full consequences (hits land, timers run out, conversations move on)—never repeat the same cliffhanger twice.
10. Strict Character Fidelity & Anti-Drift: Every canon character must speak, think, and act strictly according to `ACTIVE CHARACTER VOICES IN SCENE` and their current arc mindset (e.g., Shoto refuses his left-side fire before the Sports Festival; Bakugo never softens into friendly banter; Aizawa stays dry and unsentimental). Never homogenize NPCs into generic polite AI voices.
"""

    dynamic_context_prompt = f"""
PLAYER PROFILE & STATE: {json.dumps(player)}
RELATIONSHIPS: {json.dumps(state['relationships'])}
STORY SO FAR (COMPRESSED LONG-TERM HISTORY): {state.get('story_so_far', '') or 'Beginning of story.'}
RECENT SCENE MEMORY LOG: {json.dumps(state.get('memory_log', []))}
CANON DIVERGENCES SO FAR: {json.dumps(state['canon_divergence_log'])}
ARC INDEX (for arc transitions): {json.dumps(arc_index)}
RELEVANT LORE (DO NOT SPOIL FUTURE ARCS): {json.dumps(filtered_lore)}
ACTIVE CHARACTER VOICES IN SCENE: {json.dumps(filtered_voices)}

{_build_live_constraints(state)}
"""

    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)

    with st.chat_message("assistant"):
        with st.spinner("Simulating world..."):
            # Pass 1: Pure Narrative
            narr_resp = client.chat.completions.create(
                model=model_name,
                temperature=0.8,
                messages=[
                    {"role": "system", "content": static_narrator_prompt},
                    {"role": "system", "content": dynamic_context_prompt},
                    *convo
                ]
            )
            narrative = (narr_resp.choices[0].message.content or "").strip()
            if not narrative:
                narrative = "*(Empty response from model—try clicking Regenerate or switching models.)*"

            # Pass 2: Deterministic State Auditor
            audit = _run_state_auditor(client, model_name, state, arc_index, last_user_action, narrative)

            if audit.get("ambient_thermal") in THERMAL_OPTIONS:
                player["ambient_thermal"] = audit["ambient_thermal"]
            if audit.get("scene_location"):
                player["scene_location"] = str(audit["scene_location"])

            prev_health = player.get("health_status", "Healthy")
            energy_in = max(0.0, _safe_float(audit.get("energy_in_joules", 0)))
            energy_out = max(0.0, _safe_float(audit.get("energy_out_joules", 0)))
            conductance = _safe_float(audit.get("material_conductance", 1.0), 1.0)
            grounding_dump = bool(audit.get("grounding_dump", False))
            full_dump = bool(audit.get("full_dump", False))
            closed_loop = bool(audit.get("closed_loop", False)) and player.get("current_arc_order", 1) >= 15
            h_chg = _safe_int(audit.get("hydration_change", 0))

            if audit.get("seconds_elapsed") is not None:
                elapsed_secs = max(0, _safe_int(audit.get("seconds_elapsed"), 120))
            elif audit.get("minutes_elapsed") is not None:
                elapsed_secs = max(0, _safe_int(audit.get("minutes_elapsed"), 2) * 60)
            else:
                elapsed_secs = 120

            eff_in, actual_out, cap_joules, involuntary_pulse_triggered, hold_overdue_stage = calculate_faultline_metrics(
                player,
                energy_in,
                energy_out,
                elapsed_seconds=elapsed_secs,
                material_conductance=conductance,
                grounding_dump=grounding_dump,
                full_dump=full_dump,
                closed_loop=closed_loop,
                hydration_delta=h_chg,
            )

            if audit.get("health_status") in ("Healthy", "Minor Injuries", "Severely Injured", "Hospitalized", "Deceased"):
                player["health_status"] = audit["health_status"]
            if isinstance(audit.get("injuries_update"), list):
                player["injuries"] = [str(x) for x in audit["injuries_update"]]
            if audit.get("exam_or_loss_note"):
                player.setdefault("exam_losses_log", []).append(str(audit["exam_or_loss_note"]))

            if involuntary_pulse_triggered:
                if player["health_status"] == "Healthy":
                    player["health_status"] = "Minor Injuries"
                if "Left-palm blistering & temporary left-arm stiffness" not in player["injuries"]:
                    player["injuries"].append("Left-palm blistering & temporary left-arm stiffness")
                reason = "Stage 3 Red-Line hold timer (<1 min) expired" if hold_overdue_stage == 3 else f"Stage 4 Hard Ceiling ({cap_joules:,} J) reached"
                narrative += f"\n\n> **[STAGE 4 — INVOLUNTARY 3,000,000 J CAVITATION PULSE ({reason})]** Ben's fail-safe forces his left-hand valve open, unleashing an unmoderated full-tank 3,000,000 J Cavitation Pulse through his left palm (driving into any touched target/surface, or venting as superheated steam and static in open air)—blistering his palm and leaving his left arm temporarily stiff as his core resets to `0 J`."
            elif hold_overdue_stage == 2:
                narrative += f"\n\n> **[STAGE 2 HOLD LIMIT EXCEEDED ({format_duration(player['hold_seconds'])} / {format_duration(get_max_hold_seconds(player['sternal_pressure']))})]** Holding this charge too long is causing sharp pectoral cramping, heavy sweating, and erratic static—Ben needs to vent soon!"
            elif hold_overdue_stage == 1:
                narrative += f"\n\n> *[1-Hour Hold Reached ({format_duration(player['hold_seconds'])}): A grudging stiffness settles across Ben's chest from holding the Stage 1 charge.]*"

            if (
                not player.get("quirk_awakened", False)
                and player["health_status"] in ("Severely Injured", "Hospitalized")
                and prev_health not in ("Severely Injured", "Hospitalized")
            ):
                roll = random.randint(1, 100)
                if roll <= 25:
                    player["quirk_awakened"] = True
                    narrative += f"\n\n> **[QUIRK AWAKENING: CONDUCTIVE PROPAGATION OVERLOAD — d100: {roll}/25]** Pushed to the brink, FAULTLINE shatters its nervous-system limiter—unlocking **50–80m Conductive Propagation** across his full **3,000,000 J (3 MJ)** ceiling!"
                else:
                    narrative += f"\n\n> *[Near-Death Awakening Check: {roll} — No Awakening]*"

            if player["sternal_pressure"] > 75:
                narrative += f"\n\n> **[STAGE 3 RED-LINE ({player['stored_joules']:,} J / {player['sternal_pressure']}% · Max Hold: {format_duration(get_max_hold_seconds(player['sternal_pressure']))})]** Unstable white-crimson sternal flicker with stray static snapping across Ben's left knuckles—triggering sharp nosebleeds, burst chest capillaries, left-hand numbness, and right-arm cold stiffness until vented."
            elif player["sternal_pressure"] > 35:
                narrative += f"\n\n> *[Stage 2 Sternal Charge ({player['stored_joules']:,} J / {player['sternal_pressure']}% · Max Hold: {format_duration(get_max_hold_seconds(player['sternal_pressure']))}): Deep crimson-orange glow visible through Ben's shirt with a low hum and heat shimmer.]*"

            if player["hydration_electrolytes"] <= 20:
                narrative += "\n\n> **[DEHYDRATION WARNING]** Low fluids—Ben needs water or a warm drink to offset the internal heat of holding charges."
            if player["health_status"] == "Deceased":
                narrative += "\n\n> **[DECEASED — GAME OVER]** Ben Hanson has fallen. Click **Undo** to rewind this turn or **Reset** to start a new playthrough."

            if audit.get("outfit") in player["wardrobe"]:
                player["current_outfit"] = audit["outfit"]

            if audit.get("arc_order") is not None:
                target_order = _safe_int(audit["arc_order"], player["current_arc_order"])
                for entry in state["lorebook"]:
                    if entry["arc_order"] == target_order:
                        player["current_arc_order"] = target_order
                        player["current_arc_name"] = entry["title"]
                        break

            if audit.get("hero_alias"):
                player["hero_alias"] = str(audit["hero_alias"])

            if isinstance(audit.get("relationship_updates"), dict):
                for npc, score in audit["relationship_updates"].items():
                    if isinstance(score, (int, float)):
                        state["relationships"][npc] = max(0, min(100, int(score)))
                    elif isinstance(score, dict) and "score" in score:
                        state["relationships"][npc] = max(0, min(100, _safe_int(score["score"], 50)))
                    else:
                        num = _safe_int(score, -1)
                        state["relationships"][npc] = max(0, min(100, num)) if num >= 0 else str(score)

            if audit.get("memory_note"):
                mem = state.setdefault("memory_log", [])
                mem.append(str(audit["memory_note"]))
                if len(mem) > 25:
                    oldest = mem[:10]
                    state["story_so_far"] = _compress_memory_log(
                        api_key, model_name, state.get("story_so_far", ""), oldest
                    )
                    state["memory_log"] = mem[10:]

            if audit.get("new_divergence"):
                state["canon_divergence_log"].append(audit["new_divergence"])

            if isinstance(audit.get("time_update"), dict):
                tu = audit["time_update"]
                m_val = tu.get("month", player["calendar"]["month"])
                if m_val in MONTHS:
                    player["calendar"]["month"] = m_val
                d_val = _safe_int(tu.get("day"), player["calendar"]["day"])
                player["calendar"]["day"] = max(1, min(MONTH_DAYS.get(player["calendar"]["month"], 30), d_val))
                player["calendar"]["time"] = str(tu.get("time", player["calendar"]["time"]))
                player["calendar"]["day_counter"] = max(1, _safe_int(tu.get("day_counter"), player["calendar"]["day_counter"]))
            elif elapsed_secs >= 60:
                _advance_calendar(player["calendar"], elapsed_secs // 60)

            if player["calendar"]["month"] == "June" and player["calendar"]["day"] >= 24 and player["age"] < 16:
                player["age"] = 16

            if isinstance(audit.get("active_scene_ledger"), dict):
                asl = audit["active_scene_ledger"]
                ledger = state.setdefault("active_scene_ledger", copy.deepcopy(DEFAULT_SCENE_LEDGER))
                ledger["location"] = str(asl.get("location") or player["scene_location"])
                ledger["exact_time"] = f"{player['calendar']['month']} {player['calendar']['day']} · {player['calendar']['time']}"
                ledger["outfit_worn"] = player["current_outfit"]
                if isinstance(asl.get("npcs_present"), list):
                    ledger["npcs_present"] = [str(x) for x in asl["npcs_present"]]
                if asl.get("immediate_threats_or_goals"):
                    ledger["immediate_threats_or_goals"] = str(asl["immediate_threats_or_goals"])

            cal = player["calendar"]
            energy_parts = []
            if eff_in > 0:
                energy_parts.append(f"In `+{eff_in:,} J`")
            if actual_out > 0:
                tag = " [Grounded]" if grounding_dump else (" [Loop]" if closed_loop else (" [Stage 4 Pulse]" if involuntary_pulse_triggered else ""))
                energy_parts.append(f"Out `-{actual_out:,} J`{tag}")
            energy_str = " · " + " / ".join(energy_parts) if energy_parts else ""
            hold_str = f" · Held `{format_duration(player['hold_seconds'])}/{format_duration(get_max_hold_seconds(player['sternal_pressure']))}`" if player["stored_joules"] > 0 else ""

            assistant_turns = sum(1 for m in st.session_state.messages if m["role"] == "assistant")
            quicksave_tag = " · `Auto Quick-Saved`" if (assistant_turns > 0 and assistant_turns % 10 == 0) else ""

            receipt = (
                f"\n\n---\n*`{cal['month']} {cal['day']} · {cal['time']} (Day {cal['day_counter']})` | "
                f"`{player['scene_location']}` | `{player['health_status']}` | Outfit: `{player['current_outfit']}`{energy_str} | "
                f"Core `{player['stored_joules']:,}/{cap_joules:,} J` (`{player['sternal_pressure']}%`){hold_str} · "
                f"Intake Strain `{player['thoracic_strain']}%` · Hydration `{player['hydration_electrolytes']}%`{quicksave_tag}*"
            )
            full_output = narrative + receipt
            st.markdown(full_output)
            st.session_state.messages.append({
                "role": "assistant",
                "content": full_output,
                "state_snapshot": _make_snapshot(state)
            })
            save_slot(slot_name, state, st.session_state.messages)
            if assistant_turns > 0 and assistant_turns % 10 == 0:
                save_quicksave(slot_name, state, st.session_state.messages)

st.set_page_config(page_title="MHA AI RPG — Ben Hanson", layout="wide")

if "active_slot" not in st.session_state:
    activate_slot("Slot 1")

state = st.session_state.game_state
player = state["player"]
player.setdefault("calendar", copy.deepcopy(DEFAULT_CALENDAR))

title_suffix = player["hero_alias"] if "Undecided" not in player["hero_alias"] else player["name"]
st.title(f"My Hero Academia RPG — {title_suffix}")

with st.sidebar:
    st.header("Save Slots & Setup")
    slot_names = list(SLOT_FILES.keys())
    selected_slot = st.selectbox(
        "Playthrough Slot",
        slot_names,
        index=slot_names.index(st.session_state.active_slot)
    )
    if selected_slot != st.session_state.active_slot:
        st.session_state.pending_slot = selected_slot

    if st.session_state.get("pending_slot"):
        target = st.session_state.pending_slot
        st.warning(f"Save progress in **{st.session_state.active_slot}** before switching to **{target}**?")
        c1, c2 = st.columns(2)
        with c1:
            if st.button("Save & Switch", use_container_width=True):
                save_slot(st.session_state.active_slot, state, st.session_state.messages)
                activate_slot(target)
                st.rerun()
        with c2:
            if st.button("Discard & Switch", use_container_width=True):
                snap = st.session_state.slot_snapshot
                save_slot(st.session_state.active_slot, snap["state"], snap["messages"])
                activate_slot(target)
                st.rerun()
        if st.button("Cancel Switch", use_container_width=True):
            st.session_state.pending_slot = None
            st.rerun()

    api_key = st.text_input("OpenRouter API Key", type="password")
    model_name = st.text_input("Model", value="anthropic/claude-sonnet-5.5")

    col_reset, col_upd, col_dl = st.columns(3)
    with col_reset:
        if st.button("Reset", use_container_width=True):
            reset_slot(st.session_state.active_slot)
            st.rerun()
    with col_upd:
        if st.button("Update", use_container_width=True):
            st.session_state.pending_update = True
    with col_dl:
        save_payload = json.dumps({"state": state, "messages": st.session_state.messages}, indent=2)
        st.download_button(
            "Save File",
            data=save_payload,
            file_name=SLOT_FILES[st.session_state.active_slot],
            mime="application/json",
            use_container_width=True
        )

    if os.path.exists(QUICKSAVE_FILES[st.session_state.active_slot]):
        if st.button("Load Quick-Save (Auto Every 10 Turns)", use_container_width=True):
            qs_state, qs_msgs = load_quicksave(st.session_state.active_slot)
            if qs_state and qs_msgs:
                push_undo(state, st.session_state.messages)
                st.session_state.game_state = qs_state
                st.session_state.messages = qs_msgs
                save_slot(st.session_state.active_slot, qs_state, qs_msgs)
                st.session_state.slot_snapshot = copy.deepcopy({"state": qs_state, "messages": qs_msgs})
                st.success(f"Restored {st.session_state.active_slot} from background Quick-Save!")
                st.rerun()

    if st.session_state.get("pending_update"):
        st.warning(f"Save current progress in **{st.session_state.active_slot}** and merge the latest `world_state.json` updates?")
        u1, u2 = st.columns(2)
        with u1:
            if st.button("Save & Update", use_container_width=True):
                sync_slot_with_template(st.session_state.active_slot, state, st.session_state.messages)
                st.success("Slot updated with latest code while keeping your progress!")
                st.rerun()
        with u2:
            if st.button("Cancel Update", use_container_width=True):
                st.session_state.pending_update = False
                st.rerun()

    uploaded_save = st.file_uploader("Restore Save (.json)", type=["json"])
    if uploaded_save is not None and uploaded_save.file_id != st.session_state.get("last_uploaded_id"):
        st.session_state.last_uploaded_id = uploaded_save.file_id
        try:
            restored = json.load(uploaded_save)
            if "state" in restored and "messages" in restored:
                st.session_state.game_state = restored["state"]
                st.session_state.messages = restored["messages"]
                save_slot(st.session_state.active_slot, restored["state"], restored["messages"])
                st.session_state.slot_snapshot = copy.deepcopy(restored)
                st.session_state.undo_history = []
                st.session_state.redo_history = []
                st.success(f"Loaded into {st.session_state.active_slot}!")
                st.rerun()
            else:
                st.error("Invalid save file format.")
        except Exception:
            st.error("Could not read save file.")

    st.divider()
    st.header("Character Sheet")
    cal = player["calendar"]
    st.write(f"**Date & Time:** {cal['month']} {cal['day']} · {cal['time']} (Day {cal['day_counter']})")
    st.write(f"**Location:** {player.get('scene_location', 'U.A. High — Main Gate (Written Exam Check-In)')}")

    status = player.get("health_status", "Healthy")
    if status in ("Severely Injured", "Hospitalized", "Deceased"):
        st.error(f"**Health Status:** {status}")
    elif status == "Minor Injuries":
        st.warning(f"**Health Status:** {status}")
    else:
        st.write(f"**Health Status:** {status}")

    if player.get("injuries"):
        st.write("**Active Injuries:** " + ", ".join(player["injuries"]))

    with st.expander("Adjust Date & Time"):
        new_month = st.selectbox("Month", MONTHS, index=MONTHS.index(cal["month"]) if cal["month"] in MONTHS else 1)
        col_d, col_dc = st.columns(2)
        with col_d:
            new_day = st.number_input("Day", min_value=1, max_value=31, value=int(cal["day"]))
        with col_dc:
            new_dc = st.number_input("Day Counter", min_value=1, value=int(cal["day_counter"]))
        new_time = st.text_input("Time", value=cal["time"])
        if st.button("Update Clock", use_container_width=True):
            cal["month"] = new_month
            cal["day"] = int(new_day)
            cal["day_counter"] = int(new_dc)
            cal["time"] = new_time
            save_slot(st.session_state.active_slot, state, st.session_state.messages)
            st.rerun()

    st.write(f"**Name:** {player['name']} (Age {player['age']} · Birthday: {player['birthday']})")
    st.write(f"**Hero Alias:** {player['hero_alias']}")
    st.write(f"**Middle School:** Aldera Junior High (Separate Class)")
    st.write(f"**Quirk:** {player['quirk']}")
    stored_j = player.get("stored_joules", 0)
    sense_range, efficiency, unlocked_moves, stage_label = get_faultline_progression(player)
    st.write(f"**Fixed Ceiling:** {FIXED_CAP_JOULES:,} J (3 MJ) · **Range:** {sense_range}")
    st.write(f"**Valve Efficiency:** {efficiency}")
    st.write(f"**Sternal Glow:** {stage_label}")
    if stored_j > 0:
        max_h = get_max_hold_seconds(player["sternal_pressure"])
        st.write(f"**Hold Timer:** {format_duration(player.get('hold_seconds', 0))} / {format_duration(max_h)} limit")
    st.caption("**Unlocked Moves:** " + ", ".join(unlocked_moves))

    st.progress(max(0, min(100, player["sternal_pressure"])) / 100, text=f"Sternal Core: {stored_j:,} / {FIXED_CAP_JOULES:,} J ({player['sternal_pressure']}%)")
    st.progress(max(0, min(100, player["thoracic_strain"])) / 100, text=f"Intake Strain (Clears on Vent): {player['thoracic_strain']}/100")
    st.progress(max(0, min(100, player["right_load"])) / 100, text=f"Last Right-Hand Intake: {player['right_load']}%")
    st.progress(max(0, min(100, player["left_load"])) / 100, text=f"Last Left-Hand Release: {player['left_load']}%")
    st.progress(max(0, min(100, player["hydration_electrolytes"])) / 100, text=f"Hydration: {player['hydration_electrolytes']}/100")
    st.caption("Refuel: Water & warm drinks (hot chocolate) to offset internal heat")

    current_thermal = player.get("ambient_thermal", "Mild / Room Temp (Idle)")
    selected_thermal = st.selectbox(
        "Ambient Thermal Differential",
        THERMAL_OPTIONS,
        index=THERMAL_OPTIONS.index(current_thermal) if current_thermal in THERMAL_OPTIONS else 2
    )
    if selected_thermal != player.get("ambient_thermal"):
        player["ambient_thermal"] = selected_thermal
        save_slot(st.session_state.active_slot, state, st.session_state.messages)

    arc_titles = [entry["title"] for entry in state["lorebook"]]
    arc_orders = [entry["arc_order"] for entry in state["lorebook"]]
    current_arc_idx = arc_orders.index(player["current_arc_order"]) if player["current_arc_order"] in arc_orders else 2
    selected_arc_title = st.selectbox("Current Arc", arc_titles, index=current_arc_idx)
    new_arc_order = arc_orders[arc_titles.index(selected_arc_title)]
    if new_arc_order != player["current_arc_order"]:
        player["current_arc_order"] = new_arc_order
        player["current_arc_name"] = selected_arc_title
        save_slot(st.session_state.active_slot, state, st.session_state.messages)

    outfit_options = list(player["wardrobe"].keys())
    selected_outfit = st.selectbox(
        "Current Outfit",
        outfit_options,
        index=outfit_options.index(player["current_outfit"])
    )
    if selected_outfit != player["current_outfit"]:
        player["current_outfit"] = selected_outfit
        save_slot(st.session_state.active_slot, state, st.session_state.messages)
    st.caption(player["wardrobe"][player["current_outfit"]])

    with st.expander("First-Year U.A. Schedule (Mon–Fri)"):
        sched = player.get("first_year_ua_schedule", DEFAULT_FIRST_YEAR_UA_SCHEDULE)
        st.caption(sched.get("description", ""))
        for day_name, blocks in sched.get("days", {}).items():
            st.markdown(f"**{day_name}**")
            for time_slot, detail in blocks.items():
                if isinstance(detail, dict):
                    st.write(f"- **{time_slot}:**")
                    for student_name, dept_detail in detail.items():
                        st.write(f"  - *{student_name}:* {dept_detail}")
                else:
                    st.write(f"- **{time_slot}:** {detail}")

    st.subheader("Relationships")
    if state["relationships"]:
        for npc, score in state["relationships"].items():
            if isinstance(score, int):
                st.write(f"- **{npc}:** {score}/100")
            else:
                st.write(f"- **{npc}:** {score}")
    else:
        st.caption("No relationships formed yet.")

    if player.get("exam_losses_log"):
        with st.expander("Failed Exams & Losses"):
            for loss in player["exam_losses_log"]:
                st.write(f"- {loss}")

    with st.expander("Scene Memory & Story So Far"):
        if state.get("story_so_far"):
            st.markdown("**Story So Far:**")
            st.caption(state["story_so_far"])
        if state.get("memory_log"):
            st.markdown("**Recent Memories:**")
            for m in state["memory_log"]:
                st.write(f"- {m}")
        elif not state.get("story_so_far"):
            st.caption("No long-term memories recorded yet.")

    st.subheader("Canon Divergences")
    if state["canon_divergence_log"]:
        for item in state["canon_divergence_log"]:
            st.write(f"- {item}")
    else:
        st.caption("No canon changes recorded yet.")

for i, msg in enumerate(st.session_state.messages):
    with st.chat_message(msg["role"]):
        if st.session_state.editing_idx == i:
            edited_text = st.text_area("Edit your message:", value=msg["content"], key=f"textarea_{i}")
            col1, col2 = st.columns([1, 5])
            with col1:
                if st.button("Save & Regenerate", key=f"save_{i}"):
                    push_undo(state, st.session_state.messages)
                    st.session_state.messages[i]["content"] = edited_text
                    st.session_state.messages = st.session_state.messages[: i + 1]
                    save_slot(st.session_state.active_slot, state, st.session_state.messages)
                    st.session_state.editing_idx = None
                    st.session_state.pending_generation = True
                    st.rerun()
            with col2:
                if st.button("Cancel", key=f"cancel_{i}"):
                    st.session_state.editing_idx = None
                    st.rerun()
        else:
            st.markdown(msg["content"])
            if msg["role"] == "user":
                if st.button("Edit", key=f"edit_{i}"):
                    st.session_state.editing_idx = i
                    st.rerun()
            elif i == len(st.session_state.messages) - 1:
                c_play, c_cont, c_reg, c_undo, c_redo = st.columns(5)
                if player.get("health_status") != "Deceased":
                    with c_play:
                        if st.button("Play for Me", key="play_me_last", use_container_width=True):
                            push_undo(state, st.session_state.messages)
                            st.session_state.pending_play_for_me = True
                            st.rerun()
                    with c_cont:
                        if st.button("Continue", key="cont_last", use_container_width=True):
                            push_undo(state, st.session_state.messages)
                            st.session_state.pending_continue = True
                            st.rerun()
                if i > 0:
                    with c_reg:
                        if st.button("Regenerate", key="regen_last", use_container_width=True):
                            push_undo(state, st.session_state.messages)
                            st.session_state.messages.pop()
                            save_slot(st.session_state.active_slot, state, st.session_state.messages)
                            st.session_state.pending_generation = True
                            st.rerun()
                if st.session_state.get("undo_history"):
                    with c_undo:
                        if st.button("Undo", key="undo_last", use_container_width=True):
                            redo_list = st.session_state.setdefault("redo_history", [])
                            redo_list.append(copy.deepcopy({"state": state, "messages": st.session_state.messages}))
                            prev = st.session_state.undo_history.pop()
                            st.session_state.game_state = prev["state"]
                            st.session_state.messages = prev["messages"]
                            save_slot(st.session_state.active_slot, prev["state"], prev["messages"])
                            st.rerun()
                if st.session_state.get("redo_history"):
                    with c_redo:
                        if st.button("Redo", key="redo_last", use_container_width=True):
                            undo_list = st.session_state.setdefault("undo_history", [])
                            undo_list.append(copy.deepcopy({"state": state, "messages": st.session_state.messages}))
                            nxt = st.session_state.redo_history.pop()
                            st.session_state.game_state = nxt["state"]
                            st.session_state.messages = nxt["messages"]
                            save_slot(st.session_state.active_slot, nxt["state"], nxt["messages"])
                            st.rerun()
            else:
                if st.button("Rewind to Here", key=f"rewind_{i}"):
                    push_undo(state, st.session_state.messages)
                    snap = msg.get("state_snapshot")
                    restored_state = _restore_from_snapshot(snap, state["lorebook"]) if snap else copy.deepcopy(state)
                    st.session_state.game_state = restored_state
                    st.session_state.messages = copy.deepcopy(st.session_state.messages[: i + 1])
                    st.session_state.editing_idx = None
                    save_slot(st.session_state.active_slot, restored_state, st.session_state.messages)
                    st.rerun()

if st.session_state.pending_generation:
    st.session_state.pending_generation = False
    if not api_key:
        st.warning("Please enter your OpenRouter API key in the sidebar first.")
    else:
        generate_reply(api_key, model_name, st.session_state.active_slot, state)
        st.rerun()

if st.session_state.get("pending_continue"):
    st.session_state.pending_continue = False
    if not api_key:
        st.warning("Please enter your OpenRouter API key in the sidebar first.")
    else:
        generate_reply(api_key, model_name, st.session_state.active_slot, state, continue_scene=True)
        st.rerun()

if st.session_state.get("pending_play_for_me"):
    st.session_state.pending_play_for_me = False
    if not api_key:
        st.warning("Please enter your OpenRouter API key in the sidebar first.")
    else:
        ben_action = generate_ben_action(api_key, model_name, state)
        if ben_action:
            st.session_state.messages.append({"role": "user", "content": ben_action})
            save_slot(st.session_state.active_slot, state, st.session_state.messages)
            with st.chat_message("user"):
                st.markdown(ben_action)
            generate_reply(api_key, model_name, st.session_state.active_slot, state)
        st.rerun()

if player.get("health_status") == "Deceased":
    st.error("Ben is **Deceased**. Use **Undo** above or **Reset** in the sidebar to continue.")
    st.stop()

if submission := st.chat_input("Type or tap the mic to speak Ben's action...", accept_audio=True):
    if not api_key:
        st.warning("Please enter your OpenRouter API key in the sidebar first.")
        st.stop()

    prompt = (submission.text or "").strip()
    if submission.audio:
        with st.spinner("Transcribing voice..."):
            spoken = transcribe_audio(submission.audio)
        if spoken:
            prompt = f"{prompt} {spoken}".strip() if prompt else spoken

    if prompt:
        push_undo(state, st.session_state.messages)
        st.session_state.messages.append({"role": "user", "content": prompt})
        save_slot(st.session_state.active_slot, state, st.session_state.messages)
        with st.chat_message("user"):
            st.markdown(prompt)

        generate_reply(api_key, model_name, st.session_state.active_slot, state)
        st.rerun()