943426import copy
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

st.set_page_config(page_title="MHA AI RPG — Ben Hanson (Sanctus)", layout="wide")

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
DEFAULT_GAME_STATE = {
    "current_arc_order": 1,
    "current_arc_name": "UA Entrance Exam Arc (February)",
    "enrollment_status": "APPLICANT"
}
DEFAULT_ARC_METRICS = {
    "villain_points": 0,
    "rescue_points": 0,
    "stamina_status": "100% (Fresh)",
    "notable_plays": []
}
DEFAULT_SCENE_LEDGER = {
    "location": "U.A. High — Main Gate (Written Exam Check-In)",
    "exact_time": "February 26 · 08:30",
    "outfit_worn": "middle_school_uniform",
    "npcs_present": ["U.A. exam proctors at check-in", "Arriving middle school examinees"],
    "immediate_threats_or_goals": "Check in for the 09:00-10:30 written exam first, then head to the Main Auditorium at 10:45 for Present Mic's practical exam briefing."
}

ENROLLMENT_STATUSES = [
    "APPLICANT",
    "INTEGRATION_HERO",
    "GENERAL_STUDIES_FALLBACK",
    "REJECTED_ALT_SCHOOL"
]

SENSORY_MODE_OPTIONS = [
    "Breathing Mode (50–100m Passive)",
    "Spotlight Mode (10–20m Selective Focus)",
    "Threading (Awakened)"
]

SENSORY_ENVIRONMENT_OPTIONS = [
    "Quiet / Low Glare",
    "Mild / Normal",
    "Busy / Moderate Noise",
    "Loud / High Glare",
    "Overwhelming Sensory Chaos"
]

DEFAULT_FIRST_YEAR_UA_SCHEDULE = {
    "description": "Ben's First-Year U.A. Integration Track Monday-Friday Baseline Schedule (applies on normal school days once enrolled, unless overridden by a specific story arc event such as USJ or the Sports Festival).",
    "daily_homeroom": {
        "morning": "08:25 - 08:40: Morning Homeroom (Hound Dog)",
        "lunch": "12:35 - 13:25: Lunch Break (Lunch Rush Cafeteria — Lunch Rush)",
        "dismissal": "15:20 - 15:40: Afternoon Dismissal (Hound Dog)"
    },
    "days": {
        "Monday": {
            "08:25 - 08:40": "Morning Homeroom (Hound Dog)",
            "08:45 - 09:35 (Period 1)": "Intensive Japanese I — Kanji Literacy & Formal Vocabulary (Hound Dog & U.A. Language Faculty)",
            "09:45 - 10:35 (Period 2)": "Mathematics — Algebra & Applied Geometry (Ectoplasm)",
            "10:45 - 11:35 (Period 3)": "Japanese Culture & Assimilation — Public Conduct, Transit & Community Protocols (Hound Dog)",
            "11:45 - 12:35 (Period 4)": "Literature & Composition — Foundational Reading & Kanji Practice (U.A. Literature Faculty)",
            "12:35 - 13:25": "Lunch Break (Lunch Rush Cafeteria — Lunch Rush)",
            "13:25 - 15:15 (Periods 5 & 6 — Department Split)": {
                "Ben": "Hero Basic Training — Quirk Conditioning & Sensory Control (Hound Dog)",
                "Liam": "Support Studio — Tooling & Calibration (Power Loader)",
                "Hana": "General Studies — Humanities & Civics (General Studies Faculty)"
            },
            "15:20 - 15:40": "Afternoon Dismissal (Hound Dog)"
        },
        "Tuesday": {
            "08:25 - 08:40": "Morning Homeroom (Hound Dog)",
            "08:45 - 09:35 (Period 1)": "Japanese Culture & Assimilation — Social Etiquette, Civic Norms & Daily Customs (Midnight)",
            "09:45 - 10:35 (Period 2)": "Hero Ethics & Law — Domestic Quirk Statutes & Public Liability (Midnight & Hound Dog)",
            "10:45 - 11:35 (Period 3)": "Mathematics — Functions & Statistical Reasoning (Ectoplasm)",
            "11:45 - 12:35 (Period 4)": "Science — Biology & Human Physiology (Recovery Girl — Guest / U.A. Science Faculty)",
            "12:35 - 13:25": "Lunch Break (Lunch Rush Cafeteria — Lunch Rush)",
            "13:25 - 15:15 (Periods 5 & 6 — Department Split)": {
                "Ben": "Rescue & Structural Simulation — Ground Beta (Thirteen & Hound Dog)",
                "Liam": "Support Studio — Materials & Stress Testing (Power Loader)",
                "Hana": "General Studies — Public Communications (General Studies Faculty)"
            },
            "15:20 - 15:40": "Afternoon Dismissal (Hound Dog)"
        },
        "Wednesday": {
            "08:25 - 08:40": "Morning Homeroom (Hound Dog)",
            "08:45 - 09:35 (Period 1)": "Intensive Japanese II — Hero Incident Report Writing & Formal Speech (Hound Dog)",
            "09:45 - 10:35 (Period 2)": "Science — Physics & Thermodynamics (U.A. Science Faculty)",
            "10:45 - 11:35 (Period 3)": "English — Advanced Reading & Comparative Translation (Present Mic)",
            "11:45 - 12:35 (Period 4)": "Mathematics — Problem Solving & Applied Mechanics (Ectoplasm)",
            "12:35 - 13:25": "Lunch Break (Lunch Rush Cafeteria — Lunch Rush)",
            "13:25 - 15:15 (Periods 5 & 6 — Department Split)": {
                "Ben": "Close-Quarters Combat & Footwork Drills (Snipe & Hound Dog)",
                "Liam": "Support Studio — Gear Maintenance & Fabrication (Power Loader)",
                "Hana": "General Studies — Logistics & Administration (General Studies Faculty)"
            },
            "15:20 - 15:40": "Afternoon Dismissal (Hound Dog)"
        },
        "Thursday": {
            "08:25 - 08:40": "Morning Homeroom (Hound Dog)",
            "08:45 - 09:35 (Period 1)": "Japanese History & Geography — Modern Era, Regional Prefectures & Hero Society (U.A. Humanities Faculty)",
            "09:45 - 10:35 (Period 2)": "Hero Ethics & Law — International Quirk Treaties & Cross-Border Licensing (Hound Dog & Principal Nezu — Guest Lecture)",
            "10:45 - 11:35 (Period 3)": "Science — Chemistry & Material Conduction Labs (U.A. Science Faculty)",
            "11:45 - 12:35 (Period 4)": "English — Technical Writing & Cross-Cultural Communication (Present Mic)",
            "12:35 - 13:25": "Lunch Break (Lunch Rush Cafeteria — Lunch Rush)",
            "13:25 - 15:15 (Periods 5 & 6 — Department Split)": {
                "Ben": "Hero Basic Training — Situational & Tactical Drills (Cementoss & Hound Dog)",
                "Liam": "Support Studio — Prototype Assembly (Power Loader)",
                "Hana": "General Studies — Multilingual Liaison Studies (Present Mic / General Studies)"
            },
            "15:20 - 15:40": "Afternoon Dismissal (Hound Dog)"
        },
        "Friday": {
            "08:25 - 08:40": "Morning Homeroom (Hound Dog)",
            "08:45 - 09:35 (Period 1)": "Intensive Japanese III — Listening Comprehension, Dialects & Applied Reading (U.A. Language Faculty)",
            "09:45 - 10:35 (Period 2)": "Literature & Composition — Modern Japanese Texts & Analytical Writing (U.A. Literature Faculty)",
            "10:45 - 11:35 (Period 3)": "Japanese Culture & Assimilation — Disaster Readiness & Civil Emergency Etiquette (Thirteen)",
            "11:45 - 12:35 (Period 4)": "Integration Guidance & Review — Weekly Academic & Cultural Check-In (Hound Dog)",
            "12:35 - 13:25": "Lunch Break (Lunch Rush Cafeteria — Lunch Rush)",
            "13:25 - 15:15 (Periods 5 & 6 — Department Split)": {
                "Ben": "Field Assessment & Endurance Conditioning (Hound Dog)",
                "Liam": "Support Studio — Weekly Equipment Inspection (Power Loader)",
                "Hana": "General Studies — Current Events & Debate (General Studies Faculty)"
            },
            "15:20 - 15:40": "Afternoon Dismissal (Hound Dog)"
        }
    }
}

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


def get_active_arc(world_data: dict, current_arc_order: int) -> dict | None:
    for arc in world_data.get("lorebook", []):
        if arc.get("arc_order") == current_arc_order:
            return arc
    return None


def resolve_action_roll(
    base_chance: int = 55,
    tactical_bonus: int = 0,
    strain_penalty: int = 0,
    tier_modifier: int = 0,
    is_apex_opponent: bool = False
) -> dict:
    """
    Roll-under D100 resolver with hard power-scaling caps.
    - Peer / Bot: tier_modifier = 0
    - U.A. Teacher / Elite Villain: tier_modifier = -30
    - Apex (All Might, AFO, USJ Nomu, High-End): is_apex_opponent = True (0% KO chance)
    """
    roll = random.randint(1, 100)

    if is_apex_opponent:
        if roll >= 85:
            outcome = "SURVIVAL_CRITICAL (Evaded direct hit / bought crucial seconds, zero damage dealt)"
        elif roll >= 40:
            outcome = "GLANCING_SURVIVAL (Forced back, heavy stamina/strain cost, barely stayed standing)"
        else:
            outcome = "OVERWHELMED (Blown back or incapacitated; must retreat or rely on outside intervention)"
        return {"roll": roll, "target": "APEX_LOCKED", "outcome": outcome}

    target = max(5, min(95, base_chance + tactical_bonus - strain_penalty + tier_modifier))

    if roll <= target - 25:
        outcome = "DECISIVE_SUCCESS (Clean finish, ring-out, or full objective completion)"
    elif roll <= target:
        outcome = "PARTIAL_SUCCESS (Landed the hit or created an opening, but opponent is still standing / took recoil)"
    elif roll <= target + 20:
        outcome = "CONTESTED_FAIL (Blocked, dodged, or traded blow; stamina drains)"
    else:
        outcome = "CRITICAL_SETBACK (Countered hard, Quirk strain spikes, or lost positional advantage)"

    return {"roll": roll, "target": target, "outcome": outcome}


def _make_snapshot(state):
    return copy.deepcopy({k: v for k, v in state.items() if k != "lorebook"})


def _restore_from_snapshot(snap, current_lorebook):
    restored = copy.deepcopy(snap)
    restored["lorebook"] = copy.deepcopy(current_lorebook)
    return restored


def _ensure_state_defaults(state):
    p = state.setdefault("player", {})
    p.setdefault("age", 15)
    p.setdefault("hero_alias", "Undecided (chosen alongside Class 1-A during the Hero Name Presentation following the U.A. Sports Festival)")
    p.setdefault("planned_hero_alias", "Sanctus")
    p.setdefault("middle_school", "Aldera Junior High (transferred for 3rd year; separate class from Bakugo and Midoriya)")
    p.setdefault("first_year_ua_schedule", copy.deepcopy(DEFAULT_FIRST_YEAR_UA_SCHEDULE))
    p.setdefault("quirk_stage", "Pre-Awakening (Bio-Field)")
    p.setdefault("sensory_mode", SENSORY_MODE_OPTIONS[0])
    p.setdefault("sensory_strain", 0)
    p.setdefault("stamina", 100)
    p.setdefault("environment_noise_glare", SENSORY_ENVIRONMENT_OPTIONS[1])
    p.setdefault("wearing_lenses", True)
    p.setdefault("quirk_awakened", False)
    p.setdefault("scene_location", "U.A. High — Main Gate (Written Exam Check-In)")
    p.setdefault("health_status", "Healthy")
    p.setdefault("injuries", [])
    p.setdefault("exam_losses_log", [])
    p.setdefault("current_outfit", "middle_school_uniform")
    p.setdefault("current_arc_order", 1)
    p.setdefault("current_arc_name", "UA Entrance Exam Arc (February)")
    p.setdefault("calendar", copy.deepcopy(DEFAULT_CALENDAR))

    gs = state.setdefault("game_state", copy.deepcopy(DEFAULT_GAME_STATE))
    gs.setdefault("current_arc_order", p.get("current_arc_order", 1))
    gs.setdefault("current_arc_name", p.get("current_arc_name", "UA Entrance Exam Arc (February)"))
    if gs.get("enrollment_status") not in ENROLLMENT_STATUSES:
        gs["enrollment_status"] = "APPLICANT"

    p["current_arc_order"] = gs["current_arc_order"]
    p["current_arc_name"] = gs["current_arc_name"]

    am = state.setdefault("arc_metrics", copy.deepcopy(DEFAULT_ARC_METRICS))
    am.setdefault("villain_points", 0)
    am.setdefault("rescue_points", 0)
    am.setdefault("stamina_status", f"{p.get('stamina', 100)}% (Fresh)")
    am.setdefault("notable_plays", [])

    state.setdefault("relationships", {})
    state.setdefault("memory_log", [])
    state.setdefault("story_so_far", "")
    state.setdefault("active_scene_ledger", copy.deepcopy(DEFAULT_SCENE_LEDGER))
    state.setdefault("canon_divergence_log", [])
    return state


def load_template():
    with open(TEMPLATE_FILE, "r", encoding="utf-8") as f:
        state = json.load(f)
    state["game_state"] = copy.deepcopy(DEFAULT_GAME_STATE)
    state["arc_metrics"] = copy.deepcopy(DEFAULT_ARC_METRICS)
    state["relationships"] = {}
    state["memory_log"] = []
    state["story_so_far"] = ""
    state["active_scene_ledger"] = copy.deepcopy(DEFAULT_SCENE_LEDGER)
    state["canon_divergence_log"] = []
    p = state["player"]
    p["age"] = 15
    p["hero_alias"] = "Undecided (chosen alongside Class 1-A during the Hero Name Presentation following the U.A. Sports Festival)"
    p["planned_hero_alias"] = "Sanctus"
    p["quirk_stage"] = "Pre-Awakening (Bio-Field)"
    p["sensory_mode"] = SENSORY_MODE_OPTIONS[0]
    p["sensory_strain"] = 0
    p["stamina"] = 100
    p["environment_noise_glare"] = SENSORY_ENVIRONMENT_OPTIONS[1]
    p["wearing_lenses"] = True
    p["quirk_awakened"] = False
    p["scene_location"] = "U.A. High — Main Gate (Written Exam Check-In)"
    p["health_status"] = "Healthy"
    p["injuries"] = []
    p["exam_losses_log"] = []
    p["current_outfit"] = "middle_school_uniform"
    p["current_arc_order"] = 1
    p["current_arc_name"] = "UA Entrance Exam Arc (February)"
    p["calendar"] = copy.deepcopy(DEFAULT_CALENDAR)
    return _ensure_state_defaults(state)


def opening_message(state):
    player = state["player"]
    cal = player.get("calendar", DEFAULT_CALENDAR)
    return {
        "role": "assistant",
        "content": (
            f"**{cal['month']} {cal['day']} · {cal['time']} (Day {cal['day_counter']})** — "
            f"Welcome to **{player['current_arc_name']}**, {player['nickname']}. "
            "You arrive at U.A. High's towering main gates in your black Aldera middle school uniform and `-1.0` prescription lenses, "
            "the cool February air leaving your hands and feet slightly chilly as examinees file past toward check-in. "
            "Your Bio-Field hums quietly in passive Breathing Mode, registering the scattered static and steady movement of the crowd around you. "
            "The **written exam runs from 09:00 to 10:30** first, followed by **Present Mic's auditorium briefing at 10:45** before the practical test. "
            "What do you do?"
        ),
        "state_snapshot": _make_snapshot(state)
    }


def load_slot(slot_name):
    path = SLOT_FILES[slot_name]
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if "state" in data and "messages" in data:
            return _ensure_state_defaults(data["state"]), data["messages"]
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
            return _ensure_state_defaults(data["state"]), data["messages"]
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
    st.session_state.pending_roll_directive = None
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
    st.session_state.pending_roll_directive = None
    st.session_state.undo_history = []
    st.session_state.redo_history = []


def sync_slot_with_template(slot_name, current_state, messages):
    fresh = load_template()
    p_fresh = fresh["player"]
    p_cur = current_state.get("player", {})

    progress_keys = [
        "age", "hero_alias", "quirk_stage", "sensory_mode", "sensory_strain",
        "stamina", "environment_noise_glare", "wearing_lenses", "quirk_awakened",
        "scene_location", "health_status", "injuries", "exam_losses_log",
        "current_outfit", "current_arc_order", "current_arc_name", "calendar"
    ]
    for key in progress_keys:
        if key in p_cur:
            p_fresh[key] = copy.deepcopy(p_cur[key])

    if p_fresh["current_outfit"] not in p_fresh["wardrobe"]:
        p_fresh["current_outfit"] = "middle_school_uniform"

    if "game_state" in current_state:
        fresh["game_state"] = copy.deepcopy(current_state["game_state"])
    else:
        fresh["game_state"]["current_arc_order"] = p_fresh["current_arc_order"]
        fresh["game_state"]["current_arc_name"] = p_fresh["current_arc_name"]

    if "arc_metrics" in current_state:
        fresh["arc_metrics"] = copy.deepcopy(current_state["arc_metrics"])

    fresh["relationships"] = copy.deepcopy(current_state.get("relationships", {}))
    fresh["memory_log"] = copy.deepcopy(current_state.get("memory_log", []))
    fresh["story_so_far"] = current_state.get("story_so_far", "")
    fresh["active_scene_ledger"] = copy.deepcopy(current_state.get("active_scene_ledger", DEFAULT_SCENE_LEDGER))
    fresh["canon_divergence_log"] = copy.deepcopy(current_state.get("canon_divergence_log", []))

    fresh = _ensure_state_defaults(fresh)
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


def get_biofield_progression(player):
    awakened = player.get("quirk_awakened", False)
    if awakened:
        player["quirk_stage"] = "Awakened (Threading)"
        capabilities = [
            "50–100m Passive Perimeter (Breathing Mode)",
            "10–20m Insulated Sensory Filtration (Zero Headaches)",
            "Selective Target Locking",
            "Bio-Electrical Arc-Step (Burst Vector Launch)"
        ]
        drawback_note = "Sensory noise/glare filtered cleanly inside 10–20m; heavy Arc-Step bursts still tax physical stamina."
    else:
        player["quirk_stage"] = "Pre-Awakening (Bio-Field)"
        capabilities = [
            "50–100m Passive Perimeter (Breathing Mode)",
            "10–20m Selective Focus (Spotlight Mode — bypasses -1.0 blur)",
            "Involuntary Static Micro-Pulse (Danger Pre-Load)"
        ]
        drawback_note = "Unshielded receiver under high noise/glare causes cranial pressure headaches (eyes/temples) and chest/heart tightness."
    return player["quirk_stage"], capabilities, drawback_note


def _filter_lore_for_turn(state):
    cur_order = state["game_state"].get("current_arc_order", 1)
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
    gs = state["game_state"]
    metrics = state["arc_metrics"]
    ledger = state.get("active_scene_ledger", DEFAULT_SCENE_LEDGER)
    cal = player.get("calendar", DEFAULT_CALENDAR)
    arc = get_active_arc(state, gs.get("current_arc_order", 1)) or {}

    quirk_stage, capabilities, drawback_note = get_biofield_progression(player)
    strain = player.get("sensory_strain", 0)
    stamina = player.get("stamina", 100)
    lenses_str = "Wearing -1.0 lenses" if player.get("wearing_lenses", True) else "NO lenses (slight distance blur beyond 10–20m unless using Spotlight Mode)"
    injuries = ", ".join(player.get("injuries", [])) or "None"
    npcs = ", ".join(str(x) for x in ledger.get("npcs_present", [])) or "None listed"

    status = gs.get("enrollment_status", "APPLICANT")
    status_override = ""
    if status == "GENERAL_STUDIES_FALLBACK":
        status_override = (
            "\n- CRITICAL ENROLLMENT OVERRIDE: Ben FAILED to qualify for the Integration Hero Course and is enrolled in U.A. General Studies (Class 1-C/1-D). "
            "He does NOT attend USJ, Battle Trials, or Hero Basic Training. Canon Class 1-A events happen without him until he earns a transfer (such as at the Sports Festival)."
        )
    elif status == "REJECTED_ALT_SCHOOL":
        status_override = (
            "\n- CRITICAL ENROLLMENT OVERRIDE: Ben FAILED the U.A. Entrance Exam and was rejected. He attends a standard/alternative high school and is NOT a U.A. student. "
            "All U.A. arcs happen on the news or via public events unless Ben's path crosses them organically."
        )

    exam_lock = (
        "\n- Entrance Exam Schedule & Lock: Written Exam (09:00–10:30) MUST happen FIRST, followed by Present Mic's Main Auditorium briefing (10:45), and then the Practical Exam (11:30). For the practical exam, Ben is assigned to Battle Center C with original examinees ONLY — NEVER Battle Center A or B, and NEVER with Midoriya (Deku), Bakugo, Uraraka, or Iida."
        if gs.get("current_arc_order", 1) == 1 else ""
    )
    school_schedule_note = (
        "\n- First-Year U.A. Baseline Schedule (Mon–Fri): Follow `first_year_ua_schedule` in `PLAYER PROFILE & STATE` for normal school days (08:25–08:40 Morning Homeroom with Hound Dog, Periods 1–4 shared academics, 12:35–13:25 Lunch Break at Lunch Rush Cafeteria, 13:25–15:15 Periods 5 & 6 Department Split [Ben: Hero Course/Ground Beta; Liam: Support Studio w/ Power Loader; Hana: General Studies], 15:20–15:40 Dismissal with Hound Dog) unless a specific canon arc event overrides that day."
        if gs.get("current_arc_order", 1) >= 2 else ""
    )

    return (
        f"[LIVE CONSTRAINTS — OBEY STRICTLY]\n"
        f"- Enrollment Status: {status}{status_override}\n"
        f"- Active Arc: [{arc.get('arc_order', gs.get('current_arc_order', 1))}] {arc.get('title', gs.get('current_arc_name', ''))} | Track Mode: {arc.get('track_mode', 'SEPARATE')}\n"
        f"- Off-Screen Canon (WITHOUT Ben): {arc.get('offscreen_canon', 'N/A')}\n"
        f"- Ben's Integration Track (WITH Ben): {arc.get('ben_integration', 'N/A')}\n"
        f"- Canon & Outcome Rules: {arc.get('divergence_boundaries', 'N/A')}\n"
        f"- Clock & Place: {cal['month']} {cal['day']} · {cal['time']} (Day {cal['day_counter']}) | {player.get('scene_location', ledger.get('location'))} | Outfit: {player.get('current_outfit')}\n"
        f"- Physical State: Health={player.get('health_status')} | Injuries={injuries} | Stamina={stamina}% ({metrics.get('stamina_status', 'Fresh')}) | {lenses_str}\n"
        f"- Quirk State: {quirk_stage} | Mode={player.get('sensory_mode')} | Environment={player.get('environment_noise_glare')} | Sensory Strain={strain}%\n"
        f"- Active Bio-Field Capabilities: {', '.join(capabilities)} ({drawback_note})\n"
        f"- Arc Metrics: Villain Points={metrics.get('villain_points', 0)} | Rescue Points={metrics.get('rescue_points', 0)}\n"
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
    gs = state["game_state"]
    metrics = state["arc_metrics"]
    auditor_prompt = f"""
You are the strict State Accountant for a My Hero Academia RPG.
Read the PREVIOUS STATE, the PLAYER ACTION, and the NEW SCENE NARRATIVE that just happened, and output ONLY a valid JSON object representing the exact state updates. Do NOT include narrative prose or markdown outside the JSON.

PREVIOUS GAME STATE: {json.dumps(gs)}
PREVIOUS ARC METRICS: {json.dumps(metrics)}
PREVIOUS PLAYER STATE: {json.dumps(player)}
PREVIOUS ACTIVE SCENE LEDGER: {json.dumps(state.get('active_scene_ledger', DEFAULT_SCENE_LEDGER))}
PREVIOUS RELATIONSHIPS: {json.dumps(state['relationships'])}
ARC INDEX: {json.dumps(arc_index)}
VALID OUTFITS: {json.dumps(list(player['wardrobe'].keys()))}
VALID SENSORY MODES: {json.dumps(SENSORY_MODE_OPTIONS)}
VALID ENVIRONMENTS: {json.dumps(SENSORY_ENVIRONMENT_OPTIONS)}
VALID ENROLLMENT STATUSES: {json.dumps(ENROLLMENT_STATUSES)}

RULES:
- `sensory_mode`: Must match one of VALID SENSORY MODES (`Breathing Mode (50–100m Passive)` for normal ambient awareness, `Spotlight Mode (10–20m Selective Focus)` when locking sharp focus, `Threading (Awakened)` only if `quirk_awakened` is true).
- `environment_noise_glare`: Must match one of VALID ENVIRONMENTS based on the current scene's noise and glare.
- `sensory_strain_change`: Integer delta (-100 to +100). Pre-awakening, using Spotlight Mode or filtering loud/bright chaos increases cranial pressure & chest tightness (+5 to +25); resting/quiet drops it (-10 to -30). If `quirk_awakened` is true, sensory cross-talk inside 10–20m is filtered cleanly (no headache strain).
- `stamina_change`: Integer delta (-100 to +100) for physical exertion (-5 to -25) or rest/recovery (+10 to +40).
- `stamina_status`: Short label summarizing current stamina/condition (e.g., "100% (Fresh)", "75% (Winded)", "40% (Cranial Pressure)").
- `villain_points_delta` & `rescue_points_delta`: Integer points earned in this scene during practical exams/evaluations (0 if none).
- `notable_play`: Short 1-line summary if Ben pulled off a notable tactical play in this scene (else null).
- `enrollment_status`: Update ONLY if an official U.A. admission/transfer decision occurred in this scene (`INTEGRATION_HERO`, `GENERAL_STUDIES_FALLBACK`, or `REJECTED_ALT_SCHOOL`), otherwise keep current status.
- `seconds_elapsed`: Exact seconds passed during this scene (e.g., 10-30 for a quick combat exchange, 300 for 5 minutes, 3600 for 1 hour, 5400 for the 90-minute written exam). Set `time_update` ONLY for multi-day/timeskip jumps.
- `time_update` & `arc_order` (CRITICAL FOR GAP-FILLING & ARC TRANSITIONS):
  - Whenever the narrative skips to a new day, week, or scheduled event (e.g., Acceptance Letter day, Apr 6 First Day of School, Apr 10 Battle Trial, Apr 17 USJ, May 13 Sports Festival, May 19–25 Internships, Jun 29–Jul 1 Final Exams, Aug 1–7 Forest Camp, Sep 10–14 Provisional License, etc.), ALWAYS set `time_update` with the exact new `month`, `day`, `time`, and incremented `day_counter`.
  - Advance `arc_order` to the matching `arc_order` in `ARC INDEX` as soon as the current arc finishes and the narrative enters the next arc's event or preparation window. Keep `arc_order` on the current arc during normal in-between school/training days until the next arc begins.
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
  "arc_order": {gs['current_arc_order']},
  "enrollment_status": "{gs['enrollment_status']}",
  "outfit": "{player['current_outfit']}",
  "sensory_mode": "{player.get('sensory_mode', SENSORY_MODE_OPTIONS[0])}",
  "environment_noise_glare": "{player.get('environment_noise_glare', SENSORY_ENVIRONMENT_OPTIONS[1])}",
  "wearing_lenses": {str(player.get('wearing_lenses', True)).lower()},
  "sensory_strain_change": 0,
  "stamina_change": 0,
  "stamina_status": "{metrics.get('stamina_status', '100% (Fresh)')}",
  "villain_points_delta": 0,
  "rescue_points_delta": 0,
  "notable_play": null,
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
- Match Ben's exact personality & mannerisms: Melancholic-Phlegmatic, reserved, analytical, principled, slow-burn introvert; soft-spoken by choice (never yells or swears); single-thread focus (goes quiet when working or fighting); slouched/reclined comfortably when off-duty, with restless knee-bouncing and constant micro-shifting if forced to sit stiffly upright without a task; slightly cool hands/feet.
- Humor style: Original deadpan, absurdist literalism, and long-con running jokes with a straight face—NO pop-culture references, NO swearing, NO loud volume; smiles quietly at his own jokes when comfortable around friends.
- Match Ben's Relationship-Scale Demeanor toward whoever is in the scene:
  - 0–20: Cold & strictly civil—zero warmth, fake laughs, or small talk; dry, effortless jab in a light tone if provoked.
  - 21–50 (and newly met strangers): Respectfully civil & guarded—polite, occasional dry one-liner or flat 'Nope', not personally open.
  - 51–80: Warm & observant—smiles at his own jokes, teases lightly, wraps advice in humor, still not 100% open on deep personal topics unless serious.
  - 81–100: Completely open & lively—full deadpan trickster mode, long-con jokes, effortless banter, and earnest depth when it counts.
- Respect his Bio-Field sensory limits (50–100m Breathing Mode, 10–20m Spotlight Mode bypassing his -1.0 visual blur, cranial pressure headaches & chest tightness under loud/bright cross-talk pre-awakening; or Threading + Bio-Electrical Arc-Step if awakened). Zero future knowledge. Do NOT write NPC reactions or narrate the outcome—only what Ben says or does right now.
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
    gs = state["game_state"]
    metrics = state["arc_metrics"]
    convo = [clean_message_for_llm(m) for m in st.session_state.messages[-14:]]

    roll_directive = st.session_state.get("pending_roll_directive")
    if roll_directive:
        st.session_state.pending_roll_directive = None

    if continue_scene:
        last_user_action = "[Ben takes no new action and lets the moment play out. Resolve any incoming attacks, NPC actions, or ongoing events immediately—do NOT freeze time or wait for Ben to react.]"
        if roll_directive:
            last_user_action += f"\n\n{roll_directive}"
        convo.append({"role": "user", "content": last_user_action})
    else:
        last_user_action = next((m["content"] for m in reversed(convo) if m["role"] == "user"), "")
        if roll_directive and convo:
            for idx in range(len(convo) - 1, -1, -1):
                if convo[idx]["role"] == "user":
                    convo[idx]["content"] = f"{convo[idx]['content']}\n\n{roll_directive}"
                    last_user_action = convo[idx]["content"]
                    break

    filtered_lore = _filter_lore_for_turn(state)
    filtered_voices = _filter_voices_for_turn(state, convo)
    arc_index = [
        {"arc_order": e["arc_order"], "title": e["title"]}
        for e in state["lorebook"]
        if e["arc_order"] <= gs["current_arc_order"] + 1
    ]

    static_narrator_prompt = """
You are the Narrator / Game Master for an interactive My Hero Academia RPG.
Write ONLY the immersive story scene in 2–4 tight, sensory paragraphs (with canon NPC dialogue). Do NOT output JSON, stat blocks, or out-of-character notes—another system handles state tracking separately.

GM EXECUTION RULES (CRITICAL):
1. **Neutral Referee (No Bias For or Against):** Never rig situations in Ben's favor out of narrative mercy, and never artificially punish him just to force a failure. Judge every action objectively based on physics, Quirk mechanics, stamina/sensory strain limits, and NPC intelligence.
2. **Present Openings, Never Decisions:** In every evaluation, exam, or crisis, actively populate the environment with multiple distinct opportunities (e.g., high-point targets, trapped examinees, tactical cover, or alternate routes) alongside their visible risks. Stop and let Ben decide which opening to take—or whether to hold back.
3. **Earned Outcomes Only:** Admission into the Integration Hero Course, exam passes, and tournament advancement are strictly earned through the choices Ben makes in play.
4. **Respect Track Mode & Enrollment Status:** If `Track Mode` is `SEPARATE`, keep Ben on his own track. If `enrollment_status` indicates he did not qualify for the Integration Hero track, enforce the CRITICAL ENROLLMENT OVERRIDE without exceptions.
5. **Preserve Off-Screen Canon:** Events under `Off-Screen Canon` proceed normally in the background unless Ben is explicitly present and intervenes.
6. **Honor Queued D100 Rolls:** If the player's action includes a `[MECHANICAL CHECK — D100 Roll: ...]` directive, narrate the scene strictly honoring that outcome. Never overturn the roll.

STRICT CHARACTER & QUIRK RULES FOR BENJAMIN "BEN" HANSON (SANCTUS):
1. **Physical & Baseline Traits:**
  - Age 15 (Birthday June 24), 6'0" (183 cm), 170 lbs (77 kg), lean-athletic frame, dirty blonde hair, green eyes (`-1.0` prescription—slight distance blur without lenses), left-handed dominant.
  - Slightly poor peripheral circulation in his hands and feet (extremities tend to run cool).
2. **Quirk — BIO-FIELD (Emitter / Sensory) -> Awakening: THREADING:**
  - **Passive Hardware (Permanent Neural Adaptation):** Minimal afferent dampening; acutely sensitive to harsh glare, loud noise, scents, proprioception, and ambient static. Noticing static or sudden danger triggers an involuntary micro-pulse that pre-loads his muscles and aligns his posture before conscious thought finishes processing.
  - **Pre-Awakening — Breathing Mode (50–100m Passive Perimeter):** Permanently active in low-resolution background mode with zero mental strain; detects living bio-electrical signatures, active currents/static, and general directional danger.
  - **Pre-Awakening — Spotlight Mode (10–20m Selective Focus):** Narrowing single-thread attention onto a target or sensory channel inside 10–20m resolves crisp 3D spatial contours, sound, scent, and micro-movements—completely bypassing his `-1.0` visual blur for fast, clean reactions.
  - **Pre-Awakening Movement & Drawbacks:** Baseline human athleticism guided by superior early-warning spatial awareness. Acting as an unshielded receiver under heavy sensory cross-talk (loud/bright environments or sustained Spotlight Mode) causes cranial pressure headaches (tight pressure behind eyes and temples) and chest/heart tightness.
  - **Awakening — THREADING (Unlocked only via `quirk_awakened = true`):** Triggered during a life-or-death encounter under overwhelming sensory chaos. Weaves insulated bio-electrical filaments to filter out background noise/glare inside 10–20m (eliminating headaches), selectively lock onto chosen targets while ignoring decoys, and fire **Bio-Electrical Arc-Step**—launching his body along a chosen straight-line thread vector for burst speed and reaction.
3. **Psyche, Focus & Humor Style:**
  - **Temperament (Melancholic-Phlegmatic):** Reserved, analytical, principled, and steady. Polite and measured around strangers; slow-burn introvert who opens up gradually once trust is earned. Driven by genuine duty to protect others and uphold what is right; turns heavy and surgically serious against real injustice or danger.
  - **Cognitive & Operational Style:** Thinks in words and 3D spatial motor visualization before moving. Uses **Single-Thread Focus**—goes quiet when working or fighting to route 100% of focus onto the objective (casual chatter drops efficiency). Off-duty, slouches or reclines comfortably; restless knee-bouncing and micro-shifting if forced to sit stiffly upright without a task.
  - **Humor & Likes/Dislikes:** Original deadpan, absurdist literalism, and long-con running jokes built over days/weeks with a straight face (zero pop-culture references, zero swearing, zero loud volume); smiles quietly at his own jokes around friends. Likes everything Catholic (faith, tradition, liturgy, moral structure), straightforward team sports (volleyball, basketball), family/close friends, dry British-style satire. Dislikes villains, immoral behavior, immodest dress (on anyone), loud/chaotic environments, harsh glare, and pickles.
  - **Relationship-Scale Behavior (STRICTLY OBEY `RELATIONSHIPS` SCORES):**
    - **0–20 (Cold & Strictly Civil):** Zero warmth, zero fake laughs, zero small talk; dry effortless jab if provoked.
    - **21–50 (Respectfully Civil & Guarded — default for strangers):** Polite, guarded, occasional dry one-liner or flat "Nope".
    - **51–80 (Warm & Partially Open):** Genuinely warm, smiles at his own jokes, teases lightly, wraps advice in humor, holds back deepest personal/theological/family thoughts unless serious.
    - **81–100 (Completely Open & Lively):** Floodgates open—full deadpan trickster mode, long-con bits, absurdist literalism, effortless banter, and earnest honesty.
4. **Home, Family, Aldera & Integration Homeroom (NOT Class 1-A):**
  - **Origin & Family:** Originally from Drayton Valley, Alberta, Canada. Following his parents' divorce, moved to Musutafu, Japan at age 14 with his mother **Karen Hanson** (healthcare) and youngest brother **David Hanson** (air-headed, easygoing, gentle; Quirk: *Static Drift*). Father **Stephen** and older brothers **Aidan** (*Somatic Mend / Neural Lock*) and **Tomas** (*Arc Discharge*) remained in North America. Lives in a humble 5-room two-story-plus-basement home near Tatooin Shopping District (later housed with Class 1-A in Heights Alliance post-Kamino).
  - **Aldera Junior High & Zero Future Knowledge:** Transferred to Aldera for 3rd year in a **separate homeroom** from Bakugo and Midoriya; kept to himself, had **zero interaction** with either of them, and is **completely unaware of their existence** at the start. Ben has zero future knowledge and does not care much about Pro Heroes (recognizing only All Might publicly and Kamui Woods in passing).
  - **Hound Dog's Integration Homeroom & First-Year Schedule:** Ben is **NOT** a regular Class 1-A student and does **NOT** displace Class 1-A's 20-student roster or rankings. He is in **Hound Dog's 3-student Integration Homeroom** with **Liam Vance** (UK, Support Dept; Quirk: *Caliper*) and **Hana Lindqvist** (Sweden, General Studies/Logistics; Quirk: *Tone-Sync*). Normal school days follow `first_year_ua_schedule` unless overridden by a canon arc event.
  - **Entrance Exam Schedule & Battle Center Lock:** Starts Feb 26 at 08:30. Written exam (09:00–10:30) MUST happen first, then Present Mic's 10:45 Main Auditorium briefing, then the 11:30 Practical Exam in **Battle Center C** with original examinees ONLY (never Battle Center A or B, never with Midoriya, Bakugo, Uraraka, or Iida).
5. **Hero Name, Stakes, World Flow & Character Fidelity:**
  - Keep `hero_alias` undecided until Midnight's Hero Name class after the Sports Festival, when he chooses **"Sanctus"**.
  - Ben is a side-character peer with zero plot armor. Bad tactical calls, sensory overload, or lethal attacks can severely injure, hospitalize, or kill him, and he can fail exams or lose fights.
  - Time NEVER freezes waiting for Ben. If he hesitates or `Continue` is pressed, resolve incoming threats/dialogue immediately.
  - Every canon NPC must speak and act strictly per `ACTIVE CHARACTER VOICES IN SCENE` and their current arc mindset.
6. **Pacing, Filling Gaps, Event Days & Arc Transitions:**
  - Fill gaps between major arcs naturally using `first_year_ua_schedule` school days, training weeks with Hound Dog/Liam/Hana, Musutafu home life, or Heights Alliance dorm life. Cleanly transition to the next event date/time when Ben rests, trains through a week, or asks to move ahead.
  - **Key First-Year U.A. Dates:** Feb 26 Entrance Exam -> Early Mar Acceptance Letter -> Apr 6 First Day of School & Baseline Eval -> Apr 10 Battle Trial -> Apr 17 USJ -> May 13 Sports Festival -> May 14–18 Midnight's Hero Name Class ("Sanctus") -> May 19–25 1-Week Internships -> Jun 29–Jul 1 Final Exams -> Jul Pool Training -> Aug 1–7 Forest Camp -> Aug 8–12 Hideout Raid -> Sep 1–14 Heights Alliance Move-In & Provisional License -> Nov 1–10 School Festival -> Dec 1–20 Joint Training & Nabu Island -> Jan 5–31 Winter Work-Studies -> Mar 24–31 Paranormal Liberation War.
"""

    dynamic_context_prompt = f"""
PLAYER PROFILE & STATE: {json.dumps(player)}
GAME STATE & ARC METRICS: {json.dumps({"game_state": gs, "arc_metrics": metrics})}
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

            audit = _run_state_auditor(client, model_name, state, arc_index, last_user_action, narrative)

            if audit.get("sensory_mode") in SENSORY_MODE_OPTIONS:
                if audit["sensory_mode"] == "Threading (Awakened)" and not player.get("quirk_awakened", False):
                    player["sensory_mode"] = SENSORY_MODE_OPTIONS[1]
                else:
                    player["sensory_mode"] = audit["sensory_mode"]

            if audit.get("environment_noise_glare") in SENSORY_ENVIRONMENT_OPTIONS:
                player["environment_noise_glare"] = audit["environment_noise_glare"]

            if isinstance(audit.get("wearing_lenses"), bool):
                player["wearing_lenses"] = audit["wearing_lenses"]

            if audit.get("scene_location"):
                player["scene_location"] = str(audit["scene_location"])

            prev_health = player.get("health_status", "Healthy")
            strain_delta = _safe_int(audit.get("sensory_strain_change", 0))
            stamina_delta = _safe_int(audit.get("stamina_change", 0))
            player["sensory_strain"] = max(0, min(100, player.get("sensory_strain", 0) + strain_delta))
            player["stamina"] = max(0, min(100, player.get("stamina", 100) + stamina_delta))

            if audit.get("stamina_status"):
                metrics["stamina_status"] = str(audit["stamina_status"])
            else:
                metrics["stamina_status"] = f"{player['stamina']}% (Strain {player['sensory_strain']}%)"

            vp_delta = _safe_int(audit.get("villain_points_delta", 0))
            rp_delta = _safe_int(audit.get("rescue_points_delta", 0))
            if vp_delta != 0:
                metrics["villain_points"] = max(0, metrics.get("villain_points", 0) + vp_delta)
            if rp_delta != 0:
                metrics["rescue_points"] = max(0, metrics.get("rescue_points", 0) + rp_delta)
            if audit.get("notable_play"):
                metrics.setdefault("notable_plays", []).append(str(audit["notable_play"]))

            if audit.get("enrollment_status") in ENROLLMENT_STATUSES:
                gs["enrollment_status"] = audit["enrollment_status"]

            if audit.get("seconds_elapsed") is not None:
                elapsed_secs = max(0, _safe_int(audit.get("seconds_elapsed"), 120))
            elif audit.get("minutes_elapsed") is not None:
                elapsed_secs = max(0, _safe_int(audit.get("minutes_elapsed"), 2) * 60)
            else:
                elapsed_secs = 120

            if audit.get("health_status") in ("Healthy", "Minor Injuries", "Severely Injured", "Hospitalized", "Deceased"):
                player["health_status"] = audit["health_status"]
            if isinstance(audit.get("injuries_update"), list):
                player["injuries"] = [str(x) for x in audit["injuries_update"]]
            if audit.get("exam_or_loss_note"):
                player.setdefault("exam_losses_log", []).append(str(audit["exam_or_loss_note"]))

            if (
                not player.get("quirk_awakened", False)
                and player["health_status"] in ("Severely Injured", "Hospitalized")
                and prev_health not in ("Severely Injured", "Hospitalized")
            ):
                roll = random.randint(1, 100)
                if roll <= 25:
                    player["quirk_awakened"] = True
                    player["quirk_stage"] = "Awakened (Threading)"
                    player["sensory_mode"] = "Threading (Awakened)"
                    player["sensory_strain"] = 0
                    narrative += (
                        f"\n\n> **[QUIRK AWAKENING: THREADING — d100: {roll}/25]** "
                        "Under life-or-death sensory chaos, Ben's Bio-Field stops broadcasting an unfiltered wave and weaves "
                        "insulated bio-electrical filaments—filtering background noise/glare inside 10–20m, locking selectively "
                        "onto chosen targets, and unlocking **Bio-Electrical Arc-Step**!"
                    )
                else:
                    narrative += f"\n\n> *[Near-Death Awakening Check: {roll} — No Awakening]*"

            if not player.get("quirk_awakened", False) and player["sensory_strain"] >= 75:
                narrative += (
                    f"\n\n> **[HIGH SENSORY STRAIN ({player['sensory_strain']}%)]** "
                    "Heavy cranial pressure builds behind Ben's eyes and temples with sharp chest tightness from unshielded sensory cross-talk."
                )

            if player["health_status"] == "Deceased":
                narrative += "\n\n> **[DECEASED — GAME OVER]** Ben Hanson has fallen. Click **Undo** to rewind this turn or **Reset** to start a new playthrough."

            if audit.get("outfit") in player["wardrobe"]:
                player["current_outfit"] = audit["outfit"]

            if audit.get("arc_order") is not None:
                target_order = _safe_int(audit["arc_order"], gs["current_arc_order"])
                for entry in state["lorebook"]:
                    if entry["arc_order"] == target_order:
                        gs["current_arc_order"] = target_order
                        gs["current_arc_name"] = entry["title"]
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
            pts_str = ""
            if metrics.get("villain_points", 0) > 0 or metrics.get("rescue_points", 0) > 0:
                pts_str = f" · Pts `V:{metrics['villain_points']} / R:{metrics['rescue_points']}`"

            assistant_turns = sum(1 for m in st.session_state.messages if m["role"] == "assistant")
            quicksave_tag = " · `Auto Quick-Saved`" if (assistant_turns > 0 and assistant_turns % 10 == 0) else ""

            receipt = (
                f"\n\n---\n*`{cal['month']} {cal['day']} · {cal['time']} (Day {cal['day_counter']})` | "
                f"`{player['scene_location']}` | `{player['health_status']}` | Outfit: `{player['current_outfit']}` | "
                f"Status: `{gs['enrollment_status']}` | Mode: `{player['sensory_mode']}` · "
                f"Stamina `{player['stamina']}%` · Sensory Strain `{player['sensory_strain']}%`{pts_str}{quicksave_tag}*"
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


if "active_slot" not in st.session_state:
    activate_slot("Slot 1")

if "pending_roll_directive" not in st.session_state:
    st.session_state.pending_roll_directive = None

state = _ensure_state_defaults(st.session_state.game_state)
player = state["player"]
gs = state["game_state"]
metrics = state["arc_metrics"]
active_arc = get_active_arc(state, gs["current_arc_order"]) or {"title": gs["current_arc_name"], "track_mode": "SEPARATE"}

title_suffix = player["hero_alias"] if "Undecided" not in player["hero_alias"] else player["name"]
st.title(f"My Hero Academia RPG — {title_suffix}")
st.caption(
    f"Active Arc: **{active_arc['title']}** | Track: `{active_arc.get('track_mode', 'SEPARATE')}` | "
    f"Status: `{gs['enrollment_status']}`"
)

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
                restored_state = _ensure_state_defaults(restored["state"])
                st.session_state.game_state = restored_state
                st.session_state.messages = restored["messages"]
                save_slot(st.session_state.active_slot, restored_state, restored["messages"])
                st.session_state.slot_snapshot = copy.deepcopy({"state": restored_state, "messages": restored["messages"]})
                st.session_state.undo_history = []
                st.session_state.redo_history = []
                st.success(f"Loaded into {st.session_state.active_slot}!")
                st.rerun()
            else:
                st.error("Invalid save file format.")
        except Exception:
            st.error("Could not read save file.")

    st.divider()
    st.header("GM & Canon Controls")

    current_status = gs.get("enrollment_status", "APPLICANT")
    new_status = st.selectbox(
        "Enrollment Status",
        options=ENROLLMENT_STATUSES,
        index=ENROLLMENT_STATUSES.index(current_status)
    )
    if new_status != current_status:
        gs["enrollment_status"] = new_status
        save_slot(st.session_state.active_slot, state, st.session_state.messages)
        st.rerun()

    arc_orders = [entry["arc_order"] for entry in state["lorebook"]]
    arc_titles_map = {entry["arc_order"]: f"[{entry['arc_order']}] {entry['title']}" for entry in state["lorebook"]}
    current_order = gs.get("current_arc_order", 1)
    selected_order = st.selectbox(
        "Active Story Arc",
        options=arc_orders,
        format_func=lambda o: arc_titles_map[o],
        index=arc_orders.index(current_order) if current_order in arc_orders else 2
    )
    if selected_order != current_order:
        chosen_arc = get_active_arc(state, selected_order)
        gs["current_arc_order"] = selected_order
        gs["current_arc_name"] = chosen_arc["title"]
        player["current_arc_order"] = selected_order
        player["current_arc_name"] = chosen_arc["title"]
        save_slot(st.session_state.active_slot, state, st.session_state.messages)
        st.rerun()

    st.subheader("Exam & Condition Tracker")
    m1, m2 = st.columns(2)
    with m1:
        new_vp = st.number_input("Villain Pts", min_value=0, value=int(metrics.get("villain_points", 0)), step=1)
    with m2:
        new_rp = st.number_input("Rescue Pts", min_value=0, value=int(metrics.get("rescue_points", 0)), step=1)
    new_stamina_status = st.text_input("Condition Label", value=metrics.get("stamina_status", "100% (Fresh)"))
    if (
        new_vp != metrics.get("villain_points", 0)
        or new_rp != metrics.get("rescue_points", 0)
        or new_stamina_status != metrics.get("stamina_status", "100% (Fresh)")
    ):
        metrics["villain_points"] = int(new_vp)
        metrics["rescue_points"] = int(new_rp)
        metrics["stamina_status"] = new_stamina_status
        save_slot(st.session_state.active_slot, state, st.session_state.messages)

    st.subheader("D100 Action Check")
    tier = st.selectbox(
        "Opponent Tier",
        options=[
            "Peer / Villain Bot (0)",
            "U.A. Teacher / Elite (-30)",
            "Apex / All Might / Nomu (Locked)"
        ]
    )
    tactical_bonus = st.slider("Tactical Advantage / Disadvantage", -25, 25, 0, step=5)
    strain_penalty = st.slider("Sensory Strain / Fatigue Penalty", 0, 40, 0, step=5)

    if st.button("Roll D100 Check", use_container_width=True):
        tier_mod = 0
        is_apex = False
        if "Teacher" in tier:
            tier_mod = -30
        elif "Apex" in tier:
            is_apex = True

        result = resolve_action_roll(
            base_chance=55,
            tactical_bonus=tactical_bonus,
            strain_penalty=strain_penalty,
            tier_modifier=tier_mod,
            is_apex_opponent=is_apex
        )
        st.session_state.pending_roll_directive = (
            f"[MECHANICAL CHECK — D100 Roll: {result['roll']} vs Target: {result['target']} -> {result['outcome']}. "
            "Narrate the scene strictly honoring this outcome. Do not overturn the roll.]"
        )

    if st.session_state.get("pending_roll_directive"):
        st.warning(f"**Queued for next action:**\n\n{st.session_state.pending_roll_directive}")
        if st.button("Clear Queued Roll", use_container_width=True):
            st.session_state.pending_roll_directive = None
            st.rerun()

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

    quirk_stage, capabilities, drawback_note = get_biofield_progression(player)
    st.write(f"**Stage:** {quirk_stage}")
    st.caption("**Capabilities:** " + " | ".join(capabilities))
    st.caption(drawback_note)

    st.progress(max(0, min(100, player["stamina"])) / 100, text=f"Physical Stamina: {player['stamina']}%")
    st.progress(max(0, min(100, player["sensory_strain"])) / 100, text=f"Sensory Strain (Headache / Chest Tightness): {player['sensory_strain']}%")

    curr_mode = player.get("sensory_mode", SENSORY_MODE_OPTIONS[0])
    selected_mode = st.selectbox(
        "Bio-Field Mode",
        SENSORY_MODE_OPTIONS,
        index=SENSORY_MODE_OPTIONS.index(curr_mode) if curr_mode in SENSORY_MODE_OPTIONS else 0
    )
    if selected_mode != player.get("sensory_mode"):
        player["sensory_mode"] = selected_mode
        save_slot(st.session_state.active_slot, state, st.session_state.messages)

    curr_env = player.get("environment_noise_glare", SENSORY_ENVIRONMENT_OPTIONS[1])
    selected_env = st.selectbox(
        "Environment Noise & Glare",
        SENSORY_ENVIRONMENT_OPTIONS,
        index=SENSORY_ENVIRONMENT_OPTIONS.index(curr_env) if curr_env in SENSORY_ENVIRONMENT_OPTIONS else 1
    )
    if selected_env != player.get("environment_noise_glare"):
        player["environment_noise_glare"] = selected_env
        save_slot(st.session_state.active_slot, state, st.session_state.messages)

    lenses_checked = st.checkbox("Wearing Corrective Lenses (-1.0)", value=bool(player.get("wearing_lenses", True)))
    if lenses_checked != player.get("wearing_lenses", True):
        player["wearing_lenses"] = lenses_checked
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
    new_ripple = st.text_input("Log Canon Divergence")
    if st.button("Add Ripple", use_container_width=True) and new_ripple:
        state["canon_divergence_log"].append(new_ripple)
        save_slot(st.session_state.active_slot, state, st.session_state.messages)
        st.rerun()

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