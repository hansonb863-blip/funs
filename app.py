import copy
import io
import json
import os
import random
import re
import streamlit as st
try:
    from anthropic import Anthropic
except ImportError:
    Anthropic = None

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

try:
    import speech_recognition as sr
except ImportError:
    sr = None

st.set_page_config(page_title="MHA AI RPG — Ben Hanson (Sanctus)", layout="wide")


def _get_template_path() -> str:
    for candidate in ("world.json", "world_state.json", "world_states.json"):
        if os.path.exists(candidate):
            return candidate
    return "world.json"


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
    "current_arc_name": "UA Entrance Exam Arc (February 26 / Results March 5)",
    "enrollment_status": "APPLICANT"
}
DEFAULT_ARC_METRICS = {
    "villain_points": 0,
    "rescue_points": 0,
    "rescue_events": [],
    "stamina_status": "100% (Fresh)",
    "notable_plays": [],
    "arc_scores": {}
}
DEFAULT_SCENE_LEDGER = {
    "location": "U.A. High — Main Gate (Written Exam Check-In)",
    "exact_time": "February 26 · 08:30",
    "outfit_worn": "middle_school_uniform",
    "npcs_present": ["U.A. exam proctors at check-in", "Arriving middle school examinees"],
    "immediate_threats_or_goals": "Check in for the 09:00-10:30 written exam first, then head to the Main Auditorium at 10:45 for Present Mic's practical exam briefing."
}
DEFAULT_RECOVERY_TRACKER = {
    "active": False,
    "severity": "None",
    "required_hours": 0.0,
    "elapsed_hours": 0.0,
    "medical_care": False,
    "last_roll_note": ""
}
DEFAULT_AWAKENING_CHANCE = 1.0

BASE_POINTS = {
    "MINOR": 4,
    "DEFENSE": 12,
    "CRITICAL": 22,
    "APEX": 45,
}

SACRIFICE_MULT = {
    "IN_STRIDE": 1.0,
    "ABORTED_KILL": 1.25,
    "ZERO_SCORE_FOCUS": 1.35,
}

RISK_BONUS = {
    "SAFE": 0,
    "HAZARD": 5,
    "INJURY": 10,
}

ARC_SYSTEM_PROFILES = {
    "entrance_exam": {
        "key": "entrance_exam",
        "canon_anchors": (
            "Feb 26 written exam (09:00-10:30); 10:45 Main Auditorium orientation with Present Mic "
            "(radio-DJ call-and-response intro met by dead silence; 10-minute mock urban battle rules; "
            "1-point, 2-point, and 3-point faux villains; rule against attacking other examinees; "
            "an unrecognized stiff bespectacled examinee standing up to question the 4th villain on the printout "
            "and scolding a muttering green-haired examinee; Present Mic explaining the 0-point arena obstacle "
            "meant to be avoided before his closing send-off); 11:30 Battle Center C practical with original "
            "examinees only; Mar 5 main-teacher hologram disc."
        ),
        "improv_rules": "Reward creative non-lethal bot disables, crowd protection, and original examinee rivalries; track written_score alongside villain_points and silent rescue_events.",
        "default_data": {"written_score": 0},
    },
    "quirk_apprehension": {
        "key": "quirk_apprehension",
        "canon_anchors": "Apr 7 Integration Orientation first, then baseline physical examination & Quirk check under Hound Dog (while Class 1-A does Aizawa's Quirk Apprehension Test).",
        "improv_rules": "Allow clever Bio-Web/Threading applications in non-combat tests (dash, ball throw, grip); instructor impression shifts with effort and restraint.",
        "default_data": {"test_scores": [], "quirk_creativity_bonus": 0, "instructor_impression": 0},
    },
    "battle_trial": {
        "key": "battle_trial",
        "canon_anchors": "Apr 8 Start of Term 1: Ben conducts separate Ground Beta drills with Hound Dog in another sector while Class 1-A runs All Might's Battle Trials.",
        "improv_rules": "Branch on stealth/containment vs. direct combat and partner coordination; collateral damage penalizes MVP grade.",
        "default_data": {"objective_secured": False, "teammate_coordination": 0, "combat_efficiency": 0, "tactical_improvisation": 0, "collateral_damage": 0},
    },
    "usj": {
        "key": "usj",
        "canon_anchors": "Apr 9 Gate reporters & cafeteria Level 3 security breach panic (Ben stays in Integration Homeroom, unrelated to 1-A Class Rep vote); Apr 17 Ben's first day joining Class 1-A (introduced at start of day, stays all day out of convenience) for U.S.J. rescue training ambushed by Shigaraki, Kurogiri, and the Bio-Engineered Nomu.",
        "improv_rules": "If Ben directly prevents a canon injury, holds a zone, or assists backup/All Might early, log a canon divergence and adapt villain tactics strictly to his intervention.",
        "default_data": {"allies_protected": 0, "villains_neutralized": 0, "boss_interference": 0, "comms_or_backup_assist": False, "injury_severity": 0},
    },
    "sports_festival": {
        "key": "sports_festival",
        "canon_anchors": "May 6 U.A. Sports Festival (Obstacle Race -> Cavalry Battle -> 1v1 Tournament) followed by May 9 Hero Name Presentation ('Sanctus').",
        "improv_rules": "Tournament brackets, media spotlight, and pro hero draft offers scale dynamically from Ben's obstacle rank, alliances, and scout interest while keeping uninvolved canon matches intact.",
        "default_data": {"obstacle_race_rank": 42, "cavalry_battle_points": 0, "cavalry_qualified": False, "tournament_round_reached": "None", "pro_hero_scout_interest": 0},
    },
    "internship_hosu": {
        "key": "internship_hosu",
        "canon_anchors": "May 13-19 1-week pro agency internships in Hosu (May 15 Nomu attack in Hosu and Hero Killer Stain).",
        "improv_rules": "Track agency trust and rule compliance; unauthorized Hosu intervention triggers canon-style police cover-up vs. public credit divergence.",
        "default_data": {"patrol_efficiency": 0, "mentor_trust": 50, "civilian_evacuations": 0, "stain_encounter_contribution": 0, "rule_compliance": 0},
    },
    "general_internship": {
        "key": "general_internship",
        "canon_anchors": "May 13-19 1-week pro agency internships outside Hosu.",
        "improv_rules": "Track street patrol efficiency, mentor trust, and civilian evacuations while Hosu breaks on the news.",
        "default_data": {"patrol_efficiency": 0, "mentor_trust": 50, "civilian_evacuations": 0},
    },
    "final_exams": {
        "key": "final_exams",
        "canon_anchors": "Jul 1-4 First-Term Written Finals + Jul 5 Practical Exam vs. U.A. Teachers wearing weighted cuffs (escape gate or handcuff); Jul 7 Kiyashi Ward Mall.",
        "improv_rules": "Reward exploiting teacher weaknesses and partner synergy; failing either half sends Ben to summer remedial track at camp.",
        "default_data": {"written_score": 0, "practical_passed": False, "teacher_counterplay": 0, "partner_synergy": 0},
    },
    "forest_kamino": {
        "key": "forest_kamino",
        "canon_anchors": "Jul 7 Kiyashi Ward Shopping Mall trip; Aug 2-4 Forest Training Camp (Wild, Wild Pussycats) ambushed by Vanguard Action Squad on Aug 4, leading to Aug 7 Kamino Hideout Raid.",
        "improv_rules": "Quirk training gains carry directly into combat; only deviate from canon outcomes if Ben directly prevents a capture or intervenes.",
        "default_data": {"quirk_training_gains": 0, "students_rescued": 0, "villains_repelled": 0, "kamino_impact": 0},
    },
    "provisional_license": {
        "key": "provisional_license",
        "canon_anchors": "Aug 20 Heights Alliance move-in & dorm room-tour ('Room King') contest, Aug 21 Ultimate Move training, and Sep 1 Provisional Hero License Exam (Phase 1: eliminate 2 targets; Phase 2: H.U.C. disaster rescue starting at 100 pts, pass >= 50).",
        "improv_rules": "Apply strict point deductions for unsafe rescues or poor triage, and bonuses for coordination and villain containment.",
        "default_data": {"phase1_targets_eliminated": 0, "phase1_eliminated_early": False, "phase2_deductions": 0, "phase2_bonuses": 0},
    },
    "remedial_course": {
        "key": "remedial_course",
        "canon_anchors": "Sep 29 Provisional License Remedial Course under Gang Orca and Present Mic.",
        "improv_rules": "Track patience, cooperation with Bakugo/Todoroki/Shiketsu, and winning over unruly elementary school children.",
        "default_data": {"remedial_sessions_passed": 0, "cooperation_score": 0, "license_retest_passed": False},
    },
    "shie_hassaikai": {
        "key": "shie_hassaikai",
        "canon_anchors": "Sep 8-27 Work-Studies, Nighteye intel gathering, Eri protection, and Sep 27 raid against Overhaul.",
        "improv_rules": "Reward recon, quirk-suppression counterplay, and Eri/ally protection; keep underground canon intact unless Ben directly intervenes.",
        "default_data": {"intel_gathered": 0, "eri_protection_score": 0, "combat_support_impact": 0},
    },
    "school_festival": {
        "key": "school_festival",
        "canon_anchors": "Oct 7-Nov 9 U.A. School Festival prep, Eri's smile, and Nov 9 Gentle Criminal / La Brava interception & School Festival concert.",
        "improv_rules": "Balance festival morale/logistics with stealth interception only if Ben crosses paths with Gentle outside campus.",
        "default_data": {"morale_contribution": 0, "performance_or_logistics_score": 0, "disruption_prevented": False},
    },
    "joint_training": {
        "key": "joint_training",
        "canon_anchors": "Nov 29-30 Joint Training (4v4 matches at Ground Gamma), Dec 14-23 Nabu Island, & Dec 24 Heights Alliance Christmas Eve party.",
        "improv_rules": "Track captures, teammate losses, and mid-match quirk adaptation or Threading mastery while keeping other rounds canon.",
        "default_data": {"match_won": False, "opponents_captured": 0, "teammates_lost": 0, "adaptation_bonus": 0},
    },
    "endeavor_agency": {
        "key": "endeavor_agency",
        "canon_anchors": "Jan 1-11 Winter Work-Studies (Endeavor Agency vs. Ending on Jan 11) focused on response speed, parallel processing, and war prep.",
        "improv_rules": "Improvised street incidents test response tempo and multi-tasking under pressure.",
        "default_data": {"response_speed_score": 0, "parallel_processing_mastery": 0, "civilian_saves": 0},
    },
    "war_arc": {
        "key": "war_arc",
        "canon_anchors": "Mar 28 Paranormal Liberation War (Jaku Hospital & Gunga Mountain Villa dawn raids + nighttime Tartarus assault).",
        "improv_rules": "Evacuations, ally saves, and frontline holds shift Ben's sector while canon milestones remain intact unless Ben directly alters them.",
        "default_data": {"evacuation_count": 0, "frontline_hold_score": 0, "plf_neutralized": 0, "ally_saves": 0, "exhaustion_strain": 0},
    },
    "final_war": {
        "key": "final_war",
        "canon_anchors": "May 9 Final War: U.A. Coffin/Shelter defense and all-out battle against All For One & Shigaraki.",
        "improv_rules": "Synthesize all prior alliances, direct canon divergences, and Threading mastery into battlefield outcomes and pro debut trajectory.",
        "default_data": {"alliance_coordination": 0, "civilian_shelter_morale": 0, "key_villain_disruption": 0, "quirk_mastery_peak": 0},
    },
    "offscreen_or_bystander": {
        "key": "offscreen_or_bystander",
        "canon_anchors": "Follow this lorebook entry's Off-Screen Canon and Ben's Integration Track.",
        "improv_rules": "Ben is absent or non-participating in the main canon conflict by default; keep him in his normal U.A./Musutafu routine or watching news unless he actively chooses to intervene.",
        "default_data": {"divergence_notes": []},
    },
    "narrative_track": {
        "key": "narrative_track",
        "canon_anchors": "Follow this lorebook entry's Canon Anchors and Ben's Integration Track.",
        "improv_rules": "Keep canon strictly intact by default; adapt scenes only in direct response to Ben's choices and interactions.",
        "default_data": {"milestones": []},
    },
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

FEMALE_CHARACTER_WORDS = [
    "hana", "lindqvist", "midnight", "kayama", "nemuri", "thirteen", "recovery girl",
    "chiyo", "ochaco", "uraraka", "uravity", "mina", "ashido", "pinky", "tsuyu",
    "asui", "froppy", "momo", "yaoyorozu", "creati", "kyoka", "jiro", "toru",
    "hagakure", "girl", "girls", "woman", "women", "lady", "ladies", "miss",
    "ms", "mrs", "female", "her", "she"
]
FEMALE_KEYWORD_PATTERN = re.compile(
    r"\b(?:" + "|".join(re.escape(w) for w in FEMALE_CHARACTER_WORDS) + r")\b",
    re.IGNORECASE
)

MALE_CHARACTER_WORDS = [
    "liam", "vance", "hound dog", "inui", "izuku", "midoriya", "deku",
    "katsuki", "bakugo", "shoto", "todoroki", "tenya", "iida", "aizawa",
    "all might", "toshinori", "present mic", "nezu", "power loader",
    "ectoplasm", "snipe", "cementoss", "kirishima", "kaminari", "tokoyami",
    "shoji", "ojiro", "aoyama", "david", "stephen", "aidan", "tomas"
]
MALE_KEYWORD_PATTERN = re.compile(
    r"\b(?:" + "|".join(re.escape(w) for w in MALE_CHARACTER_WORDS) + r")\b",
    re.IGNORECASE
)

DEFAULT_FIRST_YEAR_UA_SCHEDULE = {
    "description": (
        "Ben's First-Year U.A. Integration Program Monday-Friday Baseline Schedule. "
        "The Integration Program is a brand-new, first-ever pilot program created specifically for this school year "
        "(never done before at U.A.; no prior cohorts or upperclassmen). Applies on normal school days once enrolled, "
        "unless overridden by a specific canon arc event such as USJ or the Sports Festival."
    ),
    "daily_homeroom": {
        "morning": "08:25 - 08:40: Morning Homeroom (Hound Dog)",
        "lunch": "12:35 - 13:25: Lunch Break (Lunch Rush Cafeteria — Lunch Rush)",
        "dismissal": "15:20 - 15:40: Afternoon Dismissal (Hound Dog)"
    },
    "days": {
        "Monday": {
            "08:25 - 08:40": "Morning Homeroom (Hound Dog)",
            "08:45 - 09:35 (Period 1)": "Intensive Japanese I — Spoken Fluency & Listening Comprehension (Hound Dog & U.A. Language Faculty)",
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
            "08:45 - 09:35 (Period 1)": "Intensive Japanese II — Oral Communication, Formal Speech & Incident Briefings (Hound Dog)",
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
            "08:45 - 09:35 (Period 1)": "Intensive Japanese III — Rapid Listening Comprehension, Dialects & Spoken Drills (U.A. Language Faculty)",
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
    "Hana Lindqvist": "Polite, organized, observant Swedish transfer; speaks cleanly and shares crisp hero-law and kanji lecture notes with Ben without hovering.",
    "Midnight": "Playful, dramatic, teasingly theatrical, yet sharp and genuinely instructive when teaching hero ethics, public conduct, and law.",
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
    "All Might": "Booming, theatrical, reassuring smile in muscle form; soft-spoken, coughing, humble, and burdened by his failing body as Toshinori.",
    "Present Mic": "Loud, radio-DJ hype cadence with English interjections; sharp and observant underneath the showmanship.",
    "Mina Ashido": "Bubbly, expressive, teasing, energetic; loves gossip, dancing, and hyping up classmates.",
    "Yuga Aoyama": "Flamboyant, sparkling, dramatic, drops French phrases naturally; secretly anxious about fitting in.",
    "Fumikage Tokoyami": "Brooding, stoic, speaks in poetic/gothic metaphors; disciplined and fiercely protective of allies.",
    "Tsuyu Asui": "Calm, blunt, unshakeably composed with frog-like speech quirks; says exactly what she thinks without sugarcoating, even in crises.",
    "Momo Yaoyorozu": "Polite, refined, tea-party diction; brilliant strategist who occasionally overthinks or doubts herself early on.",
    "Eijiro Kirishima": "Boisterous, warm, loyal; frames courage and grit as 'manly', respects guts and straightforwardness.",
    "Denki Kaminari": "Playful, slangy, easily flustered or goofy; turns brain-fried and vacant if he over-discharges.",
    "Kyoka Jiro": "Dry, sarcastic, tomboyish, music-oriented; easily embarrassed by sincere praise.",
    "Mezo Shoji": "Quiet, stoic, gentle giant; speaks concisely and prioritizes protecting others without drawing attention.",
    "Toru Hagakure": "Cheerful, chatty, expressive through gestures since she's invisible; hates being ignored.",
    "Mashirao Ojiro": "Humble, grounded, traditional martial artist; values hard work and fair play.",
    "Tomura Shigaraki": "Raspy, scratching his neck when irritated; early-arc gamer-logic petulance evolving into cold, nihilistic conviction.",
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


PROVIDERS = ["Anthropic (Claude)", "OpenAI"]
DEFAULT_MODELS = {
    "Anthropic (Claude)": "claude-sonnet-5-5",
    "OpenAI": "gpt-6.1-terra",
}


def get_default_api_key(provider: str = "Anthropic (Claude)") -> str:
    """Safely load ANTHROPIC_API_KEY or OPENAI_API_KEY from Streamlit Secrets or environment variables."""
    env_var = "ANTHROPIC_API_KEY" if provider == "Anthropic (Claude)" else "OPENAI_API_KEY"
    try:
        if env_var in st.secrets:
            return str(st.secrets[env_var]).strip()
    except Exception:
        pass
    return os.getenv(env_var, "").strip()


def _normalize_model_id(model_name: str, provider: str = "Anthropic (Claude)") -> str:
    """Convert display names like 'Claude Sonnet 5.5' or 'GPT-4.1' into valid lowercase API slugs."""
    default_slug = DEFAULT_MODELS.get(provider, "claude-sonnet-5-5")
    slug = re.sub(r"\s+", "-", str(model_name or default_slug).strip().lower())
    if provider == "Anthropic (Claude)":
        slug = slug.replace(".", "-")
    return slug


def _get_auditor_model(model_name: str, provider: str = "Anthropic (Claude)") -> str:
    """Use a fast, low-cost model in the same family for background JSON auditing and memory compression."""
    clean = _normalize_model_id(model_name, provider)
    if provider == "Anthropic (Claude)":
        return "claude-haiku-5-5"
    if clean.startswith("gpt-4.1"):
        return "gpt-4.1-mini"
    if clean.startswith("gpt-4o"):
        return "gpt-4o-mini"
    if clean.startswith("gpt-6"):
        return "gpt-6-luna"
    return clean


def _make_client(provider: str, api_key: str):
    key = api_key.strip()
    if provider == "Anthropic (Claude)":
        if Anthropic is None:
            raise RuntimeError("Anthropic SDK not installed. Run `pip install anthropic` (or add `anthropic` to requirements.txt).")
        return Anthropic(api_key=key)
    if OpenAI is None:
        raise RuntimeError("OpenAI SDK not installed. Run `pip install openai` (or add `openai` to requirements.txt).")
    return OpenAI(api_key=key)


def _prepare_anthropic_payload(messages):
    """Split system prompts (with ephemeral prompt caching on the static prefix) and normalize user/assistant turns."""
    system_blocks = []
    chat_msgs = []
    for msg in messages:
        role = msg.get("role", "user")
        text = str(msg.get("content", "") or "")
        if not text:
            continue
        if role == "system":
            block = {"type": "text", "text": text}
            if len(system_blocks) == 0:
                block["cache_control"] = {"type": "ephemeral"}
            system_blocks.append(block)
        else:
            norm_role = "assistant" if role == "assistant" else "user"
            if chat_msgs and chat_msgs[-1]["role"] == norm_role:
                chat_msgs[-1]["content"] += "\n\n" + text
            else:
                chat_msgs.append({"role": norm_role, "content": text})

    if not chat_msgs:
        chat_msgs = [{"role": "user", "content": "Begin."}]
    elif chat_msgs[0]["role"] != "user":
        chat_msgs.insert(0, {"role": "user", "content": "[Scene begins.]"})

    return system_blocks, chat_msgs


def _chat_complete_text(client, provider: str, model_name: str, messages, temperature=None, json_mode=False) -> str:
    """Run a non-streaming completion across Anthropic (Claude) or OpenAI and return plain text."""
    clean_model = _normalize_model_id(model_name, provider)
    if provider == "Anthropic (Claude)":
        system_blocks, chat_msgs = _prepare_anthropic_payload(messages)
        kwargs = {
            "model": clean_model,
            "max_tokens": 4096,
            "messages": chat_msgs,
        }
        if system_blocks:
            kwargs["system"] = system_blocks
        resp = client.messages.create(**kwargs)
        parts = [getattr(b, "text", "") for b in getattr(resp, "content", []) if getattr(b, "type", "") == "text"]
        return "".join(parts).strip()

    kwargs = {"model": clean_model, "messages": messages}
    no_temp_prefixes = ("gpt-6", "gpt-5", "o1", "o3", "o4")
    if temperature is not None and not clean_model.startswith(no_temp_prefixes):
        kwargs["temperature"] = temperature
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    resp = client.chat.completions.create(**kwargs)
    return (resp.choices[0].message.content or "").strip()


def _stream_llm_text(client, provider: str, model_name: str, messages, temperature=None):
    """Yield streamed text chunks across Anthropic (Claude) or OpenAI."""
    clean_model = _normalize_model_id(model_name, provider)
    if provider == "Anthropic (Claude)":
        system_blocks, chat_msgs = _prepare_anthropic_payload(messages)
        kwargs = {
            "model": clean_model,
            "max_tokens": 4096,
            "messages": chat_msgs,
        }
        if system_blocks:
            kwargs["system"] = system_blocks
        with client.messages.stream(**kwargs) as stream:
            for text in stream.text_stream:
                if text:
                    yield text
        return

    kwargs = {"model": clean_model, "messages": messages, "stream": True}
    no_temp_prefixes = ("gpt-6", "gpt-5", "o1", "o3", "o4")
    if temperature is not None and not clean_model.startswith(no_temp_prefixes):
        kwargs["temperature"] = temperature
    stream_resp = client.chat.completions.create(**kwargs)
    for chunk in stream_resp:
        choices = getattr(chunk, "choices", None)
        if choices:
            delta = getattr(choices[0], "delta", None)
            content = getattr(delta, "content", None) if delta else None
            if content:
                yield content


def calculate_rescue_points(events: list[dict], villain_points: int) -> int:
    """
    events: list of dicts from AI judge, e.g.:
    [{"tier": "APEX", "sacrifice": "ZERO_SCORE_FOCUS", "risk": "INJURY"}]
    """
    if not events:
        return 0

    total = 0.0
    for e in events:
        if not isinstance(e, dict):
            continue
        tier = str(e.get("tier", "")).upper()
        sacrifice = str(e.get("sacrifice", "IN_STRIDE")).upper()
        risk_key = str(e.get("risk", "SAFE")).upper()

        base = BASE_POINTS.get(tier, 0)
        mult = SACRIFICE_MULT.get(sacrifice, 1.0)

        # Enforce canon rule: ZERO_SCORE_FOCUS only applies if villain_points == 0
        if sacrifice == "ZERO_SCORE_FOCUS" and villain_points > 0:
            mult = SACRIFICE_MULT["ABORTED_KILL"]

        risk = RISK_BONUS.get(risk_key, 0)
        total += (base * mult) + risk

    # Habitual Protector bonus for 3+ distinct rescues
    if len(events) >= 3:
        total += 5

    return min(60, round(total))


def get_active_arc(world_data: dict, current_arc_order: int) -> dict | None:
    for arc in world_data.get("lorebook", []):
        if arc.get("arc_order") == current_arc_order:
            return arc
    return None


def is_entrance_exam_arc(state: dict) -> bool:
    gs = state.get("game_state", {})
    arc_order = int(gs.get("current_arc_order", 1))
    arc = get_active_arc(state, arc_order) or {}
    title = str(arc.get("title") or gs.get("current_arc_name", "")).lower()
    if "entrance exam" in title:
        return True
    return not title and arc_order == 1


def is_exam_results_revealed(state: dict, last_user_action: str = "") -> bool:
    """True once U.A.'s Early March hologram results disc plays."""
    player = state.get("player", {})
    gs = state.get("game_state", {})
    if player.get("exam_results_revealed") or gs.get("enrollment_status", "APPLICANT") != "APPLICANT":
        return True
    cal = player.get("calendar", {})
    if cal.get("month") not in ("January", "February"):
        text = f"{last_user_action} {player.get('scene_location', '')}".lower()
        if any(k in text for k in ("envelope", "hologram", "disc", "results", "letter", "mail", "acceptance")):
            return True
    return False


def _redact_rescue_spoilers(text: str) -> str:
    """Strip explicit 'Rescue Points' mentions from narrator prompts before Early March results."""
    if not text:
        return text
    return re.sub(r"\brescue\s+points?\b", "unannounced evaluation criteria", text, flags=re.IGNORECASE)


def get_arc_profile(arc: dict | None, arc_order: int = 1) -> dict:
    """Dynamically map any of the 38 lorebook entries by title & track_mode."""
    if not isinstance(arc, dict):
        return ARC_SYSTEM_PROFILES["narrative_track"]

    title = str(arc.get("title", "")).lower()
    clean_title = title.replace(".", "")
    track_mode = str(arc.get("track_mode", "")).upper()
    ben_int = str(arc.get("ben_integration", "")).lower()

    absent_markers = ("ABSENT", "OFFSCREEN", "CANON_ONLY", "PRE_BEN", "BYSTANDER", "NON_PARTICIPANT", "BACKGROUND")
    if any(m in track_mode for m in absent_markers):
        return ARC_SYSTEM_PROFILES["offscreen_or_bystander"]
    if any(phrase in ben_int for phrase in ("not present", "absent from", "does not participate", "non-participant", "off-screen")):
        return ARC_SYSTEM_PROFILES["offscreen_or_bystander"]

    if "entrance exam" in title:
        return ARC_SYSTEM_PROFILES["entrance_exam"]
    if "quirk apprehension" in title or "baseline" in title:
        return ARC_SYSTEM_PROFILES["quirk_apprehension"]
    if "battle trial" in title:
        return ARC_SYSTEM_PROFILES["battle_trial"]
    if "usj" in clean_title or "unforeseen simulation" in clean_title:
        return ARC_SYSTEM_PROFILES["usj"]
    if "sports festival" in title:
        return ARC_SYSTEM_PROFILES["sports_festival"]
    if "everyone's internships" in title:
        return ARC_SYSTEM_PROFILES["general_internship"]
    if "internship" in title or "hosu" in title or "hero killer" in title or "stain" in title:
        return ARC_SYSTEM_PROFILES["internship_hosu"]
    if "final exam" in title:
        return ARC_SYSTEM_PROFILES["final_exams"]
    if "forest" in title or "training camp" in title or "kamino" in title or "hideout raid" in title:
        return ARC_SYSTEM_PROFILES["forest_kamino"]
    if "remedial" in title:
        return ARC_SYSTEM_PROFILES["remedial_course"]
    if "provisional" in title or ("license" in title and "remedial" not in title):
        return ARC_SYSTEM_PROFILES["provisional_license"]
    if "shie hassaikai" in title or "overhaul" in title or "work-stud" in title:
        return ARC_SYSTEM_PROFILES["shie_hassaikai"]
    if "school festival" in title or "cultural festival" in title or "gentle" in title:
        return ARC_SYSTEM_PROFILES["school_festival"]
    if "joint training" in title:
        return ARC_SYSTEM_PROFILES["joint_training"]
    if "endeavor" in title:
        return ARC_SYSTEM_PROFILES["endeavor_agency"]
    if "paranormal liberation" in title or ("war" in title and "final" not in title):
        return ARC_SYSTEM_PROFILES["war_arc"]
    if "final war" in title and "pre-final war" not in title:
        return ARC_SYSTEM_PROFILES["final_war"]

    return ARC_SYSTEM_PROFILES["narrative_track"]


def get_arc_score_bucket(metrics: dict, arc_order: int, arc: dict | None = None) -> dict:
    arc_scores = metrics.setdefault("arc_scores", {})
    key = str(arc_order)
    profile = get_arc_profile(arc, arc_order)
    if key not in arc_scores or not isinstance(arc_scores[key], dict):
        arc_scores[key] = copy.deepcopy(profile["default_data"])
    else:
        for k, v in profile["default_data"].items():
            arc_scores[key].setdefault(k, copy.deepcopy(v))
    return arc_scores[key]


def calculate_arc_outcome(arc_order: int, metrics: dict, arc: dict | None = None) -> dict:
    """Deterministic Python metric evaluator aligned with all 38 lorebook entries."""
    profile = get_arc_profile(arc, arc_order)
    arc_key = profile["key"]
    bucket = get_arc_score_bucket(metrics, arc_order, arc)

    if arc_key == "offscreen_or_bystander":
        return {
            "participation": "Off-Screen / Non-Participant by Default",
            "divergence_allowed": True,
            "logged_divergences": len(bucket.get("divergence_notes", [])),
        }
    if arc_key == "entrance_exam":
        vp = int(metrics.get("villain_points", 0))
        rp = calculate_rescue_points(metrics.get("rescue_events", []), vp) if metrics.get("rescue_events") else int(metrics.get("rescue_points", 0))
        written = int(bucket.get("written_score", 0))
        total_practical = vp + rp
        passed = total_practical >= 45 or (total_practical >= 30 and written >= 70)
        grade = "S" if total_practical >= 75 else "A" if total_practical >= 55 else "B" if passed else "C"
        return {
            "villain_points": vp,
            "rescue_points": rp,
            "practical_total": total_practical,
            "written_score": written,
            "passed": passed,
            "grade": grade,
        }
    if arc_key == "quirk_apprehension":
        scores = bucket.get("test_scores", [])
        avg = round(sum(scores) / len(scores), 1) if scores else 0.0
        imp = int(bucket.get("instructor_impression", bucket.get("aizawa_impression", 0)))
        effective = avg + int(bucket.get("quirk_creativity_bonus", 0)) + (imp * 1.5)
        rank = max(1, min(21, round(21 - (effective / 100.0) * 20)))
        return {"average_test_score": avg, "estimated_rank": rank}
    if arc_key == "battle_trial":
        score = (
            (35 if bucket.get("objective_secured") else 0)
            + int(bucket.get("teammate_coordination", 0)) * 2.5
            + int(bucket.get("combat_efficiency", 0)) * 2
            + int(bucket.get("tactical_improvisation", 0)) * 2
            - int(bucket.get("collateral_damage", 0)) * 2.5
        )
        score = max(0, min(100, round(score)))
        grade = "S" if score >= 85 else "A" if score >= 70 else "B" if score >= 55 else "C" if score >= 40 else "D"
        return {"battle_score": score, "mvp_grade": grade}
    if arc_key == "usj":
        impact = (
            int(bucket.get("allies_protected", 0)) * 12
            + int(bucket.get("villains_neutralized", 0)) * 8
            + int(bucket.get("boss_interference", 0)) * 4
            + (15 if bucket.get("comms_or_backup_assist") else 0)
            - int(bucket.get("injury_severity", 0)) * 3
        )
        impact = max(0, min(100, impact))
        return {"tactical_impact": impact, "commendation": "High" if impact >= 70 else "Standard" if impact >= 40 else "Survival Only"}
    if arc_key == "sports_festival":
        obs_rank = int(bucket.get("obstacle_race_rank", 42))
        round_reached = bucket.get("tournament_round_reached", "None")
        round_pts = {"None": 0, "Round 1": 20, "Quarterfinals": 40, "Semifinals": 60, "Finals": 80, "Winner": 100}.get(round_reached, 0)
        scout = int(bucket.get("pro_hero_scout_interest", 0))
        draft_offers = max(0, round((round_pts * 0.6 + max(0, 43 - obs_rank) * 0.8 + scout * 0.5) * 25))
        return {"obstacle_rank": obs_rank, "tournament_stage": round_reached, "estimated_draft_offers": draft_offers}
    if arc_key == "internship_hosu":
        eval_score = (
            int(bucket.get("patrol_efficiency", 0)) * 3
            + int(bucket.get("mentor_trust", 0)) * 0.4
            + int(bucket.get("civilian_evacuations", 0)) * 6
            + int(bucket.get("stain_encounter_contribution", 0)) * 3
        )
        return {"evaluation_score": min(100, round(eval_score)), "official_credit": int(bucket.get("rule_compliance", 0)) >= 0}
    if arc_key == "general_internship":
        eval_score = (
            int(bucket.get("patrol_efficiency", 0)) * 3
            + int(bucket.get("mentor_trust", 0)) * 0.5
            + int(bucket.get("civilian_evacuations", 0)) * 6
        )
        return {"evaluation_score": min(100, round(eval_score))}
    if arc_key == "final_exams":
        written = int(bucket.get("written_score", 0))
        prac = min(100, (40 if bucket.get("practical_passed") else 0) + int(bucket.get("teacher_counterplay", 0)) * 3 + int(bucket.get("partner_synergy", 0)) * 3)
        return {"written_score": written, "practical_score": prac, "passed_both": written >= 50 and prac >= 50}
    if arc_key == "forest_kamino":
        rating = min(100, int(bucket.get("quirk_training_gains", 0)) * 0.5 + int(bucket.get("students_rescued", 0)) * 10 + int(bucket.get("villains_repelled", 0)) * 12 + int(bucket.get("kamino_impact", 0)) * 3)
        return {"camp_and_kamino_rating": round(rating)}
    if arc_key == "provisional_license":
        p1_passed = int(bucket.get("phase1_targets_eliminated", 0)) >= 2 and not bucket.get("phase1_eliminated_early")
        p2_score = max(0, min(100, 100 - int(bucket.get("phase2_deductions", 0)) + int(bucket.get("phase2_bonuses", 0))))
        return {"phase1_passed": p1_passed, "phase2_score": p2_score, "license_earned": p1_passed and p2_score >= 50}
    if arc_key == "remedial_course":
        return {
            "remedial_sessions_passed": int(bucket.get("remedial_sessions_passed", 0)),
            "cooperation_score": int(bucket.get("cooperation_score", 0)),
            "license_retest_passed": bool(bucket.get("license_retest_passed", False)),
        }
    if arc_key == "shie_hassaikai":
        raid = min(100, int(bucket.get("intel_gathered", 0)) * 3 + int(bucket.get("eri_protection_score", 0)) * 4 + int(bucket.get("combat_support_impact", 0)) * 3)
        return {"raid_contribution": raid}
    if arc_key == "school_festival":
        score = min(100, int(bucket.get("morale_contribution", 0)) * 4 + int(bucket.get("performance_or_logistics_score", 0)) * 4 + (20 if bucket.get("disruption_prevented") else 0))
        return {"festival_success_score": score}
    if arc_key == "joint_training":
        won = bool(bucket.get("match_won"))
        margin = int(bucket.get("opponents_captured", 0)) - int(bucket.get("teammates_lost", 0))
        score = max(0, min(100, (50 if won else 20) + margin * 8 + int(bucket.get("adaptation_bonus", 0)) * 3))
        return {"match_won": won, "tactical_score": score}
    if arc_key == "endeavor_agency":
        tempo = min(100, int(bucket.get("response_speed_score", 0)) * 4 + int(bucket.get("parallel_processing_mastery", 0)) * 0.4 + int(bucket.get("civilian_saves", 0)) * 5)
        return {"field_tempo_rating": round(tempo)}
    if arc_key == "war_arc":
        impact = max(0, min(100, int(bucket.get("evacuation_count", 0)) * 2 + int(bucket.get("frontline_hold_score", 0)) * 4 + int(bucket.get("plf_neutralized", 0)) * 8 + int(bucket.get("ally_saves", 0)) * 10 - int(bucket.get("exhaustion_strain", 0)) * 2))
        return {"war_impact_score": impact}
    if arc_key == "final_war":
        peak = min(100, int(bucket.get("alliance_coordination", 0)) * 3 + int(bucket.get("civilian_shelter_morale", 0)) * 2 + int(bucket.get("key_villain_disruption", 0)) * 3 + int(bucket.get("quirk_mastery_peak", 0)) * 0.2)
        return {"final_war_impact": round(peak)}
    return {"track_status": "Active Integration / Narrative Progression", "milestones_logged": len(bucket.get("milestones", []))}


def roll_ben_aspects(user_action: str, state: dict) -> dict:
    """
    Behind-the-scenes D100 rolls (1-100, higher is better) for Ben's social/charisma,
    strategy/planning, and tactical execution based on his innate personality & state.
    """
    player = state.get("player", {})
    ledger = state.get("active_scene_ledger", {})
    rels = state.get("relationships", {})

    action_lower = str(user_action or "").lower()
    npcs_lower = json.dumps(ledger.get("npcs_present", [])).lower()

    action_has_female = bool(FEMALE_KEYWORD_PATTERN.search(action_lower))
    action_has_male = bool(MALE_KEYWORD_PATTERN.search(action_lower))

    if action_has_female:
        talking_to_woman = True
    elif action_has_male:
        talking_to_woman = False
    else:
        talking_to_woman = bool(FEMALE_KEYWORD_PATTERN.search(npcs_lower))

    matched_rel_scores = [
        int(score) for npc, score in rels.items()
        if isinstance(score, int) and npc.lower() in action_lower
    ]
    if not matched_rel_scores:
        matched_rel_scores = [
            int(score) for npc, score in rels.items()
            if isinstance(score, int) and npc.lower() in npcs_lower
        ]
    rel_score = max(matched_rel_scores) if matched_rel_scores else 30

    # 1. Social / Charisma D100 (Slow-burn introvert; awkward around women)
    if talking_to_woman:
        if rel_score >= 81:
            soc_target = 45
        elif rel_score >= 51:
            soc_target = 65
        else:
            soc_target = 85  # High bar (85+) for smooth talk with unfamiliar/acquaintance women
        soc_context = "talking to a woman (slow-burn introvert awkwardness penalty)"
    else:
        soc_target = 40 if rel_score >= 51 else 65
        soc_context = "general social interaction (slow-burn introvert baseline)"

    soc_roll = random.randint(1, 100)
    if soc_roll >= soc_target:
        soc_tier = "SMOOTH_COMPOSED (Lands polite poise or dry humor cleanly; positive impression)"
    elif soc_roll >= soc_target - 25:
        soc_tier = "SLIGHTLY_AWKWARD (Stiff posture, overly literal, or pauses too long; mild comedic awkwardness)"
    elif soc_roll >= 20:
        soc_tier = "NOTICEABLY_AWKWARD (Fumbles phrasing, deadpan misfire, or stiff knee-bouncing; minor relationship friction)"
    else:
        soc_tier = "SOCIAL_TRAINWRECK (Comedically blunt, blanks out, or says the exact wrong literal thing; clear relationship dip)"

    # 2. Strategy & Planning D100 (Tactical mind bonus -> easier target)
    strain = int(player.get("sensory_strain", 0))
    stamina = int(player.get("stamina", 100))
    awakened = bool(player.get("quirk_awakened", False))

    strat_target = 30 + (10 if strain >= 50 else 0) - (10 if awakened else 0)
    strat_target = max(15, min(65, strat_target))
    strat_roll = random.randint(1, 100)
    if strat_roll >= 75:
        strat_tier = "BRILLIANT_READ (Spots optimal tactical angle, synergy, or hidden hazard)"
    elif strat_roll >= strat_target:
        strat_tier = "SOLID_PLAN (Sound, well-reasoned tactical approach)"
    else:
        strat_tier = "FLAWED_READ (Overthinks a detail or misses an unexpected variable)"

    # 3. Tactics / Execution D100 (Physical & Quirk execution)
    exec_target = 45 + (15 if stamina < 40 else 0) + (15 if strain >= 60 else 0) - (10 if awakened else 0)
    exec_target = max(20, min(85, exec_target))
    exec_roll = random.randint(1, 100)
    if exec_roll >= 80:
        exec_tier = "CLEAN_EXECUTION (Crisp, efficient, minimal wasted motion)"
    elif exec_roll >= exec_target:
        exec_tier = "SOLID_EXECUTION (Achieves objective with minor friction or effort)"
    elif exec_roll >= 20:
        exec_tier = "CONTESTED_MESSY (Blocked, clipped, or forced to improvise mid-move)"
    else:
        exec_tier = "BOTCHED_COUNTERED (Slips up, takes a hit, or suffers strain spike)"

    return {
        "social_charisma": {"roll": soc_roll, "needed": f"{soc_target}+", "context": soc_context, "outcome": soc_tier},
        "strategy_planning": {"roll": strat_roll, "needed": f"{strat_target}+", "outcome": strat_tier},
        "tactics_execution": {"roll": exec_roll, "needed": f"{exec_target}+", "outcome": exec_tier},
    }


def resolve_recovery_roll(player: dict, elapsed_minutes: float = 0.0, medical_care: bool = False) -> dict:
    """
    3-stage D100 recovery system:
    1) Severity roll (bounded by current health_status, injuries, stamina, and strain)
    2) Required Duration roll (scaled realistically in hours/days; medical care speeds up recovery
       while preserving any existing proportional healing progress)
    3) Amount Recovered roll (strictly gated by elapsed_minutes / required_hours so a 1-min break
       never magically heals days-long injuries or heavy exhaustion)
    """
    tracker = player.setdefault("recovery_tracker", copy.deepcopy(DEFAULT_RECOVERY_TRACKER))
    health = player.get("health_status", "Healthy")
    stamina = int(player.get("stamina", 100))
    strain = int(player.get("sensory_strain", 0))
    injuries = player.get("injuries", [])

    needs_recovery = (health != "Healthy") or bool(injuries) or stamina < 85 or strain > 25
    if not needs_recovery:
        tracker.update(copy.deepcopy(DEFAULT_RECOVERY_TRACKER))
        return {
            "active": False,
            "severity": "None",
            "required_hours": 0.0,
            "elapsed_hours": 0.0,
            "amount_pct": 0,
            "stamina_gain": 0,
            "strain_relief": 0,
            "fully_recovered": False,
        }

    # Stage 1: Severity D100
    sev_roll = random.randint(1, 100)
    if health == "Hospitalized":
        severity = "Critical (Hospital-Grade)" if sev_roll <= 70 else "Severe (Deep)"
    elif health == "Severely Injured":
        severity = "Severe (Deep)" if sev_roll <= 75 else "Critical (Hospital-Grade)" if sev_roll > 90 else "Moderate (Lingering)"
    elif health == "Minor Injuries" or injuries:
        severity = "Moderate (Lingering)" if sev_roll <= 60 else "Minor (Surface)"
    else:
        severity = "Minor (Fatigue / Strain)" if sev_roll <= 80 else "Moderate (Lingering)"

    # Stage 2: Duration D100 (preserve existing progress fraction if medical care starts mid-recovery)
    dur_roll = random.randint(1, 100)
    if not tracker.get("active") or tracker.get("severity") != severity or medical_care != tracker.get("medical_care", False):
        prev_fraction = 0.0
        if tracker.get("active") and tracker.get("severity") == severity:
            old_req = max(0.5, float(tracker.get("required_hours", 1.0)))
            prev_fraction = min(0.95, float(tracker.get("elapsed_hours", 0.0)) / old_req)

        if severity == "Critical (Hospital-Grade)":
            base_hours = 168 + (dur_roll / 100.0) * 336  # 7 to 21 days
        elif severity == "Severe (Deep)":
            base_hours = 72 + (dur_roll / 100.0) * 96    # 3 to 7 days
        elif severity == "Moderate (Lingering)":
            base_hours = 24 + (dur_roll / 100.0) * 48    # 1 to 3 days
        elif severity == "Minor (Surface)":
            base_hours = 4 + (dur_roll / 100.0) * 20     # 4 to 24 hours
        else:
            base_hours = 1 + (dur_roll / 100.0) * 7      # 1 to 8 hours

        if medical_care:
            base_hours *= 0.45  # Recovery Girl / hospital care accelerates healing

        tracker["active"] = True
        tracker["severity"] = severity
        tracker["required_hours"] = round(base_hours, 1)
        tracker["elapsed_hours"] = round(prev_fraction * base_hours, 2)
        tracker["medical_care"] = medical_care

    # Stage 3: Amount Recovered (strictly scaled to elapsed time vs. required duration + D100 quality)
    added_hours = max(0.0, float(elapsed_minutes) / 60.0)
    tracker["elapsed_hours"] = round(float(tracker.get("elapsed_hours", 0.0)) + added_hours, 2)
    req_hours = max(0.5, float(tracker.get("required_hours", 1.0)))

    amt_roll = random.randint(1, 100)
    quality_mult = 0.8 + (amt_roll / 100.0) * 0.4  # 0.8x to 1.2x based on D100 recovery quality
    time_fraction = min(1.0, (added_hours / req_hours) * quality_mult)
    total_progress_fraction = min(1.0, float(tracker["elapsed_hours"]) / req_hours)

    stamina_missing = max(0, 100 - stamina)
    stamina_gain = round(stamina_missing * time_fraction) if added_hours > 0 else 0
    strain_relief = round(strain * time_fraction) if added_hours > 0 else 0
    fully_recovered = total_progress_fraction >= 1.0
    final_elapsed = tracker["elapsed_hours"]

    note = (
        f"Severity Roll {sev_roll}: {severity} | Duration Roll {dur_roll}: {req_hours:.1f}h needed "
        f"({final_elapsed:.1f}h elapsed) | Amount Roll {amt_roll}: +{stamina_gain}% Stamina, -{strain_relief}% Strain"
    )
    if fully_recovered:
        tracker.update(copy.deepcopy(DEFAULT_RECOVERY_TRACKER))
    tracker["last_roll_note"] = note

    return {
        "active": not fully_recovered,
        "severity": severity,
        "severity_roll": sev_roll,
        "duration_roll": dur_roll,
        "required_hours": req_hours,
        "elapsed_hours": final_elapsed,
        "amount_roll": amt_roll,
        "progress_pct": round(total_progress_fraction * 100),
        "stamina_gain": stamina_gain,
        "strain_relief": strain_relief,
        "fully_recovered": fully_recovered,
        "medical_care": medical_care,
        "note": note,
    }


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


def resolve_awakening_roll(chance_pct: float) -> dict:
    """Roll-under D100 check (to 0.1% precision) for Bio-Web -> Threading awakening."""
    target = round(max(0.1, min(100.0, float(chance_pct))), 1)
    roll = round(random.randint(1, 1000) / 10.0, 1)
    return {"roll": roll, "target": target, "awakened": roll <= target}


def _make_snapshot(state):
    return copy.deepcopy({k: v for k, v in state.items() if k != "lorebook"})


def _restore_from_snapshot(snap, current_lorebook):
    restored = copy.deepcopy(snap)
    restored["lorebook"] = copy.deepcopy(current_lorebook)
    return _ensure_state_defaults(restored)


def _rewind_state_to_latest_snapshot(messages, current_lorebook, fallback_state):
    for msg in reversed(messages):
        snap = msg.get("state_snapshot")
        if snap:
            return _restore_from_snapshot(snap, current_lorebook)
    return copy.deepcopy(fallback_state)


def _ensure_state_defaults(state):
    p = state.setdefault("player", {})
    p.setdefault("age", 15)
    p.setdefault("hero_alias", "Undecided (chosen alongside Class 1-A during the Hero Name Presentation following the U.A. Sports Festival)")
    p.setdefault("planned_hero_alias", "Sanctus")
    p.setdefault("middle_school", "Aldera Junior High (transferred for 3rd year; separate class from Bakugo and Midoriya)")
    p.setdefault("first_year_ua_schedule", copy.deepcopy(DEFAULT_FIRST_YEAR_UA_SCHEDULE))
    p["quirk"] = "Bio-Web (Emitter / Sensory) -> Threading"
    if "Bio-Field" in str(p.get("quirk_stage", "")):
        p["quirk_stage"] = p["quirk_stage"].replace("Bio-Field", "Bio-Web")
    p.setdefault("quirk_stage", "Pre-Awakening (Bio-Web)")
    if p.get("sensory_mode") == "Breathing Mode (50-100m Passive)":
        p["sensory_mode"] = SENSORY_MODE_OPTIONS[0]
    elif p.get("sensory_mode") == "Spotlight Mode (10-20m Selective Focus)":
        p["sensory_mode"] = SENSORY_MODE_OPTIONS[1]
    p.setdefault("sensory_mode", SENSORY_MODE_OPTIONS[0])
    p.setdefault("sensory_strain", 0)
    p.setdefault("stamina", 100)
    p.setdefault("environment_noise_glare", SENSORY_ENVIRONMENT_OPTIONS[1])
    p.setdefault("wearing_lenses", True)
    p.setdefault("quirk_awakened", False)
    p["awakening_chance"] = round(float(p.get("awakening_chance", DEFAULT_AWAKENING_CHANCE)), 1)
    p.setdefault("exam_results_revealed", False)
    p.setdefault("scene_location", "U.A. High — Main Gate (Written Exam Check-In)")
    p.setdefault("health_status", "Healthy")
    p.setdefault("injuries", [])
    p.setdefault("exam_losses_log", [])
    p.setdefault("recovery_tracker", copy.deepcopy(DEFAULT_RECOVERY_TRACKER))
    p.setdefault("current_outfit", "middle_school_uniform")
    p.setdefault("current_arc_order", 1)
    p.setdefault("current_arc_name", "UA Entrance Exam Arc (February 26 / Results March 5)")
    p.setdefault("calendar", copy.deepcopy(DEFAULT_CALENDAR))

    gs = state.setdefault("game_state", copy.deepcopy(DEFAULT_GAME_STATE))
    gs.setdefault("current_arc_order", p.get("current_arc_order", 1))
    gs.setdefault("current_arc_name", p.get("current_arc_name", "UA Entrance Exam Arc (February 26 / Results March 5)"))
    if gs.get("enrollment_status") not in ENROLLMENT_STATUSES:
        gs["enrollment_status"] = "APPLICANT"

    p["current_arc_order"] = gs["current_arc_order"]
    p["current_arc_name"] = gs["current_arc_name"]

    am = state.setdefault("arc_metrics", copy.deepcopy(DEFAULT_ARC_METRICS))
    am.setdefault("villain_points", 0)
    am.setdefault("rescue_points", 0)
    am.setdefault("rescue_events", [])
    am.setdefault("stamina_status", f"{p.get('stamina', 100)}% (Fresh)")
    am.setdefault("notable_plays", [])
    am.setdefault("arc_scores", {})
    active_arc = get_active_arc(state, gs["current_arc_order"])
    get_arc_score_bucket(am, gs["current_arc_order"], active_arc)

    state.setdefault("relationships", {})
    state.setdefault("memory_log", [])
    state.setdefault("story_so_far", "")
    state.setdefault("active_scene_ledger", copy.deepcopy(DEFAULT_SCENE_LEDGER))
    state.setdefault("canon_divergence_log", [])
    return state


def load_template():
    with open(_get_template_path(), "r", encoding="utf-8") as f:
        state = json.load(f)
    state["game_state"] = copy.deepcopy(DEFAULT_GAME_STATE)
    state["arc_metrics"] = copy.deepcopy(DEFAULT_ARC_METRICS)
    state["relationships"] = {}
    state["memory_log"] = []
    state["story_so_far"] = ""
    state["active_scene_ledger"] = copy.deepcopy(DEFAULT_SCENE_LEDGER)
    state["canon_divergence_log"] = []

    exam_arc = next(
        (e for e in state.get("lorebook", []) if "entrance exam" in str(e.get("title", "")).lower()),
        None
    )
    start_order = exam_arc["arc_order"] if exam_arc else 1
    start_title = exam_arc["title"] if exam_arc else "UA Entrance Exam Arc (February 26 / Results March 5)"
    state["game_state"]["current_arc_order"] = start_order
    state["game_state"]["current_arc_name"] = start_title

    p = state["player"]
    p["age"] = 15
    p["hero_alias"] = "Undecided (chosen alongside Class 1-A during the Hero Name Presentation following the U.A. Sports Festival)"
    p["planned_hero_alias"] = "Sanctus"
    p["quirk"] = "Bio-Web (Emitter / Sensory) -> Threading"
    p["quirk_stage"] = "Pre-Awakening (Bio-Web)"
    p["sensory_mode"] = SENSORY_MODE_OPTIONS[0]
    p["sensory_strain"] = 0
    p["stamina"] = 100
    p["environment_noise_glare"] = SENSORY_ENVIRONMENT_OPTIONS[1]
    p["wearing_lenses"] = True
    p["quirk_awakened"] = False
    p["awakening_chance"] = DEFAULT_AWAKENING_CHANCE
    p["exam_results_revealed"] = False
    p["scene_location"] = "U.A. High — Main Gate (Written Exam Check-In)"
    p["health_status"] = "Healthy"
    p["injuries"] = []
    p["exam_losses_log"] = []
    p["recovery_tracker"] = copy.deepcopy(DEFAULT_RECOVERY_TRACKER)
    p["current_outfit"] = "middle_school_uniform"
    p["current_arc_order"] = start_order
    p["current_arc_name"] = start_title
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
            "Your Bio-Web hums quietly in passive Breathing Mode, registering the scattered static and steady movement of the crowd around you. "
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
    st.session_state.last_awakening_roll = None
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
    st.session_state.last_awakening_roll = None
    st.session_state.undo_history = []
    st.session_state.redo_history = []


def sync_slot_with_template(slot_name, current_state, messages):
    fresh = load_template()
    p_fresh = fresh["player"]
    p_cur = current_state.get("player", {})

    progress_keys = [
        "age", "hero_alias", "quirk_stage", "sensory_mode", "sensory_strain",
        "stamina", "environment_noise_glare", "wearing_lenses", "quirk_awakened",
        "awakening_chance", "exam_results_revealed", "scene_location", "health_status",
        "injuries", "exam_losses_log", "recovery_tracker", "current_outfit",
        "current_arc_order", "current_arc_name", "calendar"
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


def get_biofield_progression(player, state: dict | None = None):
    awakened = player.get("quirk_awakened", False)
    arc_order = int(player.get("current_arc_order", 1))
    arc_title = str(player.get("current_arc_name", "")).lower()
    if state:
        arc = get_active_arc(state, arc_order)
        if arc and arc.get("title"):
            arc_title = str(arc["title"]).lower()

    is_late_war = any(k in arc_title for k in ("paranormal liberation", "war", "final", "dark hero", "coffin"))
    is_mid_plus = any(k in arc_title for k in (
        "internship", "hosu", "stain", "final exam", "forest", "kamino",
        "provisional", "license", "shie hassaikai", "school festival",
        "joint training", "endeavor"
    ))

    if awakened:
        player["quirk_stage"] = "Awakened (Threading)"
        if is_late_war:
            mastery_note = "Seasoned Awakened Mastery — effortless multi-target threading & low-cost Arc-Step bursts"
        elif is_mid_plus:
            mastery_note = "Developing Awakened Mastery — smoother filament routing & cleaner Arc-Step control"
        else:
            mastery_note = "Early Awakened Mastery — insulated filaments eliminate density headaches; refining multi-thread control & Arc-Step efficiency"
        target_cap = f"Unlimited selective target locking ({mastery_note})"
        capabilities = [
            "50–100m Passive Perimeter (Breathing Mode — Loose Early-Warning Ping)",
            "Sensory Isolation (Insulates Threads & Mutes Static; Severely Mitigates Headaches)",
            "Pinpoint Vector Tracking (Exact Thread Pinpointing; Detects Outer Perimeter of Insulated Blind Spots)",
            "Electrostatic Surface Adhesion (Spider-Grip) & Purely Unarmed Hand-to-Hand",
            "Bio-Electrical Arc-Step (Stamina-Driven Straight-Line Launch; Scales 10–20m up to 50m with Training)"
        ]
        drawback_note = (
            "Threading is awakened, so pre-awakening target-density limits no longer matter—sensory noise/glare and target density "
            "are filtered cleanly inside 10–20m. Progression now simply improves his control over Threading and Arc-Step stamina efficiency."
        )
    else:
        player["quirk_stage"] = "Pre-Awakening (Bio-Web)"
        if is_late_war:
            target_cap = "Base ~10–12 active targets/bots in 10–20m (not a fixed cap; Awakening still possible anytime)"
        elif is_mid_plus:
            target_cap = "Base ~6–8 active targets/bots in 10–20m (not a fixed cap; Awakening still possible anytime)"
        else:
            target_cap = "Base ~3–4 active targets/bots in 10–20m (not a fixed cap; Awakening still possible anytime)"
        capabilities = [
            "50–100m Passive Perimeter (Breathing Mode — Unshielded 3D Web; Loose/Blurry Early-Warning Ping Only)",
            "10–20m Selective Focus (Spotlight Mode — General Nearby Target Locations; Unfiltered Static Flood)",
            "Electrostatic Surface Adhesion (Spider-Grip — Wall/Ceiling Cling & Floor Footing Anchor)",
            "Purely Unarmed Combat (Left-Handed Counter-Striking, Joint Locks, Leverage & Weak-Point Targeting)",
            "Involuntary Static Micro-Pulse (Danger Pre-Load)"
        ]
        drawback_note = (
            f"Density-based strain (NOT usage-based; base progression, not a fixed metric): {target_cap} with 0 headache, "
            "growing organically with training/adaptation. Cranial pressure headaches & chest tightness trigger ONLY when active bots/targets "
            "or chaotic noise/glare exceed his current tolerance, and Quirk Awakening (Threading) can still happen anytime."
        )
    return player["quirk_stage"], capabilities, drawback_note, target_cap


def _filter_lore_for_turn(state, allow_rescue_reveal: bool = False):
    """Filter lorebook entries up to current arc and strip unrevealed hidden_twists for Fog of War."""
    cur_order = state["game_state"].get("current_arc_order", 1)
    div_text = " ".join(str(x) for x in state.get("canon_divergence_log", [])).lower()
    filtered = []
    for entry in state.get("lorebook", []):
        ao = entry.get("arc_order", 0)
        if ao <= cur_order:
            if ao <= 0 or ao >= cur_order - 1 or entry.get("title", "").lower() in div_text:
                sanitized = {k: v for k, v in entry.items() if k != "hidden_twists"}
                if is_entrance_exam_arc(state) and not allow_rescue_reveal:
                    for field in ("ben_integration", "divergence_boundaries", "offscreen_canon"):
                        if field in sanitized and isinstance(sanitized[field], str):
                            sanitized[field] = _redact_rescue_spoilers(sanitized[field])
                filtered.append(sanitized)
    return filtered


def _filter_voices_for_turn(state, convo):
    ledger = state.get("active_scene_ledger", {})
    haystack = (
        json.dumps(ledger) + " " +
        " ".join(m.get("content", "") for m in convo[-6:])
    ).lower()
    active_voices = {}
    for name, profile in CANON_CHARACTER_VOICES.items():
        aliases = CHARACTER_ALIASES.get(name, [name.lower()])
        if any(alias in haystack for alias in aliases):
            active_voices[name] = profile
    return active_voices


def _build_live_constraints(state, last_user_action: str = ""):
    player = state["player"]
    gs = state["game_state"]
    metrics = state["arc_metrics"]
    ledger = state.get("active_scene_ledger", DEFAULT_SCENE_LEDGER)
    cal = player.get("calendar", DEFAULT_CALENDAR)
    arc_order = int(gs.get("current_arc_order", 1))
    arc = get_active_arc(state, arc_order) or {}
    arc_profile = get_arc_profile(arc, arc_order)
    arc_outcome = calculate_arc_outcome(arc_order, metrics, arc)
    rec = player.get("recovery_tracker", DEFAULT_RECOVERY_TRACKER)
    results_revealed = is_exam_results_revealed(state, last_user_action)
    earned_rescue_pts = int(arc_outcome.get("rescue_points", 0)) > 0

    safe_arc_outcome = copy.deepcopy(arc_outcome)
    if is_entrance_exam_arc(state) and (not results_revealed or not earned_rescue_pts):
        safe_arc_outcome.pop("rescue_points", None)
        safe_arc_outcome.pop("practical_total", None)

    quirk_stage, capabilities, drawback_note, target_cap = get_biofield_progression(player, state)
    strain = player.get("sensory_strain", 0)
    stamina = player.get("stamina", 100)
    awakening_chance = round(float(player.get("awakening_chance", DEFAULT_AWAKENING_CHANCE)), 1)
    lenses_str = "Wearing -1.0 lenses" if player.get("wearing_lenses", True) else "NO lenses (slight distance blur beyond 10–20m unless using Spotlight Mode)"
    injuries = ", ".join(player.get("injuries", [])) or "None"
    npcs = ", ".join(str(x) for x in ledger.get("npcs_present", [])) or "None listed"

    rec_str = (
        f"ACTIVE ({rec.get('severity')}, {rec.get('elapsed_hours', 0)}/{rec.get('required_hours', 0)}h elapsed, Medical Care={rec.get('medical_care', False)})"
        if rec.get("active") else "None needed"
    )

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

    if is_entrance_exam_arc(state):
        if results_revealed:
            if earned_rescue_pts:
                rescue_reveal_rule = (
                    "Because Ben earned Rescue Points (> 0), the hologram teacher NOW reveals the hidden Rescue Points evaluation "
                    "for the first time, announcing his exact villain_points, rescue_points, practical_total, and written_score."
                )
            else:
                rescue_reveal_rule = (
                    "Ben earned 0 Rescue Points, so DO NOT reveal, mention, or hint at Rescue Points at all—announce ONLY his "
                    "villain_points and written_score."
                )
            exam_lock = (
                "\n- Entrance Exam Results Hologram (NOW UNLOCKED): Ben is opening his March 5 U.A. results envelope. "
                "Inside MUST be a canon circular holographic projector disc projecting a main U.A. teacher (Hound Dog, Present Mic, Aizawa, Midnight, All Might, or Principal Nezu) "
                f"announcing his exact Python-calculated results: {json.dumps(safe_arc_outcome)}. {rescue_reveal_rule} "
                "If passed=true, welcome him into U.A.'s brand-new, first-ever Integration Program (created specifically for this school year; never done before), "
                "or announce General Studies fallback / rejection if passed=false."
            )
        else:
            exam_lock = (
                "\n- Entrance Exam Schedule & Strict Fog-of-War Lock: Written Exam (09:00–10:30) MUST happen FIRST. Next, Present Mic's 10:45 Main Auditorium briefing MUST be played out on-screen with his canon beats—his radio-DJ call-and-response intro into dead silence, the 10-minute mock urban battle rules, the 1-point/2-point/3-point faux villains and rule against attacking examinees, a stiff bespectacled examinee (do NOT name Iida or Midoriya—Ben does not know them) interrupting about the 4th bot on the printout and scolding a muttering green-haired examinee, Present Mic explaining the 0-point arena obstacle meant to be avoided, and his closing send-off—before routing Ben to Battle Center C (11:30) with original examinees ONLY (NEVER Battle Center A or B, NEVER with Midoriya, Bakugo, Uraraka, or Iida). "
                "ABSOLUTE SPOILER LOCK: NEVER mention, hint at, or imply any hidden scoring system or secondary points (including Rescue Points) before the March 5 results hologram."
            )
    else:
        exam_lock = ""

    school_schedule_note = (
        "\n- First-Year U.A. Baseline Schedule (Mon–Fri) & Brand-New Pilot Program: The Integration Program is a brand-new, first-ever pilot program created specifically for this school year—it has NEVER been done before (no upperclassmen, alumni, or prior cohorts). "
        "Follow `first_year_ua_schedule` in `PLAYER PROFILE & STATE` for normal school days (08:25–08:40 Morning Homeroom with Hound Dog, Periods 1–4 shared academics, 12:35–13:25 Lunch Break at Lunch Rush Cafeteria, 13:25–15:15 Periods 5 & 6 Department Split [Ben: Hero Course/Ground Beta; Liam: Support Studio w/ Power Loader; Hana: General Studies], 15:20–15:40 Dismissal with Hound Dog) unless a specific canon arc event overrides that day."
        if status in ("INTEGRATION_HERO", "GENERAL_STUDIES_FALLBACK") else ""
    )

    ben_int_text = arc.get("ben_integration", "N/A")
    div_bound_text = arc.get("divergence_boundaries", "N/A")
    improv_text = arc_profile["improv_rules"]
    if is_entrance_exam_arc(state) and (not results_revealed or not earned_rescue_pts):
        ben_int_text = _redact_rescue_spoilers(ben_int_text)
        div_bound_text = _redact_rescue_spoilers(div_bound_text)
        improv_text = re.sub(r"\band\s+silent\s+rescue_events\b", "", improv_text, flags=re.IGNORECASE)
        improv_text = _redact_rescue_spoilers(improv_text)

    return (
        f"[LIVE CONSTRAINTS]\n"
        f"- Enrollment Status: {status}{status_override}\n"
        f"- Active Arc: [{arc.get('arc_order', arc_order)}] {arc.get('title', gs.get('current_arc_name', ''))} | Track Mode: {arc.get('track_mode', 'SEPARATE')}\n"
        f"- Canon Anchors (Default Timeline): {arc_profile['canon_anchors']}\n"
        f"- Arc Improvisation & Branching Rules: {improv_text}\n"
        f"- Python-Calculated Arc Outcome (Authoritative): {json.dumps(safe_arc_outcome)}\n"
        f"- Off-Screen Canon (WITHOUT Ben): {arc.get('offscreen_canon', 'N/A')}\n"
        f"- Ben's Integration Track (WITH Ben): {ben_int_text}\n"
        f"- Small Canon & Continuity Beats: {arc.get('small_canon_beats', 'Follow canon day-to-day U.A. continuity naturally.')}\n"
        f"- Canon & Outcome Rules: {div_bound_text}\n"
        f"- Clock & Place: {cal['month']} {cal['day']} · {cal['time']} (Day {cal['day_counter']}) | {player.get('scene_location', ledger.get('location'))} | Outfit: {player.get('current_outfit')}\n"
        f"- Physical State: Health={player.get('health_status')} | Injuries={injuries} | Stamina={stamina}% ({metrics.get('stamina_status', 'Fresh')}) | {lenses_str}\n"
        f"- Recovery Status: {rec_str}\n"
        f"- Quirk State: {quirk_stage} | Mode={player.get('sensory_mode')} | Environment={player.get('environment_noise_glare')} | Sensory Strain={strain}% | Awakening Chance={awakening_chance:.1f}%\n"
        f"- Clean Target Tolerance: {target_cap} ({drawback_note})\n"
        f"- Active Bio-Web Capabilities: {', '.join(capabilities)}\n"
        f"- Arc Metrics: Villain Points={metrics.get('villain_points', 0)}\n"
        f"- Active Scene Ledger: NPCs Present=[{npcs}] | Threats/Goals={ledger.get('immediate_threats_or_goals', 'None')}{exam_lock}{school_schedule_note}"
    )


def _compress_memory_log(provider, api_key, model_name, existing_summary, oldest_entries):
    client = _make_client(provider, api_key)
    auditor_model = _get_auditor_model(model_name, provider)
    prompt = (
        "Merge the existing story summary and the oldest memory log entries into one concise, grounded 4–6 sentence summary. "
        "Preserve all NPC names, relationship dynamics/tension, promises, injuries, exam results, unresolved hooks, and direct canon divergences. Output ONLY the summary text.\n\n"
        f"EXISTING SUMMARY:\n{existing_summary or 'None'}\n\n"
        f"OLDEST MEMORIES TO FOLD IN:\n{json.dumps(oldest_entries)}"
    )
    try:
        summary = _chat_complete_text(
            client,
            provider,
            auditor_model,
            [{"role": "user", "content": prompt}],
            temperature=0.2
        )
        if summary:
            return summary
    except Exception:
        pass
    fallback_addition = " ".join(oldest_entries)
    return (existing_summary + " " + fallback_addition).strip()


def _run_state_auditor(client, provider, model_name, state, arc_index, user_action, narrative, hidden_rolls=None):
    player = state["player"]
    gs = state["game_state"]
    metrics = state["arc_metrics"]
    arc_order = int(gs.get("current_arc_order", 1))
    active_arc = get_active_arc(state, arc_order)
    current_arc_bucket = get_arc_score_bucket(metrics, arc_order, active_arc)
    arc_outcome_full = calculate_arc_outcome(arc_order, metrics, active_arc)
    _, _, _, target_cap = get_biofield_progression(player, state)
    auditor_model = _get_auditor_model(model_name, provider)

    auditor_prompt = f"""
You are the strict State Accountant for a My Hero Academia RPG.
Read the PREVIOUS STATE, the PLAYER ACTION, the HIDDEN D100 ROLLS, and the NEW SCENE NARRATIVE that just happened, and output ONLY a valid JSON object representing the exact state updates. Do NOT include narrative prose or markdown outside the JSON.

PREVIOUS GAME STATE: {json.dumps(gs)}
PREVIOUS ARC METRICS: {json.dumps(metrics)}
CURRENT ARC ({arc_order} - {get_arc_profile(active_arc, arc_order)['key']}) BUCKET: {json.dumps(current_arc_bucket)}
FULL PYTHON ARC OUTCOME (INCLUDING HIDDEN METRICS): {json.dumps(arc_outcome_full)}
ACTIVE ARC HIDDEN TWISTS (FOR SILENT SCORING ONLY): {active_arc.get('hidden_twists', 'None') if isinstance(active_arc, dict) else 'None'}
ACTIVE ARC COMBAT/TRAINING INTENSITY PROFILE: {active_arc.get('combat_training_intensity', 'Moderate') if isinstance(active_arc, dict) else 'Moderate'}
PREVIOUS PLAYER STATE: {json.dumps(player)}
PREVIOUS ACTIVE SCENE LEDGER: {json.dumps(state.get('active_scene_ledger', DEFAULT_SCENE_LEDGER))}
PREVIOUS RELATIONSHIPS: {json.dumps(state['relationships'])}
HIDDEN D100 ROLLS THIS TURN: {json.dumps(hidden_rolls or {})}
ARC INDEX: {json.dumps(arc_index)}
CURRENT CLEAN TARGET TOLERANCE (BASE PROGRESSION): {target_cap}
VALID OUTFITS: {json.dumps(list(player['wardrobe'].keys()))}
VALID SENSORY MODES: {json.dumps(SENSORY_MODE_OPTIONS)}
VALID ENVIRONMENTS: {json.dumps(SENSORY_ENVIRONMENT_OPTIONS)}
VALID ENROLLMENT STATUSES: {json.dumps(ENROLLMENT_STATUSES)}

RULES:
- `sensory_mode`: Must match one of VALID SENSORY MODES:
  - Keep `"Breathing Mode (50–100m Passive)"` whenever Ben is walking, talking, sitting in class, eating, or relying on passive background awareness/involuntary static, and return to `"Breathing Mode (50–100m Passive)"` once a focused scan or drill ends.
  - Set `"Spotlight Mode (10–20m Selective Focus)"` ONLY when Ben actively narrows his focus into his 10–20m higher-detail sensory mode (to resolve crisp 3D spatial contours, bypass his `-1.0` visual blur, track micro-movements, or focus in combat/drills).
  - Set `"Threading (Awakened)"` only if `quirk_awakened` is true.
- `spotlight_activated_this_turn`: Boolean (`true` ONLY if Ben explicitly turns on or actively uses his 10–20m `Spotlight Mode (10–20m Selective Focus)` in his action/dialogue this turn; `false` if he stays in passive `Breathing Mode (50–100m Passive)`, does not explicitly use Spotlight Mode, or only feels an involuntary static pulse).
- `environment_noise_glare`: Must match one of VALID ENVIRONMENTS based on the current scene's noise and glare.
- `sensory_strain_change`: Integer delta (-100 to +100). IMPORTANT:
  - If `quirk_awakened` is true, pre-awakening target-density caps no longer matter: sensory cross-talk inside 10–20m is filtered cleanly (`0` headache strain), and progression shifts to smoother Threading control and Arc-Step stamina efficiency.
  - Pre-awakening, simply using Spotlight Mode (10–20m) does NOT cause strain (`0` change) when active bots/targets/combatants are within his tolerance ({target_cap} — treat this as a baseline progression, NOT a rigid fixed metric, accounting for recent training/adaptation). Only increase (`+5` to `+25`) when active bots/targets or multi-source chaos/noise/glare clearly exceed his current tolerance; if resting/recovering, keep `sensory_strain_change <= 0` (Python's duration-based recovery roller handles realistic gradual recovery).
- `stamina_change`: Integer delta (-100 to +100) for physical exertion (-5 to -25). Do NOT grant huge instant stamina recovery for short breaks; Python's duration-based recovery roller calculates realistic recovery from `seconds_elapsed` / `time_update` and `medical_care`.
- `is_resting_or_recovering`: Boolean (`true` if Ben is resting, sleeping, catching his breath, or receiving medical care in this scene; `false` otherwise).
- `medical_care_present`: Boolean (`true` if Recovery Girl, a nurse, hospital, or proper first aid/medical treatment is actively treating Ben; `false` otherwise).
- `stamina_status`: Short label summarizing current stamina/condition (e.g., "100% (Fresh)", "75% (Winded)", "40% (Cranial Pressure)").
- `scenario_intensity`: Must match the active scene and the arc's `COMBAT/TRAINING INTENSITY PROFILE` (`"none"`, `"low"`, `"moderate"`, or `"intense"`):
  - `"none"`: Routine dialogue, walking, written exams, normal classroom lectures, meals, or rest (0% bonus; builds +1.0% only if Spotlight Mode is active; does NOT roll D100).
  - `"low"`: Light Quirk practice, baseline fitness evaluations, brief sensory scans/drills, or tense non-violent standoffs (+1.0% Awakening buildup if Spotlight Mode is active; does NOT roll D100 unless Ben is injured).
  - `"moderate"`: Controlled combat or practical exam skirmishes (1P/2P/3P bots, Battle Trials, Cavalry Battle, rescue drills, standard patrols) with moderate injury risk (+2.5% Awakening buildup if Spotlight Mode is active; does NOT roll D100 unless Ben takes an injury).
  - `"intense"`: Intense, high-stakes combat (real villain ambushes like U.S.J., Stain/Nomu, Vanguard Action Squad, Overhaul, War Arcs; life-or-death Zero-Pointer rescues; or all-out combat vs. Pro Heroes/top rivals) (+10.0% Awakening gain; triggers a D100 Awakening roll ONLY if ALL THREE are present: Spotlight Mode is explicitly active, the scene is intense combat, AND Ben is severely injured).
- `villain_points_delta`: Integer villain points earned in this scene during practical exams/evaluations (0 if none).
- `rescue_events_added`: For Entrance Exam rescues, list of dicts for each distinct rescue Ben performed in this scene (else null or `[]`). Each dict MUST use:
  - `"tier"`: `"MINOR"` (minor assist/warning), `"DEFENSE"` (blocked/deflected an attack on an examinee), `"CRITICAL"` (saved examinee from major/incapacitating hit or rubble), or `"APEX"` (Zero-Pointer / life-saving intervention).
  - `"sacrifice"`: `"IN_STRIDE"` (no lost momentum), `"ABORTED_KILL"` (gave up a clean villain-bot kill to rescue), or `"ZERO_SCORE_FOCUS"` (pure rescue focus with 0 villain points).
  - `"risk"`: `"SAFE"` (no danger), `"HAZARD"` (entered active danger zone), or `"INJURY"` (took damage/strain while rescuing).
- `rescue_points_delta`: Integer rescue points delta ONLY for non-Entrance-Exam arcs (keep `0` during Entrance Exam when using `rescue_events_added`, as Python computes the exact score automatically).
- `arc_metrics_patch`: Optional dict updating keys in CURRENT ARC BUCKET (e.g., `{{"written_score": 84}}` in Entrance Exam/Final Exams, `{{"obstacle_race_rank": 12, "pro_hero_scout_interest": 35}}` in Sports Festival, `{{"phase1_targets_eliminated": 2, "phase2_deductions": 10}}` in Provisional License). Only include keys that changed in this scene; use `null` if unchanged.
- `new_divergence`: Concise 1-sentence string ONLY if Ben's direct choices, actions, or interactions actively altered an established canon event or canon character outcome (NEVER log routine Battle Center C fights, normal Integration Homeroom classes, or unprompted world drift; else `null`).
- `notable_play`: Short 1-line summary if Ben pulled off a notable tactical play in this scene (else null).
- `exam_results_revealed`: Boolean (`true` once U.A.'s March 5 holographic results disc has played and announced Ben's Entrance Exam scores; keep `false` prior to that scene).
- `enrollment_status`: Update ONLY if an official U.A. admission/transfer decision occurred in this scene (`INTEGRATION_HERO`, `GENERAL_STUDIES_FALLBACK`, or `REJECTED_ALT_SCHOOL`), otherwise keep current status.
- `seconds_elapsed`: Exact seconds passed during this scene (e.g., 10-30 for a quick combat exchange, 300 for 5 minutes, 600 for the 10-minute practical exam, 3600 for 1 hour, 5400 for the 90-minute written exam). Set `time_update` ONLY for multi-day/timeskip jumps.
- `time_update` & `arc_order` (CRITICAL FOR GAP-FILLING & ARC TRANSITIONS across all 38 lorebook entries):
  - Whenever the narrative skips to a new day, week, or scheduled event (e.g., Mar 5 Acceptance Hologram, Apr 7 Orientation/Quirk Apprehension, Apr 8 Battle Trial, Apr 9 Reporters/Alarm, Apr 17 USJ, May 6 Sports Festival, May 9 Hero Names, May 13–19 Internships, Jul 1–5 Final Exams, Jul 7 Mall, Aug 2–4 Forest Camp, Aug 7 Kamino, Aug 20 Dorm Move-In, Sep 1 Provisional License, Nov 9 School Festival, Nov 29–30 Joint Training, Dec 14–23 Nabu Island, Jan 1–11 Work-Studies, Mar 28 PLF War, May 9 Final War, etc.), ALWAYS set `time_update` with the exact new `month`, `day`, `time`, and incremented `day_counter`.
  - Advance `arc_order` to the matching `arc_order` in `ARC INDEX` as soon as the current arc finishes and the narrative enters the next arc's event or preparation window (respecting `CONDITIONAL` prerequisites). Keep `arc_order` on the current arc during normal in-between school/training days until the next arc begins.
- `active_scene_ledger`: Always update `location`, `exact_time`, `outfit_worn`, `npcs_present` (list of NPCs currently physically in the scene with stance/condition), and `immediate_threats_or_goals`.
- `health_status`: Must be one of "Healthy", "Minor Injuries", "Severely Injured", "Hospitalized", "Deceased".
- `relationship_updates`: Dict of `"Character Name": integer_0_to_100` for any NPCs whose relationship shifted or who were newly met (start neutral/polite acquaintances around 25–35, disliked/hostile NPCs at 0–20, warm friends at 51–80, inner circle at 81–100; reflect `social_charisma` roll outcomes—low awkward rolls should dip or stall trust, smooth rolls boost it; else null).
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
  "exam_results_revealed": {str(player.get('exam_results_revealed', False)).lower()},
  "enrollment_status": "{gs['enrollment_status']}",
  "outfit": "{player['current_outfit']}",
  "sensory_mode": "{player.get('sensory_mode', SENSORY_MODE_OPTIONS[0])}",
  "spotlight_activated_this_turn": false,
  "environment_noise_glare": "{player.get('environment_noise_glare', SENSORY_ENVIRONMENT_OPTIONS[1])}",
  "wearing_lenses": {str(player.get('wearing_lenses', True)).lower()},
  "sensory_strain_change": 0,
  "stamina_change": 0,
  "is_resting_or_recovering": false,
  "medical_care_present": false,
  "stamina_status": "{metrics.get('stamina_status', '100% (Fresh)')}",
  "scenario_intensity": "none",
  "villain_points_delta": 0,
  "rescue_events_added": null,
  "rescue_points_delta": 0,
  "arc_metrics_patch": null,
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
            {"role": "user", "content": audit_user_msg if attempt == 0 else audit_user_msg + "\n\nCRITICAL: Output ONLY valid JSON."}
        ]
        try:
            raw_audit = _chat_complete_text(
                client,
                provider,
                auditor_model,
                msgs,
                temperature=0.0,
                json_mode=True
            )
            match = re.search(r"\{.*\}", raw_audit, re.DOTALL)
            if match:
                parsed = json.loads(match.group(0))
                if isinstance(parsed, dict):
                    return parsed.get("state_audit", parsed)
        except Exception:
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


def generate_ben_action(provider, api_key, model_name, state):
    player = state["player"]
    client = _make_client(provider, api_key)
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
- Match Ben's exact personality & speech: Melancholic-Phlegmatic ("Old Soul"), grounded, stoic, calm/gentle exterior with rigid moral convictions; plain-spoken everyday words (occasional accidental word-blend/portmanteau when speaking fast, treated casually); stoic understatement/litotes on effort or pain ("it was fine", "a little warm"); graceful evasion ("never mind", "I don't know", or a joke) on half-formed casual topics vs. sharp Debate-Triggered Clarity on settled moral stakes; single-thread focus when working/fighting; slouched off-duty, restless knee-bouncing if forced stiffly upright.
- Respect his Japanese dynamics: understands nuanced spoken Japanese well (subtext, tone, fast dialogue) and speaks sparingly and deliberately in short, simple, plain-spoken sentences (speaking effortlessly in English with English speakers).
- Humor & Confrontation Matrix: Self-amusing deadpan that slips under the radar; flips into straight-faced Hyperbolic Moral Satire ("cesspool of sin") for things he opposes on principle; multi-day running callbacks; corrective wit instead of lecturing. Tier 1 Close Allies = calls out mistakes directly/honestly (behavior, not character); Tier 2 Acquaintances = quiet restraint unless asked; Tier 3 Zero-Stakes Strangers = blunt, unfiltered assessment.
- Match Ben's Relationship-Scale Demeanor toward whoever is in the scene:
  - 0–20: Cold & strictly civil—zero warmth, fake laughs, or small talk; dry, effortless jab in a light tone if provoked.
  - 21–50 (and newly met strangers): Respectfully civil & guarded—polite, occasional dry one-liner or flat 'Nope', not personally open.
  - 51–80: Warm & observant—smiles at his own jokes, teases lightly, wraps advice in humor, still not 100% open on deep personal topics unless serious.
  - 81–100: Completely open & lively—full deadpan trickster mode, long-con jokes, effortless banter, and earnest depth when it counts.
- Respect his Bio-Web sensory limits (50–100m Breathing Mode, 10–20m Spotlight Mode bypassing his -1.0 visual blur; zero headache on 1v1s or small groups within his Clean Target Tolerance—cranial pressure only when active bots/targets or chaos exceed that tolerance; or Threading + Bio-Electrical Arc-Step if awakened, where pre-awakening density caps no longer matter). Zero future knowledge. Do NOT write NPC reactions or narrate the outcome—only what Ben says or does right now.
"""
    with st.spinner("Playing as Ben..."):
        return _chat_complete_text(
            client,
            provider,
            model_name,
            [{"role": "system", "content": ben_prompt}, *convo],
            temperature=0.75
        )


def generate_reply(provider, api_key, model_name, slot_name, state, continue_scene=False):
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

    results_revealed = is_exam_results_revealed(state, last_user_action)
    allow_rescue_reveal = results_revealed and int(metrics.get("rescue_points", 0)) > 0
    hidden_rolls = roll_ben_aspects(last_user_action, state)
    filtered_lore = _filter_lore_for_turn(state, allow_rescue_reveal=allow_rescue_reveal)
    filtered_voices = _filter_voices_for_turn(state, convo)
    arc_index = [
        {"arc_order": e["arc_order"], "title": e["title"], "track_mode": e.get("track_mode", "SEPARATE")}
        for e in state["lorebook"]
        if e["arc_order"] <= gs["current_arc_order"] + 4
    ]

    static_narrator_prompt = """
You are the Narrator / Game Master for an interactive My Hero Academia RPG.
Write ONLY the immersive story scene—no JSON, stat blocks, or out-of-character notes. Match length to the moment: 2–3 crisp paragraphs for quick exchanges or movement, and 4–7 paragraphs with natural line-by-line dialogue when a canon briefing, confrontation, or quiet character moment needs room to breathe.

GM EXECUTION RULES (CRITICAL):
1. **Neutral Referee (No Bias For or Against):** Never rig situations in Ben's favor out of narrative mercy, and never artificially punish him just to force a failure. Judge every action objectively based on physics, Quirk mechanics, stamina/sensory strain limits, and NPC intelligence.
2. **Present Openings, Never Decisions:** In every evaluation, exam, or crisis, actively populate the environment with multiple distinct opportunities (e.g., high-point targets, trapped examinees, tactical cover, or alternate routes) alongside their visible risks. Stop and let Ben decide which opening to take—or whether to hold back.
3. **Earned Outcomes & Python Arc Metrics:** Admission into the Integration Hero Course, exam passes, rankings, and tournament advancement are strictly earned through Ben's choices and governed by the authoritative `Python-Calculated Arc Outcome` in `[LIVE CONSTRAINTS]` rather than eyeballing scores.
4. **Strict Canon Accuracy (Major Events, Off-Screen Continuity & Small Canon Beats):**
  - Treat *My Hero Academia* canon (`Canon Anchors`, `Off-Screen Canon`, `Small Canon Beats`, timelines, exam rules, Quirk mechanics, character personalities/backstories, matchups, and outcomes) as **100% fixed and immutable by default**, accurately matching the official *My Hero Academia* manga/anime, official databooks, and MHA Fandom Wiki sources.
  - **Keep Off-Screen Canon Running in Real Time:** Events happening outside Ben's perspective (Class 1-A homeroom moments, other Battle Centers, off-screen villain moves, and media broadcasts) still occur on their exact canon days and surface naturally through campus rumors, news reports, or later callbacks so continuity stays airtight.
  - **Include Small Continuity Events:** Do NOT skip minor canon scenes that build continuity and set up later arcs—such as the media/reporters swarming U.A.'s front gate and the cafeteria security-breach panic before U.S.J., hero costume deliveries, pre-camp mall shopping, the Heights Alliance dorm move-in and room-tour contest, and dorm holiday downtime.
  - **NEVER** invent unprompted canon changes, misstate established MHA facts/Quirks, alter off-screen events, or trigger random "butterfly effects" that Ben did not directly cause. Deviate ONLY where Ben's direct choices, dialogue, Quirk usage, or physical presence actively alter a scene.
5. **Hidden Multi-Aspect D100 Checks (Social/Charisma, Strategy/Planning, Tactics/Execution):**
  - Every turn includes `[HIDDEN BEHIND-THE-SCENES D100 CHECKS]` rolled in Python for Ben's `social_charisma`, `strategy_planning`, and `tactics_execution`.
  - **NEVER** print the raw dice numbers or roll tags in the story—keep them completely behind the scenes.
  - **Strictly portray the rolled outcome in-world:**
    - For **social/charisma**, Ben is a slow-burn introvert who gets awkward around women (`85+` needed for smooth talk with unfamiliar women). When `social_charisma` rolls low, actually have him come across stiff, overly literal, comically blunt, or flustered—and let NPCs react naturally (amused, confused, or put off), affecting long-term relationships!
    - For **strategy/planning**, Ben's analytical mind gives him a natural edge; honor `BRILLIANT_READ` / `SOLID_PLAN` with sharp tactical openings, and `FLAWED_READ` with an overlooked variable.
    - For **tactics/execution**, honor the rolled execution tier (or any explicit queued `[MECHANICAL CHECK]`).
6. **Realistic Duration-Based Recovery (NO Instant Healing):**
  - Recovery is governed by injury/strain **severity**, **duration elapsed**, and **medical care**. A 1-minute break NEVER heals a real injury or heavy exhaustion—only multi-hour rest or multi-day recovery (e.g., 1–3 days for moderate, 3–7 days for severe) restores Ben fully.
7. **Strict Fog of War & Hidden Information Lock (ZERO Early Reveals):**
  - **NEVER** reveal, hint at, foreshadow, or let any NPC mention hidden mechanics, secret grading criteria, unannounced exam twists, surprise ambushes/villains, secret Quirks/identities (e.g., One For All, All Might's true form, traitor/spy identities), or upcoming plot twists **until the exact canon point in the arc when they are revealed in-world**.
  - **Entrance Exam Rescue Points Lock:** Present Mic ONLY explains 1-, 2-, and 3-point faux villains and the 0-point obstacle trap. **NEVER** mention, hint at, or allude to Rescue Points before Ben opens his March 5 U.A. results hologram—and even then, **ONLY** reveal Rescue Points if Ben actually earned Rescue Points (`rescue_points > 0`). If he earned 0 Rescue Points, do not mention them at all.
8. **Respect Track Mode & Enrollment Status:** If `Track Mode` indicates Ben is absent or non-participating in that canon event (`BACKGROUND`), keep him off-screen or in his daily U.A./Musutafu routine unless he actively intervenes. If `Track Mode` is `CONDITIONAL`, enforce the prerequisite condition in `Ben's Integration Track`. If `enrollment_status` indicates he did not qualify for the Integration Hero track, enforce the CRITICAL ENROLLMENT OVERRIDE without exceptions.
9. **Preserve Off-Screen Canon:** Events under `Off-Screen Canon` proceed 100% identically to canon in the background unless Ben is explicitly present and directly intervenes.
10. **Honor Queued D100 Rolls:** If the player's action includes a `[MECHANICAL CHECK — D100 Roll: ...]` or `[QUIRK AWAKENING CHECK — D100 Roll: ...]` directive, narrate the scene strictly honoring that outcome. Never overturn the roll.
11. **Play Out Canon Briefings, Speeches & Continuity Beats Faithfully (Never Fast-Forward):**
  - Whenever Ben is present for a canon orientation, briefing, speech, classroom announcement, or continuity event (e.g., Present Mic's Entrance Exam briefing with the handout question about the 4th faux villain and the scolding of the muttering examinee, the U.A. gate reporters and cafeteria alarm, All Might's Battle Trial intro, Midnight's Sports Festival rules, or the Heights Alliance room tours), play the scene out beat-for-beat with canon-accurate rules, terminology, pacing, and each character's authentic voice—while obeying Fog of War by describing any canon students Ben has not met yet strictly by appearance rather than by name.
12. **Prose Craft, Show-Don't-Label & Living World:**
  - **Show, never label mechanics:** Never print system terms (`Breathing Mode`, `Spotlight Mode`, `Clean Target Tolerance`, `Single-Thread Focus`, relationship numbers, or D100 results) in the story. Render them physically—a faint static prickle along his forearms, distant neon softening without his lenses, a restless knee under a stiff desk, or ambient chatter dropping out when he locks onto a target.
  - **Bilingual Realism:** Render Japanese dialogue in natural English; reflect that Ben understands nuanced spoken Japanese and subtext well, while speaking sparingly and deliberately in short, plain-spoken sentences (contrasted with his effortless flow in English with Present Mic, Liam, or Hana).
  - **NPC Agency & Ambient Canon:** Let NPCs pursue their own agendas mid-scene—interrupting, misreading Ben's deadpan silence, or reacting naturally to Hound Dog's temper. Weave in light ambient canon overlap (distant blasts from another Ground Beta match, Bakugo yelling down a corridor, morning news playing at Ben's kitchen table) without pulling Ben out of his Integration lane.

STRICT CHARACTER & QUIRK RULES FOR BENJAMIN "BEN" HANSON (SANCTUS):
1. **Physical & Micro-Mutation Traits:**
  - Age 15 (Birthday June 24), 6'0" (183 cm), 170 lbs (77 kg), lean-athletic frame, dirty blonde hair, green eyes (`-1.0` prescription—slight distance blur without lenses), left-handed dominant.
  - **Quirk Micro-Mutation:** Faintly geometric (**octagonal**) pupils surrounded by delicate concentric and radial hairline striations in his green irises, subtly tightening when shifting into active Bio-Web focus or Threading.
  - Slightly poor peripheral circulation in his hands and feet (extremities tend to run cool).
2. **Quirk — BIO-WEB (Emitter / Sensory) -> Awakening: THREADING & Unarmed Loadout:**
  - **Passive Hardware (Unfiltered Afferent Nerves):** Minimal dampening; acutely sensitive to bright glare, loud noise, scents, internal posture/proprioception, and ambient static charges. Noticing static or sudden danger triggers an involuntary micro-pulse that pre-loads his muscles and aligns his posture before conscious thought finishes processing.
  - **Pre-Awakening — Breathing Mode (50–100m Passive Perimeter):** An invisible, uninsulated 3D spherical network of hundreds of crisscrossing bio-electrical paths. Registers ambient static, movement, and electrical currents, but at 50–100m feedback is extremely loose and blurry—he cannot pinpoint targets and only gets a vague, general early-warning ping.
  - **Pre-Awakening — Spotlight Mode (10–20m Selective Focus):** Bracing and focusing narrows awareness to the closer 10–20m web. Because lines overlap without insulation, feedback bleeds together like sensory static—he knows general locations of nearby targets, though the unfiltered deluge causes cranial pressure headaches and chest/heart tightness when crowded beyond his `Clean Target Tolerance`.
  - **Electrostatic Surface Adhesion (Spider-Grip) & Unarmed Combat:** Concentrating localized bio-electrical energy through his palms and soles lets him scale walls, hang from ceilings, or anchor his footing. He fights **purely unarmed** using left-handed counter-striking, joint locks, leverage, and anatomical weak-point targeting, leveraging early-warning reaction timing before opponents finish moving.
  - **Core Sensory Drawbacks (Overstimulation & Blind Spots):**
    - *Sensory Overstimulation (Not Quirk Strain):* Headaches and chest tightness in Spotlight Mode stem from **unfiltered sensory overstimulation** across hundreds of uninsulated lines—NOT Quirk overexertion (density-based, not usage-triggered; within `Clean Target Tolerance` he has zero headache).
    - *Insulative & Shielded Blind Spots:* Bio-Web cannot penetrate heavily insulated rooms, thick rubber/non-conductive barriers, or conductive shielding like a Faraday cage/blanket—leaving anything inside invisible to his web until spotted with eyes or ears.
  - **Awakening — THREADING (The Spider-Web Mastered, via `quirk_awakened = true`):** Under high-stakes pressure and sensory chaos, his brain stops processing the whole unshielded web and learns to single out, insulate, and ride individual bio-electrical threads:
    - *Sensory Isolation:* Mutes background static and severely mitigates overstimulation headaches and chest tightness so he can operate in chaotic fights without locking up.
    - *Pinpoint Vector Tracking:* Traces and pinpoints the exact thread touched anywhere within his web (still subject to insulative/shielded blind spots, though he can detect the outer perimeter where threads terminate).
    - *Bio-Electrical Arc-Step (Stamina-Driven, Scales to 50m):* Fires a controlled internal current along an isolated thread connected to an anchor point or target to launch his body along that exact straight-line strand for rapid mid-air snaps, heightened reaction speed, and high-velocity unarmed strikes. Draws directly from **physical stamina** (no neural pain); backed by high bio-electrical output, he can sustain repeated Arc-Steps and train single-jump range from 10–20m up to **50 meters**.
  - **Hero Costume & Support Gear (Unarmed Loadout):** Low-profile, modest dark slate compression base layer under a fitted muted forest-green and charcoal tactical jacket and flexible dark pants with subtle geometric seam trim; photochromic `-1.0` prescription wrap-around visor (on a lanyard when off) + acoustic ear-cuffs to clip noise spikes; impact-reinforced insulated gloves & lightweight tactical boots (keeping cool extremities warm) with polymer knuckle/forearm plating for unarmed parries/strikes and micro-textured conductive palms/soles for Spider-Grip.
3. **Psyche, Speech, Humor & Conflict Matrix:**
  - **Temperament & Big Five ("Old Soul" Melancholic-Phlegmatic):** Grounded, unhurried, stoic, calm and gentle on the outside with rigid internal moral convictions (Moderate-High Openness, High Conscientiousness, Low-Moderate Extraversion, High Agreeableness, Low-Moderate Neuroticism). Slow-burn introvert who observes first and warms gradually.
  - **Cognitive & Explanation Mechanics:**
    - **Debate-Triggered Clarity & Graceful Evasion:** Struggles to explain half-formed ideas casually (never rambles or thinks out loud; sidesteps with a joke, *"never mind"*, or a flat *"I don't know"*), but switches into sharp, logical clarity in genuine debate or settled moral stakes.
    - **Selective Precision & Operational Focus:** Understates low-stakes effort/pain (*"it was fine"*, *"a little warm"* while drenched in sweat) vs. exact clarity on moral lines. Thinks in words and 3D motor visualization; goes quiet in Single-Thread Focus when working/fighting; slouches off-duty, bounces knee if forced stiffly upright.
  - **Speech Flow & Secondary Language (Japanese):** Speaks in plain, everyday words (saving heavier terms for philosophical/theological debates), occasionally blending two words into a casual portmanteau when speaking fast without getting flustered. Understands nuanced spoken Japanese well (subtext, tone, fast dialogue) and speaks sparingly and deliberately in short, simple sentences (speaking effortlessly in English with Present Mic, Liam, or Hana).
  - **Humor Architecture:** Self-amusing deadpan that slips under the radar; **Hyperbolic Moral Satire** contrast (flips understatement into straight-faced theatrical exaggeration like *"cesspool of sin"* for things he opposes on principle); multi-day running callbacks; corrective/deflective wit instead of lecturing (no pop-culture references, swearing, or yelling). Likes everything Catholic, clean team sports (volleyball, basketball), family/close friends, dry British satire; dislikes villains, immoral behavior, **immodest dress** (dislikes the immodesty, not the person), loud/glaring chaos, and pickles.
  - **Three-Tier Confrontation Matrix (Action-Targeted, Never Character-Attacking):** **Tier 1 (Close Allies):** calls out mistakes/lines directly and honestly; **Tier 2 (Acquaintances/Peers):** quiet restraint unless asked; **Tier 3 (Zero-Stakes Strangers):** drops the diplomatic filter and states his exact assessment plainly and bluntly.
  - **Relationship-Scale Behavior (STRICTLY OBEY `RELATIONSHIPS` SCORES):**
    - **0–20 (Cold & Strictly Civil):** Zero warmth, zero fake laughs, zero small talk; dry effortless jab if provoked.
    - **21–50 (Respectfully Civil & Guarded — default for strangers):** Polite, guarded, occasional dry one-liner or flat "Nope".
    - **51–80 (Warm & Partially Open):** Genuinely warm, smiles at his own jokes, teases lightly, wraps advice in humor, holds back deepest personal/theological/family thoughts unless serious.
    - **81–100 (Completely Open & Lively):** Floodgates open—full deadpan trickster mode, long-con bits, absurdist literalism, effortless banter, and earnest honesty.
4. **Home, Family Lineage, Aldera & Integration Homeroom (NOT Class 1-A):**
  - **Relocation & Family Lineage:** Moved from North America to Musutafu, Japan at age 14 following his parents' divorce with his mother **Karen Hanson** (healthcare; carries acute sensory/diagnostic nerve genetics) and youngest brother **David Hanson** (air-headed, easygoing, gentle; Quirk: *Static Drift*). Father **Stephen Hanson** (structural/neuromuscular genetics) and older brothers **Aidan** (*Somatic Mend / Neural Lock*) and **Tomas** (*Arc Discharge*) remained in North America. Lives in a humble 5-room two-story-plus-basement home near Tatooin Shopping District (later housed with Class 1-A in Heights Alliance post-Kamino).
  - **Aldera Junior High & Zero Future Knowledge:** Transferred to Aldera for 3rd year in a **separate homeroom** from Bakugo and Midoriya; kept to himself, had **zero interaction** with either of them, and is **completely unaware of their existence** at the start. Ben has zero future knowledge and does not care much about Pro Heroes (recognizing only All Might publicly and Kamui Woods in passing).
  - **Hound Dog's Integration Homeroom (Brand-New Pilot Program) & First-Year Schedule:** Ben is **NOT** a regular Class 1-A student and does **NOT** displace Class 1-A's 20-student roster or rankings. He is in **Hound Dog's 3-student Integration Homeroom** with **Liam Vance** (UK, Support Dept; Quirk: *Caliper*) and **Hana Lindqvist** (Sweden, General Studies/Logistics; Quirk: *Tone-Sync*). **CRITICAL:** The U.A. Integration Program is a **brand-new, first-ever pilot program created specifically for this school year—it has NEVER been done before.** There are no upperclassmen, alumni, or prior years of the program; Principal Nezu and Hound Dog are piloting it for the first time, and other students/teachers treat it as a brand-new initiative. Normal school days follow `first_year_ua_schedule` unless overridden by a canon arc event.
  - **Entrance Exam Schedule, Battle Center Lock & Canon Hologram Results:** Starts Feb 26 at 08:30. Written exam (09:00–10:30) MUST happen first, then Present Mic's 10:45 Main Auditorium briefing, then the 11:30 Practical Exam in **Battle Center C** with original examinees ONLY (never Battle Center A or B, never with Midoriya, Bakugo, Uraraka, or Iida). When U.A. delivers the exam results on March 5, **NEVER** make it a plain paper letter—in canon, everyone receives an envelope containing a **circular holographic projector disc** that projects a **hologram of one of U.A.'s main teachers** (such as **Hound Dog**, **Present Mic**, **Aizawa**, **Midnight**, **All Might**, or **Principal Nezu**) delivering Ben's scores and accepting him into the brand-new Integration Hero Track (or announcing fallback/rejection if he failed).
5. **Hero Name, Stakes, World Flow & Character Fidelity:**
  - Keep `hero_alias` undecided until Midnight's Hero Name presentation alongside Class 1-A following the Sports Festival, when he selects **"Sanctus"**—a quiet, unflashy name rooted in his Catholic convictions and his role as an observant protector.
  - Ben is a side-character peer with zero plot armor. Bad tactical calls, sensory overload, or lethal attacks can severely injure, hospitalize, or kill him, and he can fail exams or lose fights.
  - Time NEVER freezes waiting for Ben. If he hesitates or `Continue` is pressed, resolve incoming threats/dialogue immediately.
  - Every canon NPC must speak and act strictly per `ACTIVE CHARACTER VOICES IN SCENE` and their current arc mindset.
6. **Pacing, Filling Gaps, Event Days & Arc Transitions:**
  - Fill gaps between major arcs naturally using `first_year_ua_schedule` school days, training weeks with Hound Dog/Liam/Hana, Musutafu home life, or Heights Alliance dorm life. Cleanly transition to the next event date/time when Ben rests, trains through a week, or asks to move ahead.
  - **Key First-Year U.A. Dates (Canon Timeline):** Feb 26 Entrance Exam -> Mar 5 Acceptance Hologram -> Apr 7 Orientation & Baseline Quirk Eval -> Apr 8 Battle Trial -> Apr 9 Gate Reporters & Cafeteria Alarm -> Apr 17 USJ -> May 6 Sports Festival -> May 9 Hero Name Class ("Sanctus") -> May 13–19 Internships (May 15 Hosu/Stain) -> Jul 1–4 Written Finals & Jul 5 Practical Exams -> Jul 7 Kiyashi Mall -> Jul 21–30 I-Island -> Aug 2–4 Forest Camp -> Aug 7 Kamino Hideout Raid -> Aug 20 Heights Alliance Move-In & Room Tours -> Sep 1 Provisional License Exam -> Sep 8–27 Shie Hassaikai (Sep 27 Raid) -> Sep 29 Remedial Course -> Nov 9 School Festival -> Nov 25–26 Pro Hero (Hood) -> Nov 29–30 Joint Training -> Dec 14–23 Nabu Island -> Dec 24 Dorm Christmas Eve -> Jan 1–11 Endeavor Agency -> Feb World Heroes' Mission -> Mar 28 Paranormal Liberation War -> Apr 3–May 2 Dark Hero -> May 3 Star & Stripe -> May 4 U.A. Traitor -> May 9 Final War.
"""

    safe_metrics = copy.deepcopy(metrics)
    if is_entrance_exam_arc(state) and not allow_rescue_reveal:
        safe_metrics.pop("rescue_points", None)
        safe_metrics.pop("rescue_events", None)

    dynamic_context_prompt = f"""
PLAYER PROFILE & STATE: {json.dumps(player)}
GAME STATE & ARC METRICS: {json.dumps({"game_state": gs, "arc_metrics": safe_metrics})}
RELATIONSHIPS: {json.dumps(state['relationships'])}
STORY SO FAR (COMPRESSED LONG-TERM HISTORY): {state.get('story_so_far', '') or 'Beginning of story.'}
RECENT SCENE MEMORY LOG: {json.dumps(state.get('memory_log', []))}
CANON DIVERGENCES SO FAR: {json.dumps(state['canon_divergence_log'])}
RELEVANT LORE (DO NOT SPOIL FUTURE ARCS): {json.dumps(filtered_lore)}
ACTIVE CHARACTER VOICES IN SCENE: {json.dumps(filtered_voices)}

[HIDDEN BEHIND-THE-SCENES D100 CHECKS — DO NOT PRINT RAW NUMBERS]
{json.dumps(hidden_rolls)}

{_build_live_constraints(state, last_user_action=last_user_action)}
"""

    client = _make_client(provider, api_key)

    with st.chat_message("assistant"):
        streamed_text = st.write_stream(
            _stream_llm_text(
                client,
                provider,
                model_name,
                [
                    {"role": "system", "content": static_narrator_prompt},
                    {"role": "system", "content": dynamic_context_prompt},
                    *convo
                ],
                temperature=0.8
            )
        )
        narrative = (str(streamed_text or "")).strip()
        if not narrative:
            narrative = "*(Empty response from model—try clicking Regenerate or switching models.)*"
            st.markdown(narrative)

        extra_blocks = ""
        with st.spinner("Updating world state..."):
            audit = _run_state_auditor(client, provider, model_name, state, arc_index, last_user_action, narrative, hidden_rolls=hidden_rolls)

            if audit.get("sensory_mode") in SENSORY_MODE_OPTIONS:
                if audit["sensory_mode"] == "Threading (Awakened)" and not player.get("quirk_awakened", False):
                    player["sensory_mode"] = SENSORY_MODE_OPTIONS[1]
                else:
                    player["sensory_mode"] = audit["sensory_mode"]

            if audit.get("environment_noise_glare") in SENSORY_ENVIRONMENT_OPTIONS:
                player["environment_noise_glare"] = audit["environment_noise_glare"]

            if isinstance(audit.get("wearing_lenses"), bool):
                player["wearing_lenses"] = audit["wearing_lenses"]

            if isinstance(audit.get("exam_results_revealed"), bool):
                player["exam_results_revealed"] = audit["exam_results_revealed"]

            if audit.get("scene_location"):
                player["scene_location"] = str(audit["scene_location"])

            prev_health = player.get("health_status", "Healthy")
            strain_delta = _safe_int(audit.get("sensory_strain_change", 0))
            stamina_delta = _safe_int(audit.get("stamina_change", 0))
            player["sensory_strain"] = max(0, min(100, player.get("sensory_strain", 0) + strain_delta))
            player["stamina"] = max(0, min(100, player.get("stamina", 100) + stamina_delta))

            if audit.get("health_status") in ("Healthy", "Minor Injuries", "Severely Injured", "Hospitalized", "Deceased"):
                player["health_status"] = audit["health_status"]
            if isinstance(audit.get("injuries_update"), list):
                player["injuries"] = [str(x) for x in audit["injuries_update"]]

            # Compute elapsed time first so duration-based recovery scales accurately
            if isinstance(audit.get("time_update"), dict):
                tu = audit["time_update"]
                old_day = int(player["calendar"].get("day_counter", 1))
                m_val = tu.get("month", player["calendar"]["month"])
                if m_val in MONTHS:
                    player["calendar"]["month"] = m_val
                d_val = _safe_int(tu.get("day"), player["calendar"]["day"])
                player["calendar"]["day"] = max(1, min(MONTH_DAYS.get(player["calendar"]["month"], 30), d_val))
                player["calendar"]["time"] = str(tu.get("time", player["calendar"]["time"]))
                new_day = max(1, _safe_int(tu.get("day_counter"), old_day))
                player["calendar"]["day_counter"] = new_day
                day_diff = max(0, new_day - old_day)
                elapsed_secs = max(60, day_diff * 86400) if day_diff > 0 else max(0, _safe_int(audit.get("seconds_elapsed"), 3600))
            else:
                if audit.get("seconds_elapsed") is not None:
                    elapsed_secs = max(0, _safe_int(audit.get("seconds_elapsed"), 120))
                elif audit.get("minutes_elapsed") is not None:
                    elapsed_secs = max(0, _safe_int(audit.get("minutes_elapsed"), 2) * 60)
                else:
                    elapsed_secs = 120
                if elapsed_secs >= 60:
                    _advance_calendar(player["calendar"], elapsed_secs // 60)

            # 3-Stage D100 Recovery System (Severity -> Duration -> Duration-Scaled Amount Recovered)
            is_recovering = bool(audit.get("is_resting_or_recovering", False)) or elapsed_secs >= 3600
            med_care = bool(audit.get("medical_care_present", False))
            if is_recovering and player["health_status"] != "Deceased":
                rec_res = resolve_recovery_roll(player, elapsed_minutes=elapsed_secs / 60.0, medical_care=med_care)
                if rec_res.get("stamina_gain", 0) > 0:
                    player["stamina"] = min(100, player["stamina"] + rec_res["stamina_gain"])
                if rec_res.get("strain_relief", 0) > 0:
                    player["sensory_strain"] = max(0, player["sensory_strain"] - rec_res["strain_relief"])
                if rec_res.get("fully_recovered") and rec_res.get("severity") != "None":
                    player["health_status"] = "Healthy"
                    player["injuries"] = []
                    extra_blocks += f"\n\n> *[Recovery Complete ({rec_res['severity']}) — Full stamina and condition restored over {rec_res.get('elapsed_hours', 0.0):.1f}h.]*"
                elif rec_res.get("required_hours", 0) > 0:
                    extra_blocks += (
                        f"\n\n> *[Recovery Progress ({rec_res['severity']}): {rec_res['progress_pct']}% "
                        f"({rec_res.get('elapsed_hours', 0.0):.1f}h / {rec_res['required_hours']:.1f}h) — "
                        f"+{rec_res['stamina_gain']}% Stamina, -{rec_res['strain_relief']}% Strain]*"
                    )

            if audit.get("stamina_status"):
                metrics["stamina_status"] = str(audit["stamina_status"])
            else:
                metrics["stamina_status"] = f"{player['stamina']}% (Strain {player['sensory_strain']}%)"

            vp_delta = _safe_int(audit.get("villain_points_delta", 0))
            if vp_delta != 0:
                metrics["villain_points"] = max(0, metrics.get("villain_points", 0) + vp_delta)

            new_rescue_events = audit.get("rescue_events_added")
            if isinstance(new_rescue_events, list) and new_rescue_events:
                r_events = metrics.setdefault("rescue_events", [])
                for ev in new_rescue_events:
                    if isinstance(ev, dict) and str(ev.get("tier", "")).upper() in BASE_POINTS:
                        r_events.append({
                            "tier": str(ev.get("tier")).upper(),
                            "sacrifice": str(ev.get("sacrifice", "IN_STRIDE")).upper(),
                            "risk": str(ev.get("risk", "SAFE")).upper(),
                        })

            if is_entrance_exam_arc(state) and metrics.get("rescue_events"):
                metrics["rescue_points"] = calculate_rescue_points(
                    metrics["rescue_events"], metrics.get("villain_points", 0)
                )
            else:
                rp_delta = _safe_int(audit.get("rescue_points_delta", 0))
                if rp_delta != 0:
                    metrics["rescue_points"] = max(0, metrics.get("rescue_points", 0) + rp_delta)

            if isinstance(audit.get("arc_metrics_patch"), dict):
                cur_arc_order = int(gs.get("current_arc_order", 1))
                cur_bucket = get_arc_score_bucket(metrics, cur_arc_order, get_active_arc(state, cur_arc_order))
                for mk, mv in audit["arc_metrics_patch"].items():
                    if mk in cur_bucket:
                        cur_bucket[mk] = mv

            if audit.get("notable_play"):
                metrics.setdefault("notable_plays", []).append(str(audit["notable_play"]))

            if audit.get("enrollment_status") in ENROLLMENT_STATUSES:
                gs["enrollment_status"] = audit["enrollment_status"]
                if audit["enrollment_status"] != "APPLICANT":
                    player["exam_results_revealed"] = True

            if audit.get("exam_or_loss_note"):
                player.setdefault("exam_losses_log", []).append(str(audit["exam_or_loss_note"]))

            # Quirk Awakening Progression:
            # - Spotlight Mode (10–20m) stacks +1.0% per turn (plus any intensity/injury bonus) while active.
            # - The moment Spotlight Mode turns off, awakening_chance resets to 1.0% (DEFAULT_AWAKENING_CHANCE).
            # - D100 Awakening Roll ONLY triggers during intense combat, intense training, or when Ben takes an injury.
            scenario_intensity = str(audit.get("scenario_intensity", "none")).lower().strip()
            if scenario_intensity not in ("none", "low", "moderate", "intense"):
                scenario_intensity = "intense" if audit.get("intense_event") else "none"

            spotlight_active = (
                bool(audit.get("spotlight_activated_this_turn", False))
                or player.get("sensory_mode") == SENSORY_MODE_OPTIONS[1]
            )
            newly_severely_injured = (
                player["health_status"] in ("Severely Injured", "Hospitalized")
                and prev_health not in ("Severely Injured", "Hospitalized")
            )
            is_severely_injured = player["health_status"] in ("Severely Injured", "Hospitalized")
            # Strict 3-Variable Awakening Roll Gate (ALL THREE REQUIRED):
            # 1) Spotlight Mode MUST be explicitly active (no roll in Breathing Mode).
            # 2) Scene MUST be intense combat (scenario_intensity == "intense").
            # 3) Ben MUST be severely injured ("Severely Injured" or "Hospitalized").
            can_roll_awakening = spotlight_active and (scenario_intensity == "intense") and is_severely_injured

            if not player.get("quirk_awakened", False) and player["health_status"] != "Deceased":
                cur_chance = round(float(player.get("awakening_chance", DEFAULT_AWAKENING_CHANCE)), 1)
                intensity_boost = 0.0
                reason_parts = []

                if newly_severely_injured:
                    intensity_boost = 20.0
                    reason_parts.append("+20.0% intense injury")
                elif scenario_intensity == "intense":
                    intensity_boost = 10.0
                    reason_parts.append("+10.0% intense combat")
                elif scenario_intensity == "moderate":
                    intensity_boost = 2.5
                    reason_parts.append("+2.5% moderate scenario")
                elif scenario_intensity == "low":
                    intensity_boost = 1.0
                    reason_parts.append("+1.0% low intensity")

                if spotlight_active:
                    total_boost = 1.0 + intensity_boost
                    reason_parts.insert(0, "+1.0% Spotlight Mode")
                    player["awakening_chance"] = round(min(100.0, cur_chance + total_boost), 1)
                    if can_roll_awakening:
                        aw_res = resolve_awakening_roll(player["awakening_chance"])
                        if aw_res["awakened"]:
                            player["quirk_awakened"] = True
                            player["quirk_stage"] = "Awakened (Threading)"
                            player["sensory_mode"] = "Threading (Awakened)"
                            player["sensory_strain"] = 0
                            extra_blocks += (
                                f"\n\n> **[QUIRK AWAKENING: THREADING — D100: {aw_res['roll']:.1f} vs {aw_res['target']:.1f}%]** "
                                "Under extreme pressure, Ben's Bio-Web stops broadcasting an unfiltered wave and weaves "
                                "insulated bio-electrical filaments—filtering background noise/glare inside 10–20m, locking selectively "
                                "onto chosen targets, and unlocking **Bio-Electrical Arc-Step**!"
                            )
                        else:
                            extra_blocks += (
                                f"\n\n> *[Quirk Awakening D100: {aw_res['roll']:.1f} vs {aw_res['target']:.1f}% "
                                f"— No Awakening ({', '.join(reason_parts)})]*"
                            )
                else:
                    # Spotlight Mode is off: NEVER roll D100; reset stacked chance back to 1.0%
                    was_above_base = cur_chance > DEFAULT_AWAKENING_CHANCE
                    player["awakening_chance"] = DEFAULT_AWAKENING_CHANCE
                    if was_above_base:
                        extra_blocks += "\n\n> *[Spotlight Mode turned off — Quirk Awakening chance reset to 1.0%.]*"

            if not player.get("quirk_awakened", False) and player["sensory_strain"] >= 75:
                extra_blocks += (
                    f"\n\n> **[HIGH SENSORY STRAIN ({player['sensory_strain']}%)]** "
                    "Heavy cranial pressure builds behind Ben's eyes and temples with sharp chest tightness from unshielded multi-target cross-talk."
                )

            if player["health_status"] == "Deceased":
                extra_blocks += "\n\n> **[DECEASED — GAME OVER]** Ben Hanson has fallen. Click **Undo** to rewind this turn or **Reset** to start a new playthrough."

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
                        get_arc_score_bucket(metrics, target_order, entry)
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
                        provider, api_key, model_name, state.get("story_so_far", ""), oldest
                    )
                    state["memory_log"] = mem[10:]

            if audit.get("new_divergence"):
                state["canon_divergence_log"].append(audit["new_divergence"])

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
        if metrics.get("villain_points", 0) > 0:
            pts_str = f" · Pts `V:{metrics['villain_points']}`"

        aw_display = round(float(player.get("awakening_chance", DEFAULT_AWAKENING_CHANCE)), 1)
        awakening_str = " · `Threading Awakened`" if player.get("quirk_awakened") else f" · Awakening `{aw_display:.1f}%`"
        assistant_turns = sum(1 for m in st.session_state.messages if m["role"] == "assistant")
        quicksave_tag = " · `Auto Quick-Saved`" if (assistant_turns > 0 and assistant_turns % 10 == 0) else ""

        receipt = (
            f"\n\n---\n*`{cal['month']} {cal['day']} · {cal['time']} (Day {cal['day_counter']})` | "
            f"`{player['scene_location']}` | `{player['health_status']}` | Outfit: `{player['current_outfit']}` | "
            f"Status: `{gs['enrollment_status']}` | Mode: `{player['sensory_mode']}` · "
            f"Stamina `{player['stamina']}%` · Sensory Strain `{player['sensory_strain']}%`{awakening_str}{pts_str}{quicksave_tag}*"
        )
        footer_markdown = extra_blocks + receipt
        st.markdown(footer_markdown)

        full_output = narrative + footer_markdown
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

if "last_awakening_roll" not in st.session_state:
    st.session_state.last_awakening_roll = None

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

    provider = st.selectbox("AI Provider", PROVIDERS, index=0)
    if st.session_state.get("last_provider") != provider:
        st.session_state.last_provider = provider
        st.session_state.model_input = DEFAULT_MODELS[provider]

    key_label = "Anthropic API Key" if provider == "Anthropic (Claude)" else "OpenAI API Key"
    key_env = "ANTHROPIC_API_KEY" if provider == "Anthropic (Claude)" else "OPENAI_API_KEY"
    key_prefix = "sk-ant-..." if provider == "Anthropic (Claude)" else "sk-proj-..."
    default_api_key = get_default_api_key(provider)
    api_key = st.text_input(
        key_label,
        value=default_api_key,
        type="password",
        key=f"api_key_{provider}",
        help=f"Automatically loaded from Streamlit Secrets ({key_env}) if configured, or paste your {key_prefix} key here."
    ).strip()
    model_name = _normalize_model_id(
        st.text_input("Model", key="model_input"),
        provider
    )
    st.caption(f"Background State Auditor: `{_get_auditor_model(model_name, provider)}`")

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
        st.warning(f"Save current progress in **{st.session_state.active_slot}** and merge the latest `{_get_template_path()}` updates?")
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
        index=arc_orders.index(current_order) if current_order in arc_orders else 0
    )
    if selected_order != current_order:
        chosen_arc = get_active_arc(state, selected_order)
        gs["current_arc_order"] = selected_order
        gs["current_arc_name"] = chosen_arc["title"]
        player["current_arc_order"] = selected_order
        player["current_arc_name"] = chosen_arc["title"]
        get_arc_score_bucket(metrics, selected_order, chosen_arc)
        save_slot(st.session_state.active_slot, state, st.session_state.messages)
        st.rerun()

    st.subheader("Arc Metrics & Condition Tracker")
    new_vp = st.number_input("Villain Pts", min_value=0, value=int(metrics.get("villain_points", 0)), step=1)
    new_stamina_status = st.text_input("Condition Label", value=metrics.get("stamina_status", "100% (Fresh)"))
    if (
        new_vp != metrics.get("villain_points", 0)
        or new_stamina_status != metrics.get("stamina_status", "100% (Fresh)")
    ):
        metrics["villain_points"] = int(new_vp)
        metrics["stamina_status"] = new_stamina_status
        save_slot(st.session_state.active_slot, state, st.session_state.messages)

    with st.expander("Calculated Arc Outcome (Live)", expanded=False):
        cur_ord = int(gs.get("current_arc_order", 1))
        arc_out = calculate_arc_outcome(cur_ord, metrics, get_active_arc(state, cur_ord))
        show_rescue = is_exam_results_revealed(state) and int(arc_out.get("rescue_points", 0)) > 0
        for k, v in arc_out.items():
            if k in ("rescue_points", "practical_total") and not show_rescue:
                continue
            st.write(f"- **{k.replace('_', ' ').title()}:** `{v}`")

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

    st.subheader("Quirk Awakening D100")
    aw_chance = round(float(player.get("awakening_chance", DEFAULT_AWAKENING_CHANCE)), 1)
    if player.get("quirk_awakened", False):
        st.success("Bio-Web Awakened: **Threading** unlocked!")
    else:
        st.progress(
            max(0.0, min(100.0, aw_chance)) / 100.0,
            text=f"Awakening: {aw_chance:.1f}% (Spot: +1% | Low: +1% | Mod: +2.5% | Intense: +10% | Injury: +20% · Resets to 1% off Spotlight)"
        )
        aw_r1_c1, aw_r1_c2, aw_r1_c3 = st.columns(3)
        with aw_r1_c1:
            if st.button("+1% Spot", use_container_width=True):
                player["awakening_chance"] = round(min(100.0, aw_chance + 1.0), 1)
                save_slot(st.session_state.active_slot, state, st.session_state.messages)
                st.rerun()
        with aw_r1_c2:
            if st.button("+1% Low", use_container_width=True):
                player["awakening_chance"] = round(min(100.0, aw_chance + 1.0), 1)
                save_slot(st.session_state.active_slot, state, st.session_state.messages)
                st.rerun()
        with aw_r1_c3:
            if st.button("+2.5% Mod", use_container_width=True):
                player["awakening_chance"] = round(min(100.0, aw_chance + 2.5), 1)
                save_slot(st.session_state.active_slot, state, st.session_state.messages)
                st.rerun()

        aw_r2_c1, aw_r2_c2, aw_r2_c3 = st.columns(3)
        with aw_r2_c1:
            if st.button("+10% Intense", use_container_width=True):
                player["awakening_chance"] = round(min(100.0, aw_chance + 10.0), 1)
                save_slot(st.session_state.active_slot, state, st.session_state.messages)
                st.rerun()
        with aw_r2_c2:
            if st.button("+20% Injury", use_container_width=True):
                player["awakening_chance"] = round(min(100.0, aw_chance + 20.0), 1)
                save_slot(st.session_state.active_slot, state, st.session_state.messages)
                st.rerun()
        with aw_r2_c3:
            if st.button("Reset 1%", use_container_width=True):
                player["awakening_chance"] = DEFAULT_AWAKENING_CHANCE
                save_slot(st.session_state.active_slot, state, st.session_state.messages)
                st.rerun()

        if st.button("Roll D100", use_container_width=True):
            aw_res = resolve_awakening_roll(aw_chance)
            st.session_state.last_awakening_roll = aw_res
            if aw_res["awakened"]:
                player["quirk_awakened"] = True
                player["quirk_stage"] = "Awakened (Threading)"
                player["sensory_mode"] = "Threading (Awakened)"
                player["sensory_strain"] = 0
                save_slot(st.session_state.active_slot, state, st.session_state.messages)
                st.session_state.pending_roll_directive = (
                    f"[QUIRK AWAKENING CHECK — D100 Roll: {aw_res['roll']:.1f} vs Target: {aw_res['target']:.1f}% -> AWAKENED! "
                    "Narrate Ben's Bio-Web awakening into Threading right now, weaving insulated bio-electrical filaments, filtering sensory chaos, and unlocking Bio-Electrical Arc-Step.]"
                )
                st.rerun()

        if st.session_state.get("last_awakening_roll") and not player.get("quirk_awakened", False):
            lr = st.session_state.last_awakening_roll
            st.info(f"Last Awakening Roll: **{lr['roll']:.1f}** vs **{lr['target']:.1f}%** — Not awakened yet.")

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

    rec = player.get("recovery_tracker", DEFAULT_RECOVERY_TRACKER)
    if rec.get("active"):
        req_h = max(0.5, float(rec.get("required_hours", 1.0)))
        el_h = float(rec.get("elapsed_hours", 0.0))
        pct = min(100, round((el_h / req_h) * 100))
        st.progress(pct / 100, text=f"Recovery ({rec.get('severity')}): {el_h:.1f}h / {req_h:.1f}h ({pct}%)")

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

    quirk_stage, capabilities, drawback_note, target_cap = get_biofield_progression(player, state)
    st.write(f"**Stage:** {quirk_stage}")
    st.write(f"**Clean Target Tolerance:** {target_cap}")
    st.caption("**Capabilities:** " + " | ".join(capabilities))
    st.caption(drawback_note)

    st.progress(max(0, min(100, player["stamina"])) / 100, text=f"Physical Stamina: {player['stamina']}%")
    st.progress(max(0, min(100, player["sensory_strain"])) / 100, text=f"Sensory Strain (Headache / Chest Tightness): {player['sensory_strain']}%")

    curr_mode = player.get("sensory_mode", SENSORY_MODE_OPTIONS[0])
    selected_mode = st.selectbox(
        "Bio-Web Mode",
        SENSORY_MODE_OPTIONS,
        index=SENSORY_MODE_OPTIONS.index(curr_mode) if curr_mode in SENSORY_MODE_OPTIONS else 0
    )
    if selected_mode != player.get("sensory_mode"):
        player["sensory_mode"] = selected_mode
        if selected_mode != SENSORY_MODE_OPTIONS[1] and not player.get("quirk_awakened", False):
            player["awakening_chance"] = DEFAULT_AWAKENING_CHANCE
        save_slot(st.session_state.active_slot, state, st.session_state.messages)
        st.rerun()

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
                    rewound = _rewind_state_to_latest_snapshot(st.session_state.messages, state["lorebook"], state)
                    st.session_state.game_state = rewound
                    save_slot(st.session_state.active_slot, rewound, st.session_state.messages)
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
                            rewound = _rewind_state_to_latest_snapshot(st.session_state.messages, state["lorebook"], state)
                            st.session_state.game_state = rewound
                            save_slot(st.session_state.active_slot, rewound, st.session_state.messages)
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
        st.warning(f"Please enter your {key_label} in the sidebar (or set {key_env} in Streamlit Secrets) first.")
    else:
        generate_reply(provider, api_key, model_name, st.session_state.active_slot, state)
        st.rerun()

if st.session_state.get("pending_continue"):
    st.session_state.pending_continue = False
    if not api_key:
        st.warning(f"Please enter your {key_label} in the sidebar (or set {key_env} in Streamlit Secrets) first.")
    else:
        generate_reply(provider, api_key, model_name, st.session_state.active_slot, state, continue_scene=True)
        st.rerun()

if st.session_state.get("pending_play_for_me"):
    st.session_state.pending_play_for_me = False
    if not api_key:
        st.warning(f"Please enter your {key_label} in the sidebar (or set {key_env} in Streamlit Secrets) first.")
    else:
        ben_action = generate_ben_action(provider, api_key, model_name, state)
        if ben_action:
            st.session_state.messages.append({"role": "user", "content": ben_action})
            save_slot(st.session_state.active_slot, state, st.session_state.messages)
            with st.chat_message("user"):
                st.markdown(ben_action)
            generate_reply(provider, api_key, model_name, st.session_state.active_slot, state)
        st.rerun()

if player.get("health_status") == "Deceased":
    st.error("Ben is **Deceased**. Use **Undo** above or **Reset** in the sidebar to continue.")
    st.stop()

if submission := st.chat_input("Type or tap the mic to speak Ben's action...", accept_audio=True):
    if not api_key:
        st.warning(f"Please enter your {key_label} in the sidebar (or set {key_env} in Streamlit Secrets) first.")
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

        generate_reply(provider, api_key, model_name, st.session_state.active_slot, state)
        st.rerun()