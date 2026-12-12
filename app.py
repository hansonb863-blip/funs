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


SAVE_FILE = "save_slot_1.json"
QUICKSAVE_FILE = "quicksave_slot_1.json"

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
        "canon_anchors": "Apr 7 Day 1 Sequence: (1) Integration Homeroom Intro (08:25) — Ben, Liam Vance, and Hana Lindqvist introduce themselves and share something specific Hound Dog asks them to tell about themselves; (2) Department Split — Liam goes to Support Dept/Power Loader and Hana goes to General Studies for department walkthroughs & expectations; (3) While they do that, Hound Dog takes Ben alone (in U.A. gym uniform) for a simple, straightforward 8-event Quirk Apprehension Test (50m dash, grip strength, standing long jump, repeated side steps, ball throw, seated toe-touch, sit-ups, long-distance run—Quirks allowed; no theatrics or expulsion bluff).",
        "improv_rules": "Allow clever Arc Threads applications (Pull, Push, Wall-Clinging, 1/3 body-weight scaling) across the 8 events (dash, ball throw, jump, grip); Hound Dog's impression shifts with effort, pacing, and restraint.",
        "default_data": {"test_scores": [], "quirk_creativity_bonus": 0, "instructor_impression": 0},
    },
    "battle_trial": {
        "key": "battle_trial",
        "canon_anchors": "Apr 8 Battle Trial Day: Hero Costumes ALWAYS arrive today (delivered in numbered wall briefcases—never before April 8). Ben suits up in Mark I and conducts separate Ground Beta drills with Hound Dog while Class 1-A runs All Might's Battle Trials.",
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
    "Unthreaded (Ordinary Human Baseline)",
    "Stealth Tagging (1–3 Arc Threads — Unnoticed)",
    "Active Arc Steps (4–79 Arc Threads — Static Field Tell)",
    "High-Charge Saturation (80–200 Arc Threads — Suit Peak)"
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
        "unless overridden by a specific canon arc event (such as April 7 Orientation & Hound Dog's 8-event Quirk Apprehension Test or April 17 USJ). "
        "Most days focus on core academics, Hero Law, Ethics, and Japanese assimilation (matching U.A. Class 1-A's core curriculum plus Integration studies), "
        "with Hero Training scheduled 1–2 times per week under Hound Dog, who decides how to train Ben."
    ),
    "daily_homeroom": {
        "morning": "08:25 - 08:40: Morning Homeroom (Hound Dog)",
        "lunch": "12:35 - 13:25: Lunch Break (Lunch Rush Cafeteria — Lunch Rush)",
        "dismissal": "15:20 - 15:40: Afternoon Dismissal (Hound Dog)"
    },
    "days": {
        "Monday": {
            "08:25 - 08:40": "Morning Homeroom (Hound Dog)",
            "08:45 - 09:35 (Period 1)": "English — Reading & Comparative Composition (Present Mic)",
            "09:45 - 10:35 (Period 2)": "Mathematics — Algebra & Applied Geometry (Ectoplasm)",
            "10:45 - 11:35 (Period 3)": "Modern Literature — Japanese Reading & Kanji Comprehension (Cementoss)",
            "11:45 - 12:35 (Period 4)": "Intensive Japanese I — Spoken Cadence & Listening Comprehension (Hound Dog)",
            "12:35 - 13:25": "Lunch Break (Lunch Rush Cafeteria — Lunch Rush)",
            "13:25 - 15:15 (Periods 5 & 6 — Department Split)": {
                "Ben": "Hero Law & Regulations — Domestic Quirk Statutes, Use-of-Force Limits & Paperwork (Midnight & Hound Dog)",
                "Liam": "Support Studio — Tooling & Calibration (Power Loader)",
                "Hana": "General Studies — Humanities & Civics (U.A. General Faculty)"
            },
            "15:20 - 15:40": "Afternoon Dismissal (Hound Dog)"
        },
        "Tuesday": {
            "08:25 - 08:40": "Morning Homeroom (Hound Dog)",
            "08:45 - 09:35 (Period 1)": "Modern Hero Art History & Ethics (Midnight)",
            "09:45 - 10:35 (Period 2)": "Mathematics — Functions & Statistical Reasoning (Ectoplasm)",
            "10:45 - 11:35 (Period 3)": "Science — Human Physiology & First Aid (Recovery Girl / U.A. Science Faculty)",
            "11:45 - 12:35 (Period 4)": "Japanese Culture & Assimilation — Civic Norms & Legal Terminology (Hound Dog)",
            "12:35 - 13:25": "Lunch Break (Lunch Rush Cafeteria — Lunch Rush)",
            "13:25 - 15:15 (Periods 5 & 6 — Department Split)": {
                "Ben": "Hero Training — Hound Dog's Discretion (Conditioning, Thread Control, Sparring, or Tactical Drills)",
                "Liam": "Support Studio — Materials & Stress Testing (Power Loader)",
                "Hana": "General Studies — Public Communications (U.A. General Faculty)"
            },
            "15:20 - 15:40": "Afternoon Dismissal (Hound Dog)"
        },
        "Wednesday": {
            "08:25 - 08:40": "Morning Homeroom (Hound Dog)",
            "08:45 - 09:35 (Period 1)": "Intensive Japanese II — Oral Communication & Incident Report Writing (Hound Dog)",
            "09:45 - 10:35 (Period 2)": "Science — Physics & Applied Mechanics (U.A. Science Faculty)",
            "10:45 - 11:35 (Period 3)": "English — Technical Reading & Translation (Present Mic)",
            "11:45 - 12:35 (Period 4)": "Mathematics — Problem Solving & Spatial Geometry (Ectoplasm)",
            "12:35 - 13:25": "Lunch Break (Lunch Rush Cafeteria — Lunch Rush)",
            "13:25 - 15:15 (Periods 5 & 6 — Department Split)": {
                "Ben": "Hero Legal Case Studies & Liability Review — Jurisdictions, Collateral Rules & Civilian Protocols (Midnight & Hound Dog)",
                "Liam": "Support Studio — Gear Maintenance & Fabrication (Power Loader)",
                "Hana": "General Studies — Logistics & Administration (U.A. General Faculty)"
            },
            "15:20 - 15:40": "Afternoon Dismissal (Hound Dog)"
        },
        "Thursday": {
            "08:25 - 08:40": "Morning Homeroom (Hound Dog)",
            "08:45 - 09:35 (Period 1)": "Modern Literature — Japanese Texts & Analytical Writing (Cementoss)",
            "09:45 - 10:35 (Period 2)": "Hero Ethics & Law — International Quirk Treaties & Licensing Rules (Hound Dog & Midnight)",
            "10:45 - 11:35 (Period 3)": "Science — Chemistry & Conductivity Labs (U.A. Science Faculty)",
            "11:45 - 12:35 (Period 4)": "Japanese History & Geography — Modern Era & Hero Society (U.A. Humanities Faculty)",
            "12:35 - 13:25": "Lunch Break (Lunch Rush Cafeteria — Lunch Rush)",
            "13:25 - 15:15 (Periods 5 & 6 — Department Split)": {
                "Ben": "Hero Administration & Situational Ethics — Briefing Prep, De-escalation & Integration Check-In (Hound Dog)",
                "Liam": "Support Studio — Prototype Assembly (Power Loader)",
                "Hana": "General Studies — Multilingual Liaison Studies (Present Mic / U.A. General Faculty)"
            },
            "15:20 - 15:40": "Afternoon Dismissal (Hound Dog)"
        },
        "Friday": {
            "08:25 - 08:40": "Morning Homeroom (Hound Dog)",
            "08:45 - 09:35 (Period 1)": "English — Debate & Cross-Cultural Communication (Present Mic)",
            "09:45 - 10:35 (Period 2)": "Modern Literature — Essay Structure & Comprehension (Cementoss)",
            "10:45 - 11:35 (Period 3)": "Mathematics — Applied Calculations & Trajectory Modeling (Ectoplasm)",
            "11:45 - 12:35 (Period 4)": "Integration Guidance & Review — Weekly Academic & Cultural Check-In (Hound Dog)",
            "12:35 - 13:25": "Lunch Break (Lunch Rush Cafeteria — Lunch Rush)",
            "13:25 - 15:15 (Periods 5 & 6 — Department Split)": {
                "Ben": "Hero Training — Hound Dog's Discretion (Field Assessment, Endurance, or Quirk/Combat Drills)",
                "Liam": "Support Studio — Weekly Equipment Inspection (Power Loader)",
                "Hana": "General Studies — Current Events & Debate (U.A. General Faculty)"
            },
            "15:20 - 15:40": "Afternoon Dismissal (Hound Dog)"
        }
    }
}

CANON_CHARACTER_VOICES = {
    "Hound Dog": "Ryo Inui (Hound Dog) — U.A. Lifestyle Guidance Counselor & Integration Homeroom Teacher. Imposing, broad-shouldered Pro Hero with a bloodhound head, spiked collar/muzzle guard, and sharp sense of smell/hearing (picks up sweat, tension, and unspoken stress immediately). Speaks in a deep, gravelly, blunt, practical cadence. When agitated, frustrated, or worried about students hiding injuries or breaking rules, he slips into sudden unintelligible barking/growling (e.g., 'GRR—ARF!—') before catching himself, clearing his throat, apologizing gruffly, and translating clearly. Fiercely protective of his three Integration students, zero theatrical cruelty (no fake expulsion stunts), direct about safety/paperwork, and respects quiet grit and honesty.",
    "Liam Vance": "Practical, mildly sarcastic, perpetually tired UK transfer tinkering in Support Studio coveralls; trades dry, low-energy banter with Ben and stays focused on gear repairs rather than hero drama.",
    "Hana Lindqvist": "Polite, organized, observant Swedish transfer; speaks cleanly and shares crisp hero-law and kanji lecture notes with Ben without hovering.",
    "Karen Hanson": "Warm, practical, quietly resilient healthcare-worker mother; checks on Ben's health and meals in grounded, understated ways without hovering.",
    "David Hanson": "Air-headed, easygoing, gentle youngest brother; unhurried, light on his feet (Quirk: Static Drift), and completely unfazed by Ben's deadpan.",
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
    "Karen Hanson": ["karen", "mom", "mother", "mrs. hanson"],
    "David Hanson": ["david", "little brother"],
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


@st.cache_resource(show_spinner=False)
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
    """True once U.A.'s March 5 hologram results disc plays."""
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
    """Strip explicit 'Rescue Points' mentions from narrator prompts before March 5 results."""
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
        vp = max(0, _safe_int(metrics.get("villain_points", 0)))
        rp = calculate_rescue_points(metrics.get("rescue_events", []), vp) if metrics.get("rescue_events") else max(0, _safe_int(metrics.get("rescue_points", 0)))
        written = max(0, min(100, _safe_int(bucket.get("written_score", 0))))
        total_practical = vp + rp
        # Canon U.A. Hero Course top-36 cutoff: ~36+ practical points standalone, or 30+ practical paired with solid written (>=65)
        passed = total_practical >= 36 or (total_practical >= 30 and written >= 65)
        grade = "S" if total_practical >= 70 else "A" if total_practical >= 55 else "B" if passed else "C"
        return {
            "villain_points": vp,
            "rescue_points": rp,
            "practical_total": total_practical,
            "written_score": written,
            "passed": passed,
            "grade": grade,
        }
    if arc_key == "quirk_apprehension":
        raw_scores = bucket.get("test_scores", [])
        scores = [_safe_float(s, 0.0) for s in raw_scores] if isinstance(raw_scores, list) else []
        avg = round(sum(scores) / len(scores), 1) if scores else 0.0
        imp = max(0, min(100, _safe_int(bucket.get("instructor_impression", bucket.get("aizawa_impression", 0)))))
        return {
            "average_test_score": avg,
            "hound_dog_impression": imp,
            "quirk_creativity_bonus": max(0, _safe_int(bucket.get("quirk_creativity_bonus", 0))),
            "evaluation_note": "8-event baseline evaluated separately by Hound Dog (does not displace Class 1-A's 20-student ranking)"
        }
    if arc_key == "battle_trial":
        score = (
            (35 if bucket.get("objective_secured") else 0)
            + _safe_float(bucket.get("teammate_coordination", 0)) * 2.5
            + _safe_float(bucket.get("combat_efficiency", 0)) * 2
            + _safe_float(bucket.get("tactical_improvisation", 0)) * 2
            - _safe_float(bucket.get("collateral_damage", 0)) * 2.5
        )
        score = max(0, min(100, round(score)))
        grade = "S" if score >= 85 else "A" if score >= 70 else "B" if score >= 55 else "C" if score >= 40 else "D"
        return {"battle_score": score, "mvp_grade": grade}
    if arc_key == "usj":
        impact = (
            _safe_int(bucket.get("allies_protected", 0)) * 12
            + _safe_int(bucket.get("villains_neutralized", 0)) * 8
            + _safe_int(bucket.get("boss_interference", 0)) * 4
            + (15 if bucket.get("comms_or_backup_assist") else 0)
            - _safe_int(bucket.get("injury_severity", 0)) * 3
        )
        impact = max(0, min(100, impact))
        return {"tactical_impact": impact, "commendation": "High" if impact >= 70 else "Standard" if impact >= 40 else "Survival Only"}
    if arc_key == "sports_festival":
        obs_rank = max(1, _safe_int(bucket.get("obstacle_race_rank", 42), 42))
        round_reached = str(bucket.get("tournament_round_reached", "None"))
        round_pts = {"None": 0, "Round 1": 20, "Quarterfinals": 40, "Semifinals": 60, "Finals": 80, "Winner": 100}.get(round_reached, 0)
        scout = max(0, _safe_int(bucket.get("pro_hero_scout_interest", 0)))
        if round_pts == 0 and scout == 0 and obs_rank >= 42:
            draft_offers = 0
        else:
            rank_bonus = max(0, 42 - obs_rank) * 0.8
            draft_offers = max(0, round((round_pts * 0.6 + rank_bonus + scout * 0.5) * 25))
        return {"obstacle_rank": obs_rank, "tournament_stage": round_reached, "estimated_draft_offers": draft_offers}
    if arc_key == "internship_hosu":
        eval_score = (
            _safe_float(bucket.get("patrol_efficiency", 0)) * 3
            + _safe_float(bucket.get("mentor_trust", 0)) * 0.4
            + _safe_float(bucket.get("civilian_evacuations", 0)) * 6
            + _safe_float(bucket.get("stain_encounter_contribution", 0)) * 3
        )
        return {"evaluation_score": max(0, min(100, round(eval_score))), "official_credit": _safe_int(bucket.get("rule_compliance", 0)) >= 0}
    if arc_key == "general_internship":
        eval_score = (
            _safe_float(bucket.get("patrol_efficiency", 0)) * 3
            + _safe_float(bucket.get("mentor_trust", 0)) * 0.5
            + _safe_float(bucket.get("civilian_evacuations", 0)) * 6
        )
        return {"evaluation_score": max(0, min(100, round(eval_score)))}
    if arc_key == "final_exams":
        written = max(0, min(100, _safe_int(bucket.get("written_score", 0))))
        prac = max(0, min(100, (40 if bucket.get("practical_passed") else 0) + _safe_int(bucket.get("teacher_counterplay", 0)) * 3 + _safe_int(bucket.get("partner_synergy", 0)) * 3))
        return {"written_score": written, "practical_score": prac, "passed_both": written >= 50 and prac >= 50}
    if arc_key == "forest_kamino":
        rating = max(0, min(100, _safe_float(bucket.get("quirk_training_gains", 0)) * 0.5 + _safe_float(bucket.get("students_rescued", 0)) * 10 + _safe_float(bucket.get("villains_repelled", 0)) * 12 + _safe_float(bucket.get("kamino_impact", 0)) * 3))
        return {"camp_and_kamino_rating": round(rating)}
    if arc_key == "provisional_license":
        p1_passed = _safe_int(bucket.get("phase1_targets_eliminated", 0)) >= 2 and not bucket.get("phase1_eliminated_early")
        p2_score = max(0, min(100, 100 - _safe_int(bucket.get("phase2_deductions", 0)) + _safe_int(bucket.get("phase2_bonuses", 0))))
        return {"phase1_passed": p1_passed, "phase2_score": p2_score, "license_earned": p1_passed and p2_score >= 50}
    if arc_key == "remedial_course":
        return {
            "remedial_sessions_passed": max(0, _safe_int(bucket.get("remedial_sessions_passed", 0))),
            "cooperation_score": max(0, min(100, _safe_int(bucket.get("cooperation_score", 0)))),
            "license_retest_passed": bool(bucket.get("license_retest_passed", False)),
        }
    if arc_key == "shie_hassaikai":
        raid = max(0, min(100, _safe_int(bucket.get("intel_gathered", 0)) * 3 + _safe_int(bucket.get("eri_protection_score", 0)) * 4 + _safe_int(bucket.get("combat_support_impact", 0)) * 3))
        return {"raid_contribution": raid}
    if arc_key == "school_festival":
        score = max(0, min(100, _safe_int(bucket.get("morale_contribution", 0)) * 4 + _safe_int(bucket.get("performance_or_logistics_score", 0)) * 4 + (20 if bucket.get("disruption_prevented") else 0)))
        return {"festival_success_score": score}
    if arc_key == "joint_training":
        won = bool(bucket.get("match_won"))
        margin = _safe_int(bucket.get("opponents_captured", 0)) - _safe_int(bucket.get("teammates_lost", 0))
        score = max(0, min(100, (50 if won else 20) + margin * 8 + _safe_int(bucket.get("adaptation_bonus", 0)) * 3))
        return {"match_won": won, "tactical_score": score}
    if arc_key == "endeavor_agency":
        tempo = max(0, min(100, _safe_float(bucket.get("response_speed_score", 0)) * 4 + _safe_float(bucket.get("parallel_processing_mastery", 0)) * 0.4 + _safe_float(bucket.get("civilian_saves", 0)) * 5))
        return {"field_tempo_rating": round(tempo)}
    if arc_key == "war_arc":
        impact = max(0, min(100, _safe_int(bucket.get("evacuation_count", 0)) * 2 + _safe_int(bucket.get("frontline_hold_score", 0)) * 4 + _safe_int(bucket.get("plf_neutralized", 0)) * 8 + _safe_int(bucket.get("ally_saves", 0)) * 10 - _safe_int(bucket.get("exhaustion_strain", 0)) * 2))
        return {"war_impact_score": impact}
    if arc_key == "final_war":
        peak = max(0, min(100, _safe_float(bucket.get("alliance_coordination", 0)) * 3 + _safe_float(bucket.get("civilian_shelter_morale", 0)) * 2 + _safe_float(bucket.get("key_villain_disruption", 0)) * 3 + _safe_float(bucket.get("quirk_mastery_peak", 0)) * 0.2))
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

    def _npc_mentioned(npc_name: str, text: str) -> bool:
        n_low = npc_name.lower()
        if n_low in text:
            return True
        aliases = CHARACTER_ALIASES.get(npc_name, [])
        if any(al in text for al in aliases):
            return True
        return any(tok in text for tok in re.findall(r"[a-z]{4,}", n_low))

    matched_rel_scores = [
        int(score) for npc, score in rels.items()
        if isinstance(score, (int, float)) and _npc_mentioned(npc, action_lower)
    ]
    if not matched_rel_scores:
        matched_rel_scores = [
            int(score) for npc, score in rels.items()
            if isinstance(score, (int, float)) and _npc_mentioned(npc, npcs_lower)
        ]
    rel_score = max(matched_rel_scores) if matched_rel_scores else 30

    npcs_list = [str(x).strip() for x in (ledger.get("npcs_present") or []) if str(x).strip() and "none" not in str(x).lower()]
    has_social_context = bool(npcs_list) or bool(matched_rel_scores) or action_has_female or action_has_male or any(
        w in action_lower for w in ("say", "ask", "talk", "speak", "tell", "reply", "greet", "nod", "answer")
    )

    # 1. Social / Charisma D100 (Slow-burn introvert; awkward around women)
    if not has_social_context:
        soc_roll = None
        soc_target = None
        soc_context = "solo action (no active social interaction)"
        soc_tier = "N/A_SOLO (No social check needed)"
    else:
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
    mastery = int(player.get("quirk_training_mastery", 0))

    strat_target = 30 + (10 if strain >= 50 else 0) - (5 if mastery >= 40 else 0) - (5 if mastery >= 75 else 0)
    strat_target = max(15, min(65, strat_target))
    strat_roll = random.randint(1, 100)
    if strat_roll >= 75:
        strat_tier = "BRILLIANT_READ (Spots optimal tactical angle, synergy, or hidden hazard)"
    elif strat_roll >= strat_target:
        strat_tier = "SOLID_PLAN (Sound, well-reasoned tactical approach)"
    else:
        strat_tier = "FLAWED_READ (Overthinks a detail or misses an unexpected variable)"

    # 3. Tactics / Execution D100 (Physical & Quirk execution)
    h_stat = player.get("health_status", "Healthy")
    injury_pen = 8 if h_stat == "Minor Injuries" else 20 if h_stat == "Severely Injured" else 35 if h_stat == "Hospitalized" else 0
    exec_target = 45 + (15 if stamina < 40 else 0) + (15 if strain >= 60 else 0) + injury_pen - (5 if mastery >= 40 else 0) - (5 if mastery >= 75 else 0)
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
        "social_charisma": {"roll": soc_roll, "needed": f"{soc_target}+" if soc_target is not None else "N/A", "context": soc_context, "outcome": soc_tier},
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

    # Stage 1: Severity D100 (lock existing severity while active unless condition worsened)
    sev_roll = random.randint(1, 100)
    sev_rank = {
        "None": 0,
        "Minor (Fatigue / Strain)": 1,
        "Minor (Surface)": 2,
        "Moderate (Lingering)": 3,
        "Severe (Deep)": 4,
        "Critical (Hospital-Grade)": 5,
    }
    if health == "Hospitalized":
        rolled_severity = "Critical (Hospital-Grade)" if sev_roll <= 70 else "Severe (Deep)"
    elif health == "Severely Injured":
        rolled_severity = "Severe (Deep)" if sev_roll <= 75 else "Critical (Hospital-Grade)" if sev_roll > 90 else "Moderate (Lingering)"
    elif health == "Minor Injuries" or injuries:
        rolled_severity = "Moderate (Lingering)" if sev_roll <= 60 else "Minor (Surface)"
    else:
        rolled_severity = "Minor (Fatigue / Strain)" if sev_roll <= 80 else "Moderate (Lingering)"

    if tracker.get("active") and tracker.get("severity") in sev_rank:
        existing_sev = tracker["severity"]
        severity = rolled_severity if sev_rank[rolled_severity] > sev_rank[existing_sev] else existing_sev
    else:
        severity = rolled_severity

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

    # Stage 3: Amount Recovered (scaled against remaining duration + D100 quality, full restore at 100%)
    added_hours = max(0.0, float(elapsed_minutes) / 60.0)
    prev_elapsed = float(tracker.get("elapsed_hours", 0.0))
    req_hours = max(0.5, float(tracker.get("required_hours", 1.0)))
    remaining_hours = max(0.25, req_hours - prev_elapsed)
    tracker["elapsed_hours"] = round(prev_elapsed + added_hours, 2)

    amt_roll = random.randint(1, 100)
    quality_mult = 0.8 + (amt_roll / 100.0) * 0.4  # 0.8x to 1.2x based on D100 recovery quality
    total_progress_fraction = min(1.0, float(tracker["elapsed_hours"]) / req_hours)
    fully_recovered = total_progress_fraction >= 1.0

    stamina_missing = max(0, 100 - stamina)
    if fully_recovered:
        stamina_gain = stamina_missing
        strain_relief = strain
    elif added_hours > 0:
        step_fraction = min(1.0, (added_hours / remaining_hours) * quality_mult)
        stamina_gain = round(stamina_missing * step_fraction)
        strain_relief = round(strain * step_fraction)
    else:
        stamina_gain = 0
        strain_relief = 0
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
        outcome = "PARTIAL_SUCCESS (Landed the hit or created an opening, pushing target back but opponent is still standing)"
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
    p["quirk"] = "ARC THREADS — Emitter"
    p.pop("quirk_awakened", None)
    p.pop("awakening_chance", None)
    p.pop("passive_strands_active", None)
    p.pop("active_kinetic_strands_used", None)
    old_slingshot = bool(p.pop("reverse_cobweb_slingshot_unlocked", False))
    if "Bio-" in str(p.get("quirk_stage", "")) or "Awakened" in str(p.get("quirk_stage", "")):
        p["quirk_stage"] = "Entrance Exam Baseline (30–40 Arc Threads)"
    p.setdefault("quirk_stage", "Entrance Exam Baseline (30–40 Arc Threads)")
    legacy_mode_map = {
        "Active Arc Steps (Pull / Push / Wall-Clinging)": SENSORY_MODE_OPTIONS[2],
        "High-Bundle Output (30+ Arc Threads)": SENSORY_MODE_OPTIONS[3],
    }
    if p.get("sensory_mode") in legacy_mode_map:
        p["sensory_mode"] = legacy_mode_map[p["sensory_mode"]]
    elif p.get("sensory_mode") not in SENSORY_MODE_OPTIONS:
        p["sensory_mode"] = SENSORY_MODE_OPTIONS[0]
    p.setdefault("sensory_mode", SENSORY_MODE_OPTIONS[0])
    p.setdefault("sensory_strain", 0)
    p.setdefault("stamina", 100)
    p.setdefault("environment_noise_glare", SENSORY_ENVIRONMENT_OPTIONS[1])
    p.setdefault("wearing_lenses", True)
    p["name"] = "Benjamin \"Ben\" Isaiah Hanson"
    p["quirk_training_mastery"] = max(0, min(100, int(p.get("quirk_training_mastery", 0))))
    p["supersonic_slingshot_unlocked"] = bool(p.get("supersonic_slingshot_unlocked", old_slingshot))
    p["arc_threads_used"] = max(0, int(p.get("arc_threads_used", 0)))
    p["last_pull_threads"] = max(0, int(p.get("last_pull_threads", 0)))
    p["last_push_threads"] = max(0, int(p.get("last_push_threads", 0)))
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
    state.setdefault("arc_summaries", [])
    return state


@st.cache_data(show_spinner=False)
def _read_template_json(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_template():
    state = copy.deepcopy(_read_template_json(_get_template_path()))
    state["game_state"] = copy.deepcopy(DEFAULT_GAME_STATE)
    state["arc_metrics"] = copy.deepcopy(DEFAULT_ARC_METRICS)
    state["relationships"] = {}
    state["memory_log"] = []
    state["story_so_far"] = ""
    state["active_scene_ledger"] = copy.deepcopy(DEFAULT_SCENE_LEDGER)
    state["canon_divergence_log"] = []
    state["arc_summaries"] = []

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
    p["quirk"] = "ARC THREADS — Emitter"
    p["quirk_stage"] = "Entrance Exam Baseline (30–40 Arc Threads)"
    p["sensory_mode"] = SENSORY_MODE_OPTIONS[0]
    p["sensory_strain"] = 0
    p["stamina"] = 100
    p["environment_noise_glare"] = SENSORY_ENVIRONMENT_OPTIONS[1]
    p["wearing_lenses"] = True
    p["quirk_training_mastery"] = 0
    p["supersonic_slingshot_unlocked"] = False
    p["arc_threads_used"] = 0
    p["last_pull_threads"] = 0
    p["last_push_threads"] = 0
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
            "You arrive at U.A. High's towering main gates in your black Aldera middle school uniform (going without glasses as usual, fine details past 20 feet softening slightly), "
            "the cool February air leaving your hands and feet slightly chilly as examinees file past toward check-in. "
            "Your hands are unthreaded at your sides as you take in the scattered chatter and steady movement of the crowd around you. "
            "The **written exam runs from 09:00 to 10:30** first, followed by **Present Mic's auditorium briefing at 10:45** before the practical test. "
            "What do you do?"
        ),
        "state_snapshot": _make_snapshot(state)
    }


def load_slot(slot_name="Main"):
    if os.path.exists(SAVE_FILE):
        with open(SAVE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if "state" in data and "messages" in data:
            return _ensure_state_defaults(data["state"]), data["messages"]
    state = load_template()
    messages = [opening_message(state)]
    save_slot(slot_name, state, messages)
    return state, messages


def _prune_old_snapshots(messages, keep_last: int = 20):
    """Keep state_snapshot only on the most recent N assistant messages to prevent O(N^2) RAM/disk bloat."""
    seen = 0
    for msg in reversed(messages):
        if msg.get("role") == "assistant" and "state_snapshot" in msg:
            seen += 1
            if seen > keep_last:
                msg.pop("state_snapshot", None)


def _atomic_write_json(path: str, payload: dict):
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp_path, path)


def save_slot(slot_name, state, messages):
    _prune_old_snapshots(messages, keep_last=20)
    _atomic_write_json(SAVE_FILE, {"state": state, "messages": messages})


def save_quicksave(slot_name, state, messages):
    _prune_old_snapshots(messages, keep_last=20)
    _atomic_write_json(QUICKSAVE_FILE, {"state": state, "messages": messages})


def load_quicksave(slot_name="Main"):
    if os.path.exists(QUICKSAVE_FILE):
        with open(QUICKSAVE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if "state" in data and "messages" in data:
            return _ensure_state_defaults(data["state"]), data["messages"]
    return None, None


def activate_slot(slot_name="Main"):
    loaded_state, loaded_msgs = load_slot(slot_name)
    st.session_state.active_slot = "Main"
    st.session_state.game_state = loaded_state
    st.session_state.messages = loaded_msgs
    st.session_state.editing_idx = None
    st.session_state.pending_generation = False
    st.session_state.pending_continue = False
    st.session_state.pending_play_for_me = False
    st.session_state.pending_update = False
    st.session_state.pending_roll_directive = None
    st.session_state.undo_history = []
    st.session_state.redo_history = []


def reset_slot(slot_name="Main"):
    state = load_template()
    messages = [opening_message(state)]
    save_slot(slot_name, state, messages)
    st.session_state.game_state = state
    st.session_state.messages = messages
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
        "stamina", "environment_noise_glare", "wearing_lenses", "quirk_training_mastery",
        "supersonic_slingshot_unlocked", "arc_threads_used", "last_pull_threads", "last_push_threads",
        "exam_results_revealed", "scene_location", "health_status",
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
    fresh["arc_summaries"] = copy.deepcopy(current_state.get("arc_summaries", []))

    fresh = _ensure_state_defaults(fresh)
    save_slot(slot_name, fresh, messages)
    st.session_state.game_state = fresh
    st.session_state.pending_update = False


def push_undo(state, messages):
    _prune_old_snapshots(messages, keep_last=20)
    history = st.session_state.setdefault("undo_history", [])
    history.append(copy.deepcopy({"state": state, "messages": messages}))
    if len(history) > 15:
        history.pop(0)
    st.session_state.redo_history = []


_SYSTEM_ALERT_RE = re.compile(
    r"\n\n>\s*(?:\*\*)?\*?(?:\[(?:5–15m Breather|HEAVY ARC THREAD STRAIN|Early Arc Thread Strain|Recovery Complete|Recovery Progress|HIGH SENSORY STRAIN|HIGH-CHARGE SATURATION|UNSUITED G-FORCE LOAD|PER-ACTION G-FORCE|DECEASED)[^\n]*)",
    flags=re.IGNORECASE,
)


def clean_message_for_llm(msg):
    text = re.split(r"\n\n---\n\*`", msg["content"])[0]
    text = _SYSTEM_ALERT_RE.sub("", text).rstrip()
    return {"role": msg["role"], "content": text}


def _safe_float(val, default=0.0):
    import math
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        f = float(val)
        return f if math.isfinite(f) else default
    if isinstance(val, str):
        m = re.search(r"-?\d+(?:\.\d+)?", val)
        if m:
            f = float(m.group(0))
            return f if math.isfinite(f) else default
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


def _advance_calendar_seconds(cal, seconds_elapsed: int):
    if seconds_elapsed <= 0:
        return
    rem = int(cal.get("seconds_remainder", 0)) + int(seconds_elapsed)
    mins, new_rem = divmod(rem, 60)
    cal["seconds_remainder"] = new_rem
    if mins > 0:
        _advance_calendar(cal, mins)


def _parse_hhmm_minutes(time_str: str) -> int:
    try:
        hh, mm = [int(x) for x in str(time_str).strip().split(":")[:2]]
        return hh * 60 + mm
    except Exception:
        return 8 * 60 + 30


def _get_active_timed_event(state: dict) -> dict | None:
    """Return strict start/end clock bounds when Ben is inside a canon timed exam/event."""
    player = state.get("player", {})
    gs = state.get("game_state", {})
    cal = player.get("calendar", {})
    arc_order = int(gs.get("current_arc_order", 1))
    month = str(cal.get("month", ""))
    day = int(cal.get("day", 1))
    cur_min = _parse_hhmm_minutes(cal.get("time", "08:30"))
    cur_sec = cur_min * 60 + int(cal.get("seconds_remainder", 0))
    loc = str(player.get("scene_location", "")).lower()

    # Feb 26 Written Exam: 09:00 - 10:30 SHARP
    if arc_order == 1 and month == "February" and day == 26 and (9 * 60 <= cur_min < 10 * 60 + 30):
        if "written" in loc or cur_min < 10 * 60 + 30:
            end_sec = (10 * 60 + 30) * 60
            return {
                "name": "U.A. Written Entrance Exam",
                "start_str": "09:00",
                "end_str": "10:30",
                "end_min": 10 * 60 + 30,
                "remaining_secs": max(0, end_sec - cur_sec),
                "duration_min": 90,
            }

    # Feb 26 Practical Exam (Battle Center C): 11:30 - 11:40 SHARP (10:00 limit)
    if arc_order == 1 and month == "February" and day == 26 and (11 * 60 + 30 <= cur_min < 11 * 60 + 40):
        if "battle center" in loc or "practical" in loc or "arena" in loc or "exam" in loc:
            end_sec = (11 * 60 + 40) * 60
            return {
                "name": "U.A. Battle Center C Practical Exam (10-Minute Limit)",
                "start_str": "11:30",
                "end_str": "11:40",
                "end_min": 11 * 60 + 40,
                "remaining_secs": max(0, end_sec - cur_sec),
                "duration_min": 10,
            }

    # Jul 5 First-Term Practical Final Exam: 13:25 - 13:55 SHARP (30:00 limit)
    if month == "July" and day == 5 and (13 * 60 + 25 <= cur_min < 13 * 60 + 55):
        if "practical" in loc or "exam" in loc or "ground" in loc:
            end_sec = (13 * 60 + 55) * 60
            return {
                "name": "First-Term Practical Final Exam (30-Minute Limit)",
                "start_str": "13:25",
                "end_str": "13:55",
                "end_min": 13 * 60 + 55,
                "remaining_secs": max(0, end_sec - cur_sec),
                "duration_min": 30,
            }

    return None


def _enforce_timed_event_clock(pre_ev: dict | None, state: dict, narrative: str = "", user_action: str = ""):
    """Clamp/snap calendar clock to the timed event's exact end_str unless an outside interruption occurred."""
    if not pre_ev:
        return
    combined = f"{user_action} {narrative}".lower()
    # Allow overshoot only if an explicit outside interruption/emergency broke the timer
    if any(k in combined for k in ("villain attack", "ambush", "alarm", "evacuat", "exam halted", "exam suspended", "cancelled")):
        return
    cal = state["player"]["calendar"]
    cur_min = _parse_hhmm_minutes(cal.get("time", "08:30"))
    end_min = int(pre_ev["end_min"])
    ended_in_prose = any(k in narrative.lower() for k in (
        "time's up", "time is up", "buzzer", "horn blares", "horn sounds",
        "exam is over", "practical exam ends", "pencils down", "put your pencils down",
    ))
    if cur_min > end_min or (ended_in_prose and cur_min != end_min):
        cal["time"] = pre_ev["end_str"]
        cal["seconds_remainder"] = 0


STORY_MILESTONES = [
    (1, "February", 26, "09:00", "U.A. Written Exam (09:00–10:30)", "U.A. High — Written Exam Hall"),
    (1, "February", 26, "10:45", "Present Mic's Main Auditorium Briefing", "U.A. High — Main Auditorium"),
    (1, "February", 26, "11:30", "Battle Center C Practical Exam", "U.A. High — Battle Center C"),
    (1, "March", 5, "15:30", "U.A. Acceptance Hologram Results", "Hanson Residence — Kitchen/Living Room"),
    (2, "April", 7, "08:25", "Integration Orientation & Hound Dog's 8-Event Quirk Apprehension Test", "U.A. High — Integration Homeroom"),
    (3, "April", 8, "13:25", "Separate Ground Beta Drills with Hound Dog", "U.A. High — Ground Beta (Integration Sector)"),
    (4, "April", 9, "12:40", "Gate Reporters & Level 3 Security Breach Panic", "U.A. High — Lunch Rush Cafeteria"),
    (4, "April", 17, "08:25", "Ben's First Day Joining Class 1-A & U.S.J. Ambush", "U.A. High — Class 1-A Homeroom"),
    (6, "May", 6, "09:00", "U.A. Sports Festival", "U.A. Sports Festival Stadium"),
    (6, "May", 9, "13:25", "Hero Name Presentation ('Sanctus')", "U.A. High — Class 1-A Homeroom"),
    (7, "May", 13, "08:30", "Pro Hero Internships Begin", "Musutafu Train Station"),
    (7, "May", 15, "20:00", "Hosu City Incident / Hero Killer Stain", "Hosu City"),
    (9, "July", 1, "08:30", "First-Term Written Final Exams", "U.A. High — Integration Homeroom"),
    (9, "July", 5, "13:25", "First-Term Practical Final Exam", "U.A. High — Practical Exam Ground"),
    (9, "July", 7, "14:00", "Kiyashi Ward Shopping Mall", "Kiyashi Ward Shopping Mall"),
    (11, "July", 21, "09:00", "I-Island Expo", "I-Island"),
    (13, "August", 2, "08:00", "Summer Training Camp & Vanguard Action Squad", "Pussycats' Forest Training Camp"),
    (14, "August", 7, "19:30", "Kamino Hideout Raid", "Kamino Ward, Yokohama"),
    (15, "August", 20, "09:00", "Heights Alliance Dorm Move-In", "U.A. High — Heights Alliance"),
    (15, "August", 22, "13:25", "Development Studio Upgrade — Sanctus Mark II Suit", "U.A. High — Development Studio"),
    (15, "September", 1, "08:30", "Provisional Hero License Exam", "Takoba National Stadium"),
    (18, "September", 27, "08:00", "Shie Hassaikai Raid", "Shie Hassaikai Compound"),
    (20, "November", 9, "09:00", "U.A. School Festival", "U.A. High — Main Campus"),
    (22, "November", 25, "14:00", "Pro Hero Billboard & Hood Nomu", "U.A. Dorms / Kyushu"),
    (24, "November", 29, "13:25", "Joint Training Arc (1-A vs 1-B)", "U.A. High — Ground Gamma"),
    (26, "December", 14, "08:30", "Nabu Island Hero Work", "Nabu Island"),
    (26, "December", 24, "18:00", "Heights Alliance Christmas Eve", "Heights Alliance Common Room"),
    (27, "January", 1, "09:00", "Endeavor Agency Work-Study", "Endeavor Hero Agency"),
    (29, "March", 28, "06:00", "Paranormal Liberation War", "Jaku Hospital / Gunga Mountain Villa"),
    (30, "April", 3, "09:00", "Dark Hero Arc", "U.A. Barrier / Musutafu"),
    (33, "May", 4, "10:00", "U.A. Traitor & Final Preparation", "U.A. High — Heights Alliance"),
    (35, "May", 9, "08:00", "Final War", "Troy / Final Battlefield"),
]


def _academic_sort_key(arc_order: int, month: str, day: int, time_str: str):
    m_idx = MONTHS.index(month) if month in MONTHS else 1
    if arc_order >= 27 and m_idx in (1, 2, 3, 4):
        seq_m = 12 + m_idx
    elif m_idx == 0:
        seq_m = 12
    else:
        seq_m = m_idx
    try:
        hh, mm = [int(x) for x in str(time_str).split(":")[:2]]
    except Exception:
        hh, mm = 8, 30
    return (seq_m, int(day), hh * 60 + mm)


def _calendar_days_between(cur_arc: int, m1: str, d1: int, tgt_arc: int, m2: str, d2: int) -> int:
    """Exact day difference across the academic calendar using MONTH_DAYS."""
    k1 = _academic_sort_key(cur_arc, m1, d1, "00:00")
    k2 = _academic_sort_key(tgt_arc, m2, d2, "00:00")
    if k2 <= k1:
        return 0
    seq1, day1, _ = k1
    seq2, day2, _ = k2
    if seq1 == seq2:
        return max(0, day2 - day1)
    # Sum remaining days in start month + full intermediate months + target day
    m_start = MONTHS[seq1 % 12]
    total = MONTH_DAYS.get(m_start, 30) - day1
    for s in range(seq1 + 1, seq2):
        total += MONTH_DAYS.get(MONTHS[s % 12], 30)
    total += day2
    return max(0, total)


_WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def _get_academic_weekday(arc_order: int, month: str, day: int) -> str:
    """Exact weekday anchored to Feb 26 (Year 1) = Wednesday across the full 2-year academic timeline."""
    days_from_feb26 = _calendar_days_between(1, "February", 26, max(1, int(arc_order)), month, int(day))
    return _WEEKDAYS[(2 + days_from_feb26) % 7]


def _sanitize_hhmm(time_str: str, fallback: str = "08:30") -> str:
    try:
        parts = str(time_str).strip().split(":")
        hh = max(0, min(23, int(parts[0])))
        mm = max(0, min(59, int(parts[1]))) if len(parts) > 1 else 0
        return f"{hh:02d}:{mm:02d}"
    except Exception:
        return fallback


NAMED_MILESTONE_KEYWORDS = [
    ("first day of ua", "April", 7, "08:25"),
    ("first day of u.a.", "April", 7, "08:25"),
    ("first day", "April", 7, "08:25"),
    ("orientation", "April", 7, "08:25"),
    ("quirk apprehension", "April", 7, "08:25"),
    ("apprehension", "April", 7, "08:25"),
    ("april 7", "April", 7, "08:25"),
    ("written exam", "February", 26, "09:00"),
    ("present mic", "February", 26, "10:45"),
    ("auditorium", "February", 26, "10:45"),
    ("briefing", "February", 26, "10:45"),
    ("battle center", "February", 26, "11:30"),
    ("practical exam", "February", 26, "11:30"),
    ("hologram", "March", 5, "15:30"),
    ("results", "March", 5, "15:30"),
    ("march 5", "March", 5, "15:30"),
    ("battle trial", "April", 8, "13:25"),
    ("ground beta", "April", 8, "13:25"),
    ("april 8", "April", 8, "13:25"),
    ("reporters", "April", 9, "12:40"),
    ("level 3", "April", 9, "12:40"),
    ("alarm", "April", 9, "12:40"),
    ("april 9", "April", 9, "12:40"),
    ("usj", "April", 17, "08:25"),
    ("u.s.j.", "April", 17, "08:25"),
    ("april 17", "April", 17, "08:25"),
    ("sports festival", "May", 6, "09:00"),
    ("hero name", "May", 9, "13:25"),
    ("sanctus", "May", 9, "13:25"),
    ("internship", "May", 13, "08:30"),
    ("internships", "May", 13, "08:30"),
    ("hosu", "May", 15, "20:00"),
    ("stain", "May", 15, "20:00"),
    ("written finals", "July", 1, "08:30"),
    ("final exams", "July", 1, "08:30"),
    ("practical finals", "July", 5, "13:25"),
    ("kiyashi", "July", 7, "14:00"),
    ("mall", "July", 7, "14:00"),
    ("i-island", "July", 21, "09:00"),
    ("forest camp", "August", 2, "08:00"),
    ("training camp", "August", 2, "08:00"),
    ("camp", "August", 2, "08:00"),
    ("kamino", "August", 7, "19:30"),
    ("heights alliance", "August", 20, "09:00"),
    ("mark ii", "August", 22, "13:25"),
    ("mark 2", "August", 22, "13:25"),
    ("suit upgrade", "August", 22, "13:25"),
    ("costume upgrade", "August", 22, "13:25"),
    ("dorms", "August", 20, "09:00"),
    ("dorm", "August", 20, "09:00"),
    ("provisional license", "September", 1, "08:30"),
    ("license exam", "September", 1, "08:30"),
    ("shie hassaikai", "September", 27, "08:00"),
    ("overhaul", "September", 27, "08:00"),
    ("school festival", "November", 9, "09:00"),
    ("hood", "November", 25, "14:00"),
    ("joint training", "November", 29, "13:25"),
    ("nabu", "December", 14, "08:30"),
    ("christmas", "December", 24, "18:00"),
    ("endeavor agency", "January", 1, "09:00"),
    ("plf war", "March", 28, "06:00"),
    ("liberation war", "March", 28, "06:00"),
    ("dark hero", "April", 3, "09:00"),
    ("traitor", "May", 4, "10:00"),
    ("final war", "May", 9, "08:00"),
]


def _apply_skip_command(state: dict, raw_cmd: str):
    """Parse and execute /skip [to <target>|block|day|N days|event|arc] [in-between notes]. Returns (ok, message, directive)."""
    stripped = raw_cmd.strip()
    after_cmd = re.sub(r"^/skip\b", "", stripped, flags=re.IGNORECASE).strip()
    if not after_cmd or after_cmd.lower() in ("help", "?"):
        return False, (
            "**Skip Commands:** `/skip block`, `/skip day` (or `/skip 3 days`), `/skip event`, `/skip arc`, "
            "or `/skip to <milestone>` (e.g., `/skip to first day`, `/skip to USJ`). "
            "You can write what Ben did in between right after the command!"
        ), None

    player = state["player"]
    gs = state["game_state"]
    cal = player["calendar"]
    ledger = state.setdefault("active_scene_ledger", copy.deepcopy(DEFAULT_SCENE_LEDGER))
    cur_arc = int(gs.get("current_arc_order", 1))
    elapsed_hours = 0.0
    label = ""
    in_between_notes = ""

    # 1. Check for `/skip to <named milestone> [in-between notes]`
    to_match = re.match(r"^(?:to\s+)(.+)$", after_cmd, flags=re.IGNORECASE)
    matched_milestone = None
    if to_match:
        rest = to_match.group(1).strip()
        rest_low = rest.lower()
        for kw, m_mon, m_day, m_time in NAMED_MILESTONE_KEYWORDS:
            if rest_low.startswith(kw):
                matched_milestone = next(
                    (m for m in STORY_MILESTONES if m[1] == m_mon and m[2] == m_day and m[3] == m_time),
                    None
                )
                in_between_notes = rest[len(kw):].lstrip(" :;,-—").strip()
                break
        if not matched_milestone:
            # Fuzzy search anywhere in first ~40 chars
            for kw, m_mon, m_day, m_time in NAMED_MILESTONE_KEYWORDS:
                idx = rest_low.find(kw)
                if idx != -1 and idx <= 20:
                    matched_milestone = next(
                        (m for m in STORY_MILESTONES if m[1] == m_mon and m[2] == m_day and m[3] == m_time),
                        None
                    )
                    in_between_notes = rest[idx + len(kw):].lstrip(" :;,-—").strip()
                    break
        if not matched_milestone:
            return False, (
                f"Could not match skip target `{rest}`. Try `/skip event`, `/skip arc`, `/skip day`, `/skip block`, "
                "or `/skip to first day`, `/skip to results`, `/skip to USJ`, `/skip to sports festival`, etc."
            ), None

    if matched_milestone:
        target_arc, t_month, t_day, t_time, t_label, t_loc = matched_milestone
        day_diff = _calendar_days_between(cur_arc, cal.get("month", "February"), int(cal.get("day", 26)), target_arc, t_month, t_day)
        elapsed_hours = max(1.0, day_diff * 24.0)
        cal["month"] = t_month
        cal["day"] = t_day
        cal["time"] = t_time
        cal["day_counter"] = int(cal.get("day_counter", 1)) + day_diff
        cal["seconds_remainder"] = 0
        player["scene_location"] = t_loc
        gs["current_arc_order"] = target_arc
        arc_entry = get_active_arc(state, target_arc)
        if arc_entry and arc_entry.get("title"):
            gs["current_arc_name"] = arc_entry["title"]
        player["current_arc_order"] = gs["current_arc_order"]
        player["current_arc_name"] = gs["current_arc_name"]
        if target_arc >= 2 and gs.get("enrollment_status") == "APPLICANT":
            player["exam_results_revealed"] = True
            gs["enrollment_status"] = "INTEGRATION_HERO"
        player["arc_threads_used"] = 0
        label = t_label
    else:
        # 2. Structured `/skip block|day|N days|event|arc [in-between notes]`
        m_days = re.match(r"^(\d+)\s*days?\b(.*)$", after_cmd, flags=re.IGNORECASE)
        m_kw = re.match(r"^(block|period|day|days|event|arc)\b(.*)$", after_cmd, flags=re.IGNORECASE)
        if m_days:
            n_days = max(1, min(30, int(m_days.group(1))))
            sub = "day"
            in_between_notes = m_days.group(2).lstrip(" :;,-—").strip()
        elif m_kw:
            sub = m_kw.group(1).lower()
            n_days = 1
            in_between_notes = m_kw.group(2).lstrip(" :;,-—").strip()
        else:
            return False, "Unknown skip target. Use `/skip block`, `/skip day`, `/skip event`, `/skip arc`, or `/skip to <milestone>`.", None

        if sub in ("block", "period"):
            try:
                hh, mm = [int(x) for x in str(cal.get("time", "08:30")).split(":")[:2]]
            except Exception:
                hh, mm = 8, 30
            cur_mins = hh * 60 + mm
            if is_entrance_exam_arc(state) and cal.get("month") == "February" and int(cal.get("day", 26)) == 26:
                exam_blocks = [
                    (9 * 60, "09:00", "Written Exam (09:00–10:30)", "U.A. High — Written Exam Hall"),
                    (10 * 60 + 45, "10:45", "Present Mic's Main Auditorium Briefing", "U.A. High — Main Auditorium"),
                    (11 * 60 + 30, "11:30", "Battle Center C Practical Exam", "U.A. High — Battle Center C"),
                    (11 * 60 + 40, "11:40", "Practical Exam Buzzer & Dismissal", "U.A. High — Battle Center C Exit"),
                ]
                nxt = next((b for b in exam_blocks if b[0] > cur_mins), None)
                if nxt:
                    elapsed_hours = (nxt[0] - cur_mins) / 60.0
                    cal["time"] = nxt[1]
                    cal["seconds_remainder"] = 0
                    player["scene_location"] = nxt[3]
                    label = nxt[2]
                else:
                    elapsed_hours = 20.0
                    _advance_calendar(cal, 24 * 60 - cur_mins + 8 * 60)
                    cal["seconds_remainder"] = 0
                    player["scene_location"] = "Hanson Residence"
                    label = "Next Morning (Post-Exam)"
            else:
                day_blocks = [
                    (8 * 60 + 25, "08:25", "Morning Homeroom (Hound Dog)", "U.A. High — Integration Homeroom"),
                    (8 * 60 + 45, "08:45", "Period 1", "U.A. High — Integration Homeroom"),
                    (9 * 60 + 45, "09:45", "Period 2", "U.A. High — Integration Homeroom"),
                    (10 * 60 + 45, "10:45", "Period 3", "U.A. High — Integration Homeroom"),
                    (11 * 60 + 45, "11:45", "Period 4", "U.A. High — Integration Homeroom"),
                    (12 * 60 + 35, "12:35", "Lunch Break (Lunch Rush Cafeteria)", "U.A. High — Lunch Rush Cafeteria"),
                    (13 * 60 + 25, "13:25", "Periods 5 & 6 (Department Block)", "U.A. High — Integration / Ground Beta"),
                    (15 * 60 + 20, "15:20", "Afternoon Dismissal (Hound Dog)", "U.A. High — Integration Homeroom"),
                    (16 * 60 + 30, "16:30", "After-School / Evening", "Hanson Residence / Dorms"),
                ]
                nxt = next((b for b in day_blocks if b[0] > cur_mins), None)
                if nxt:
                    elapsed_hours = (nxt[0] - cur_mins) / 60.0
                    cal["time"] = nxt[1]
                    cal["seconds_remainder"] = 0
                    player["scene_location"] = nxt[3]
                    label = nxt[2]
                else:
                    elapsed_hours = (24 * 60 - cur_mins + 8 * 60 + 25) / 60.0
                    _advance_calendar(cal, 24 * 60 - cur_mins + 8 * 60 + 25)
                    cal["seconds_remainder"] = 0
                    label = "Next Morning (08:25)"
            player["arc_threads_used"] = 0

        elif sub in ("day", "days"):
            _advance_calendar(cal, n_days * 1440)
            cal["time"] = "08:25" if gs.get("enrollment_status") == "INTEGRATION_HERO" else "08:00"
            cal["seconds_remainder"] = 0
            elapsed_hours = float(n_days * 24)
            player["arc_threads_used"] = 0
            label = f"Skipped {n_days} day(s) -> {cal['month']} {cal['day']} · {cal['time']}"

        elif sub == "event":
            cur_key = _academic_sort_key(cur_arc, cal.get("month", "February"), int(cal.get("day", 26)), cal.get("time", "08:30"))
            nxt_m = next((m for m in STORY_MILESTONES if _academic_sort_key(m[0], m[1], m[2], m[3]) > cur_key), None)
            if not nxt_m:
                return False, "Already at or past the final milestone in the timeline.", None
            target_arc, t_month, t_day, t_time, t_label, t_loc = nxt_m
            day_diff = _calendar_days_between(cur_arc, cal.get("month", "February"), int(cal.get("day", 26)), target_arc, t_month, t_day)
            elapsed_hours = max(1.0, day_diff * 24.0)
            cal["month"] = t_month
            cal["day"] = t_day
            cal["time"] = t_time
            cal["day_counter"] = int(cal.get("day_counter", 1)) + day_diff
            cal["seconds_remainder"] = 0
            player["scene_location"] = t_loc
            gs["current_arc_order"] = target_arc
            arc_entry = get_active_arc(state, target_arc)
            if arc_entry and arc_entry.get("title"):
                gs["current_arc_name"] = arc_entry["title"]
            player["current_arc_order"] = gs["current_arc_order"]
            player["current_arc_name"] = gs["current_arc_name"]
            if target_arc >= 2 and gs.get("enrollment_status") == "APPLICANT":
                player["exam_results_revealed"] = True
                gs["enrollment_status"] = "INTEGRATION_HERO"
            player["arc_threads_used"] = 0
            label = t_label

        elif sub == "arc":
            next_order = cur_arc + 1
            nxt_m = next((m for m in STORY_MILESTONES if m[0] >= next_order), None)
            arc_entry = get_active_arc(state, next_order)
            if not arc_entry and not nxt_m:
                return False, "Already at the final arc.", None
            if nxt_m:
                target_arc, t_month, t_day, t_time, t_label, t_loc = nxt_m
            else:
                target_arc = next_order
                t_month, t_day, t_time = cal.get("month", "February"), int(cal.get("day", 26)), "08:25"
                t_label = arc_entry.get("title", f"Arc {next_order}")
                t_loc = player.get("scene_location", "U.A. High")
            day_diff = max(1, _calendar_days_between(cur_arc, cal.get("month", "February"), int(cal.get("day", 26)), target_arc, t_month, t_day))
            elapsed_hours = float(day_diff * 24)
            cal["month"] = t_month
            cal["day"] = t_day
            cal["time"] = t_time
            cal["day_counter"] = int(cal.get("day_counter", 1)) + day_diff
            cal["seconds_remainder"] = 0
            player["scene_location"] = t_loc
            gs["current_arc_order"] = target_arc
            if arc_entry and arc_entry.get("title"):
                gs["current_arc_name"] = arc_entry["title"]
            else:
                gs["current_arc_name"] = t_label
            player["current_arc_order"] = gs["current_arc_order"]
            player["current_arc_name"] = gs["current_arc_name"]
            if target_arc >= 2 and gs.get("enrollment_status") == "APPLICANT":
                player["exam_results_revealed"] = True
                gs["enrollment_status"] = "INTEGRATION_HERO"
            player["arc_threads_used"] = 0
            label = f"Arc {target_arc}: {gs['current_arc_name']}"

    if elapsed_hours > 0 and player.get("health_status") != "Deceased":
        rec_res = resolve_recovery_roll(player, elapsed_minutes=elapsed_hours * 60.0, medical_care=False)
        if rec_res.get("stamina_gain", 0) > 0:
            player["stamina"] = min(100, int(player.get("stamina", 100)) + rec_res["stamina_gain"])
        if rec_res.get("strain_relief", 0) > 0:
            player["sensory_strain"] = max(0, int(player.get("sensory_strain", 0)) - rec_res["strain_relief"])
        if rec_res.get("fully_recovered") and rec_res.get("severity") != "None":
            player["health_status"] = "Healthy"
            player["injuries"] = []

    target_arc_now = int(gs.get("current_arc_order", cur_arc))
    if target_arc_now != cur_arc and not any(
        s.get("arc_order") == cur_arc for s in state.get("arc_summaries", [])
    ):
        prev_arc_entry = get_active_arc(state, cur_arc) or {}
        prev_title = prev_arc_entry.get("title", f"Arc {cur_arc}")
        recent_mem = state.get("memory_log", [])[-4:]
        summary_text = " ".join(recent_mem) if recent_mem else f"Progressed through {prev_title}."
        if in_between_notes:
            summary_text = f"{summary_text} Transition note: {in_between_notes}".strip()
        state.setdefault("arc_summaries", []).append({
            "arc_order": cur_arc,
            "title": prev_title,
            "summary": summary_text,
        })
    ledger["exact_time"] = f"{cal['month']} {cal['day']} · {cal['time']}"
    ledger["location"] = player.get("scene_location", ledger.get("location", ""))
    between_clause = (
        f" WHAT BEN DID IN BETWEEN: {in_between_notes} — Briefly and naturally summarize how that went during the gap before opening the new scene."
        if in_between_notes else ""
    )
    directive = (
        f"[TIME SKIP COMMAND EXECUTED — Clock is now {cal['month']} {cal['day']} · {cal['time']} (Day {cal['day_counter']}) "
        f"at {player.get('scene_location')}. Milestone: {label}.{between_clause} "
        "Open this new moment immediately with Ben arriving/present at the exact updated date, time, and location.]"
    )
    # Ensure skipping past the Feb 26 Written Exam doesn't leave written_score stuck at 0
    if (int(gs.get("current_arc_order", 1)) >= 2) or (
        cal.get("month") == "February" and int(cal.get("day", 26)) == 26 and _parse_hhmm_minutes(cal.get("time", "08:30")) >= 10 * 60 + 30
    ) or cal.get("month") != "February":
        ee_bucket = get_arc_score_bucket(state["arc_metrics"], 1, get_active_arc(state, 1))
        if _safe_int(ee_bucket.get("written_score", 0)) == 0:
            ee_bucket["written_score"] = 76

    return True, label, directive

def _get_gear_tier_info(outfit_key: str) -> tuple[str, str, int, int, int]:
    """Return (tier_key, label, safe_max, buffer_max, minor_max) for single-action thread scaling."""
    if outfit_key == "hero_costume_mk2":
        return ("mark_2", "Mark II Hero Suit (Upgraded)", 30, 36, 49)
    if outfit_key == "hero_costume":
        return ("mark_1", "Mark I Hero Suit (Starter)", 15, 21, 35)
    return ("unsuited", "Unsuited (Civilian Clothes)", 9, 15, 22)


def calculate_arc_thread_physics(
    threads: int,
    target_mass_lbs: float = 170.0,
    distance_m: float = 12.0,
    gear_tier: str = "unsuited",
    pull_threads: int | None = None,
    push_threads: int | None = None,
) -> dict:
    """
    Calculate symmetrical Arc Threads Pull & Push physics for a single action (Pull + Push combined):
    - 1 Arc Thread = 3 Strands = 1/3 Ben's body weight (~56.7 lbs, or 1/3 g)
    - 3 Threads = 170 lbs = 1g (~25 mph / ~40 km/h across ~10-15m); v scales with sqrt(N)
    - Pull: draws two connected points together & magnetically tracks shifts on tagged targets
    - Push: drives two connected points apart with identical force scaling (~56.7 lbs/thread)
    - Equalized Pull + Push (N Pull == N Push): Zero backward recoil on Ben (within safe/buffer limits),
      while the target takes combined 2N impact (2x damage/force) and is blasted AWAY from Ben.
    - Resets immediately to 0 upon release/new creation.
    """
    if pull_threads is not None or push_threads is not None:
        p_pull = max(0, int(pull_threads or 0))
        p_push = max(0, int(push_threads or 0))
        n = max(1, p_pull + p_push)
        equalized = (p_pull > 0 and p_pull == p_push)
        net_recoil_threads = abs(p_push - p_pull)
        if equalized:
            recoil_status = f"Zero Backward Recoil ({p_pull} Pull + {p_push} Push equalized; 2x impact drives target away from Ben)"
        elif p_push > p_pull and p_pull > 0:
            recoil_status = f"Partial Recoil ({p_push - p_pull} excess Push threads back on Ben)"
        elif p_pull > p_push and p_push > 0:
            recoil_status = f"Pull-Dominant ({p_pull} Pull + {p_push} Push; {p_pull - p_push} net inward threads, zero backward recoil)"
        elif p_push > 0 and p_pull == 0:
            recoil_status = f"Full Push Recoil ({p_push} Push threads)"
        else:
            recoil_status = f"Pure Pull Vector ({p_pull} Pull threads, magnetic lock-on active)"
        tracking_lock = "Magnetic Lock-On Active (tracks target shifts onto tagged mark)" if p_pull > 0 else "No Pull Tether (Direct Push only)"
    else:
        p_pull = None
        p_push = None
        n = max(1, int(threads))
        equalized = False
        net_recoil_threads = n
        recoil_status = "Single-Action Total (if split evenly as N Pull + N Push, backward recoil on Ben = 0)"
        tracking_lock = "Magnetic Lock-On Active whenever Pull threads tag target"

    ben_mass = 170.0
    force_lbs = round(n * (ben_mass / 3.0), 1)
    force_newtons = round(force_lbs * 4.44822, 1)
    g_force_on_ben = round(force_lbs / ben_mass, 2)
    recoil_g_on_ben = 0.0 if equalized else round((net_recoil_threads * (ben_mass / 3.0)) / ben_mass, 2)
    speed_mph = round(25.0 * (n / 3.0) ** 0.5, 1)
    speed_kmh = round(speed_mph * 1.60934, 1)
    speed_mps = max(0.1, speed_kmh / 3.6)
    approx_travel_time_s = round(max(0.5, float(distance_m)) / speed_mps, 2)
    t_mass = max(1.0, float(target_mass_lbs))
    target_g = round(force_lbs / t_mass, 2)
    if t_mass < ben_mass * 0.85:
        relative_motion = "Target lighter than Ben — Pull yanks target toward Ben"
    elif t_mass > ben_mass * 1.15:
        relative_motion = "Target heavier/braced — Pull draws Ben toward target"
    else:
        relative_motion = "Comparable mass (~170 lbs) — unbraced target and Ben meet mid-air"

    if n <= 3:
        visibility = "Under the Radar (1–3: invisible, zero sensation, blue-white spark on discharge)"
    elif n <= 79:
        visibility = "Static Field Tell (4–79: invisible until spark, noticeable static prickle)"
    else:
        visibility = "High-Charge Saturation (80–100+: pebbles/dust/metal float, hair stands on end)"

    outfit_map = {"mark_2": "hero_costume_mk2", "mark_1": "hero_costume", "unsuited": "casual"}
    tier_key, label, safe_max, buffer_max, minor_max = _get_gear_tier_info(outfit_map.get(gear_tier, gear_tier))
    if n <= safe_max:
        injury_tier = "Safe / Routine"
        risk = f"Safe / Routine ({label}: <= {safe_max} threads, No Injury)"
    elif n <= buffer_max:
        injury_tier = "Careful Buffer"
        risk = f"Careful Prep & Buffer ({label}: {safe_max + 1}–{buffer_max} threads, Generally No Injury)"
    elif n <= minor_max:
        injury_tier = "Minor Injury"
        risk = f"Minor Injury Tier ({label}: {buffer_max + 1}–{minor_max} threads, strains/sprains/bruising)"
    else:
        injury_tier = "Moderate-to-Severe Injury"
        risk = f"Moderate-to-Severe Injury Tier ({label}: {minor_max + 1}+ threads, fractures/breaks)"
    return {
        "arc_threads": n,
        "strands": n * 3,
        "force_lbs": force_lbs,
        "force_newtons": force_newtons,
        "ben_g": g_force_on_ben,
        "recoil_g_on_ben": recoil_g_on_ben,
        "equalized_pull_push": equalized,
        "recoil_status": recoil_status,
        "tracking_lock": tracking_lock,
        "target_g": target_g,
        "approx_speed_mph": speed_mph,
        "approx_speed_kmh": speed_kmh,
        "approx_travel_time_s": approx_travel_time_s,
        "relative_motion": relative_motion,
        "impact_multiplier": 2.0 if equalized else 1.0,
        "visibility_tell": visibility,
        "gear_tier": tier_key,
        "gear_label": label,
        "safe_max": safe_max,
        "buffer_max": buffer_max,
        "minor_max": minor_max,
        "injury_tier": injury_tier,
        "tolerance_tier": risk,
    }



_NUM_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
    "twenty-five": 25, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "eighty": 80, "hundred": 100,
}


def _word_or_int(token: str) -> int | None:
    t = str(token or "").strip().lower()
    if t.isdigit():
        return int(t)
    return _NUM_WORDS.get(t)


def _parse_action_thread_intent(user_action: str, gear_tier: str = "casual") -> dict | None:
    """Extract explicit Pull/Push or total Arc Thread counts from the user's current action for pre-turn calculation."""
    text = (user_action or "").strip()
    if not text:
        return None
    num_pat = r"(\d+|" + "|".join(_NUM_WORDS.keys()) + r")"
    pull_m = re.findall(
        rf"\b{num_pat}\s*(?:arc\s*)?(?:threads?|strands?)?\s*(?:to\s+|for\s+)?pull(?:ing)?\b"
        rf"|\bpull(?:ing)?\s*(?:with\s+|using\s+)?{num_pat}\s*(?:arc\s*)?(?:threads?|strands?)\b",
        text,
        flags=re.IGNORECASE,
    )
    push_m = re.findall(
        rf"\b{num_pat}\s*(?:arc\s*)?(?:threads?|strands?)?\s*(?:to\s+|for\s+)?push(?:ing)?\b"
        rf"|\bpush(?:ing)?\s*(?:with\s+|using\s+)?{num_pat}\s*(?:arc\s*)?(?:threads?|strands?)\b",
        text,
        flags=re.IGNORECASE,
    )
    pull_total = sum(v for pair in pull_m for tok in pair if tok and (v := _word_or_int(tok)) is not None)
    push_total = sum(v for pair in push_m for tok in pair if tok and (v := _word_or_int(tok)) is not None)

    if pull_total > 0 or push_total > 0:
        return calculate_arc_thread_physics(
            max(1, pull_total + push_total),
            gear_tier=gear_tier,
            pull_threads=pull_total,
            push_threads=push_total,
        )

    generic_m = re.findall(rf"\b{num_pat}\s*(?:arc\s*)?threads?\b", text, flags=re.IGNORECASE)
    if generic_m:
        total = sum(v for tok in generic_m if (v := _word_or_int(tok)) is not None)
        if total > 0:
            return calculate_arc_thread_physics(total, gear_tier=gear_tier)
    return None

def get_biofield_progression(player, state: dict | None = None):
    mastery = max(0, min(100, int(player.get("quirk_training_mastery", 0))))
    slingshot_unlocked = bool(player.get("supersonic_slingshot_unlocked", False))
    _, gear_label, safe_max, buffer_max, minor_max = _get_gear_tier_info(player.get("current_outfit", "casual"))

    if mastery >= 75:
        player["quirk_stage"] = "Mastery Control (Per-Action G-Force Buffered | Peak ~150–200 Backlash)"
    elif mastery >= 35:
        player["quirk_stage"] = "Developing Control (Multi-Node Routing | Suit-Buffered Combat)"
    else:
        player["quirk_stage"] = "Entrance Exam Baseline (30–40 Arc Steps | Per-Action Scaling)"

    range_cap = (
        f"Active Gear [{gear_label}]: Safe <= {safe_max} threads | Careful Buffer {safe_max + 1}–{buffer_max} | "
        f"Minor Injury {buffer_max + 1}–{minor_max} | Moderate/Severe {minor_max + 1}+ (Single-Action Pull+Push, instant reset on release)"
    )

    capabilities = [
        "1 Arc Thread = 3 Strands = 1/3 body weight (~56.7 lbs / 1/3 g) for BOTH Pull & Push; 3 Threads = 1g (~25 mph)",
        "Single-Usage Per-Action Evaluation (Pull+Push combined per move; resets immediately to 0 upon release)",
        "Full-Body Conductive Routing (hips, boots, heels, knees, forearms, shoulders) & Wall-Clinging/Surface Adhesion",
        "Tells: 1–3 = invisible/unnoticed (blue-white spark on discharge); 4–79 = static prickle; 80–100+ = debris/dust floats & hair stands on end",
    ]
    if slingshot_unlocked:
        capabilities.append("Supersonic Slingshot & Cushion Shock + Omnidirectional Collapse & Repulsion Blast (~150–200 Threads, severe backlash risk)")
    else:
        capabilities.append("Supersonic Slingshot & Omnidirectional Collapse [LOCKED — Must Be Trained Up To]")

    drawback_note = (
        f"No Battery Limit — Pure Single-Action Scaling & Timing Risk: {range_cap}. "
        "Miscalculating mass or mistiming a Push buffer injures Ben directly on a graduated severity scale. "
        "Off his threads, Ben has ordinary human strength, speed, and durability; hand-binding halts construction (barring reluctant toe-weaving)."
    )
    return player["quirk_stage"], capabilities, drawback_note, range_cap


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


def _compact_player_for_llm(player: dict, arc_order: int = 1) -> dict:
    """Return a token-lean player snapshot for LLM prompts without static bloat."""
    compact = {
        k: v for k, v in player.items()
        if k not in ("quirk_mechanics", "wardrobe", "first_year_ua_schedule")
    }
    cur_outfit = player.get("current_outfit", "middle_school_uniform")
    wardrobe = player.get("wardrobe", {})
    if isinstance(wardrobe, dict) and cur_outfit in wardrobe:
        compact["current_outfit_description"] = wardrobe[cur_outfit]
    sched = player.get("first_year_ua_schedule", {})
    if isinstance(sched, dict) and sched:
        cal = player.get("calendar", {})
        m_name = cal.get("month", "February")
        d_num = max(1, _safe_int(cal.get("day", 26), 26))
        eff_arc = max(1, _safe_int(arc_order, _safe_int(player.get("current_arc_order", 1), 1)))
        if m_name in MONTHS:
            wd = _get_academic_weekday(eff_arc, m_name, d_num)
        else:
            day_counter = max(1, _safe_int(cal.get("day_counter", 1), 1))
            wd = _WEEKDAYS[(2 + day_counter - 1) % 7]
        compact["current_weekday"] = wd
        if wd in sched:
            compact["todays_ua_schedule"] = sched[wd]
        elif "Monday" in sched:
            compact["next_school_day_schedule_sample"] = sched["Monday"]
    return compact


def _filter_voices_for_turn(state, convo):
    ledger = state.get("active_scene_ledger", {})
    haystack = (
        json.dumps(ledger) + " " +
        " ".join(m.get("content", "") for m in convo[-8:])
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

    quirk_stage, capabilities, drawback_note, range_cap = get_biofield_progression(player, state)
    strain = player.get("sensory_strain", 0)
    stamina = player.get("stamina", 100)
    mastery = max(0, min(100, int(player.get("quirk_training_mastery", 0))))
    slingshot_unlocked = bool(player.get("supersonic_slingshot_unlocked", False))
    threads_used = max(0, int(player.get("arc_threads_used", 0)))
    last_pull = max(0, int(player.get("last_pull_threads", 0)))
    last_push = max(0, int(player.get("last_push_threads", 0)))
    cur_outfit = player.get("current_outfit", "middle_school_uniform")
    phys_now = calculate_arc_thread_physics(
        max(1, threads_used),
        gear_tier=cur_outfit,
        pull_threads=last_pull if (last_pull or last_push) else None,
        push_threads=last_push if (last_pull or last_push) else None,
    )
    phys_summary = (
        f"Last Action={threads_used} Threads ({threads_used * 3}s -> {phys_now['force_lbs']} lbs / {phys_now['ben_g']}g / ~{phys_now['approx_speed_mph']} mph | {phys_now['recoil_status']} | {phys_now['tolerance_tier']})"
        if threads_used > 0 else
        f"Idle (0 active; Active Gear={phys_now['gear_label']} Safe <= {phys_now['safe_max']}, Buffer <= {phys_now['buffer_max']}, Minor <= {phys_now['minor_max']}, Severe {phys_now['minor_max'] + 1}+)"
    )
    intent_phys = _parse_action_thread_intent(last_user_action, gear_tier=cur_outfit)
    intent_phys_line = (
        f"\n- Current Turn Intended Action Physics (Python Pre-Calculated — USE THESE EXACT NUMBERS): "
        f"{intent_phys['arc_threads']} Threads ({intent_phys['strands']} Strands) -> "
        f"{intent_phys['force_lbs']} lbs ({intent_phys['force_newtons']} N | {intent_phys['ben_g']}g load | ~{intent_phys['approx_speed_mph']} mph / {intent_phys['approx_travel_time_s']}s per 12m) | "
        f"Recoil={intent_phys['recoil_g_on_ben']}g ({intent_phys['recoil_status']}) | "
        f"Tracking={intent_phys['tracking_lock']} | Tell={intent_phys['visibility_tell']} | Gear={intent_phys['tolerance_tier']}"
        if intent_phys else ""
    )
    lenses_str = "Wearing -1.00 glasses (daily life)" if player.get("wearing_lenses", False) else "Glasses OFF (-1.00 myopia for work/training/combat: fine details blur slightly at 20+ ft / ~6m+)"
    injuries = ", ".join(player.get("injuries", [])) or "None"
    rels = state.get("relationships", {})
    npc_items = []
    for x in ledger.get("npcs_present", []):
        name = str(x)
        score = None
        for r_name, r_val in rels.items():
            if r_name.lower() == name.lower() or name.lower() in r_name.lower() or r_name.lower() in name.lower():
                if isinstance(r_val, (int, float)):
                    score = int(r_val)
                    break
        if score is None:
            npc_items.append(name)
        else:
            tier_lbl = (
                "Cold/Civil" if score <= 20 else
                "Guarded" if score <= 50 else
                "Warm" if score <= 80 else
                "Open/Lively"
            )
            npc_items.append(f"{name} ({score}/100: {tier_lbl})")
    npcs = ", ".join(npc_items) or "None listed"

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

    cur_weekday = _get_academic_weekday(arc_order, cal.get("month", "February"), _safe_int(cal.get("day", 26), 26))
    is_weekend = cur_weekday in ("Saturday", "Sunday")
    if status in ("INTEGRATION_HERO", "GENERAL_STUDIES_FALLBACK"):
        if is_weekend:
            school_schedule_note = (
                f"\n- Weekend ({cur_weekday}) & Brand-New Pilot Program: No normal U.A. classes today unless a specific canon event overrides it. "
                "The Integration Program is a brand-new, first-ever pilot program created specifically for this school year (no upperclassmen or prior cohorts)."
            )
        else:
            school_schedule_note = (
                f"\n- First-Year U.A. Baseline Schedule ({cur_weekday}) & Brand-New Pilot Program: The Integration Program is a brand-new, first-ever pilot program created specifically for this school year—it has NEVER been done before (no upperclassmen, alumni, or prior cohorts). "
                "Follow `first_year_ua_schedule` in `PLAYER PROFILE & STATE` for normal school days (08:25–08:40 Morning Homeroom with Hound Dog, Periods 1–4 shared academics, 12:35–13:25 Lunch Break at Lunch Rush Cafeteria, 13:25–15:15 Periods 5 & 6 Department Split [Ben: Hero Course/Ground Beta; Liam: Support Studio w/ Power Loader; Hana: General Studies], 15:20–15:40 Dismissal with Hound Dog) unless a specific canon arc event overrides that day."
            )
    else:
        school_schedule_note = ""

    ben_int_text = arc.get("ben_integration", "N/A")
    div_bound_text = arc.get("divergence_boundaries", "N/A")
    improv_text = arc_profile["improv_rules"]
    if is_entrance_exam_arc(state) and (not results_revealed or not earned_rescue_pts):
        ben_int_text = _redact_rescue_spoilers(ben_int_text)
        div_bound_text = _redact_rescue_spoilers(div_bound_text)
        improv_text = re.sub(r"\band\s+silent\s+rescue_events\b", "", improv_text, flags=re.IGNORECASE)
        improv_text = _redact_rescue_spoilers(improv_text)

    timed_ev = _get_active_timed_event(state)
    if timed_ev:
        rem_m, rem_s = divmod(int(timed_ev["remaining_secs"]), 60)
        timed_event_note = (
            f"\n- STRICT TIMED EVENT ACTIVE: {timed_ev['name']} ({timed_ev['start_str']}–{timed_ev['end_str']} SHARP) | "
            f"Remaining Clock: {rem_m}m {rem_s:02d}s. NEVER exceed {timed_ev['end_str']} unless an explicit outside emergency interrupts it; "
            f"if the buzzer/time-up sounds this turn, it ends at EXACTLY {timed_ev['end_str']}."
        )
    else:
        timed_event_note = ""

    sec_rem_val = int(cal.get("seconds_remainder", 0))
    sec_rem_str = f":{sec_rem_val:02d}" if sec_rem_val > 0 else ""
    _m_now = cal.get("month", "February")
    _d_now = _safe_int(cal.get("day", 26), 26)
    if arc_order <= 2 or (_m_now == "February") or (_m_now == "March") or (_m_now == "April" and _d_now < 8):
        costume_lock_note = "\n- HERO COSTUME LOCK: Ben's Mark I Hero Costume has NOT arrived yet. Hero Costumes ALWAYS arrive on April 8 (the day of the Battle Trials)—never earlier."
    elif arc_order == 3 or (_m_now == "April" and _d_now == 8):
        costume_lock_note = "\n- HERO COSTUME ARRIVAL (APRIL 8 — BATTLE TRIAL DAY): Ben's Mark I Hero Costume (`hero_costume`) arrives TODAY in a numbered wall briefcase before Ground Beta training."
    else:
        costume_lock_note = ""

    chrono_fog_note = (
        f"\n- CHRONOLOGICAL FOG OF WAR: Today is strictly {cur_weekday}, {cal['month']} {cal['day']}. "
        "NEVER foreshadow, hint at, or leak later-dated beats within this same arc (e.g., on Feb 26 never hint at Mar 5 results; "
        "on Apr 9 never hint at Apr 17 USJ; on May 13 never hint at May 15 Stain; on Jul 1 never hint at Jul 7 Mall)."
    )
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
        f"- Clock & Place: {cur_weekday}, {cal['month']} {cal['day']} · {cal['time']}{sec_rem_str} (Day {cal['day_counter']}) | {player.get('scene_location', ledger.get('location'))} | Outfit: {player.get('current_outfit')}\n"
        f"- Physical State: Health={player.get('health_status')} | Injuries={injuries} | Stamina={stamina}% ({metrics.get('stamina_status', 'Fresh')}) | {lenses_str}\n"
        f"- Recovery Status: {rec_str}\n"
        f"- Quirk State: {quirk_stage} | Mode={player.get('sensory_mode')} | Environment={player.get('environment_noise_glare')} | Sensory Strain={strain}% | Training Mastery={mastery}% | Supersonic Slingshot={'Unlocked' if slingshot_unlocked else 'Locked (Untrained)'}\n"
        f"- Last Single-Action Thread Load (Python-Calculated): {phys_summary} (resets to 0 on release — NO cumulative battery drain){intent_phys_line}\n"
        f"- Per-Action Scaling & Gear Tolerance: {range_cap} ({drawback_note})\n"
        f"- Symmetrical Pull & Push, Magnetic Lock-On & Equalized Strike Physics: 1 Thread = 1/3 body weight (~56.7 lbs, or 1/3 g) for BOTH Pull and Push (3 Threads = 1g / ~25 mph; v proportional to sqrt(N)). Magnetic Lock-On: once Pull threads tag a spot on a target, Ben's strike tracks sudden shifts directly onto the mark (no glancing off). Equalized Pull+Push Strike (N Pull + N Push = 2N total, e.g., 6 Pull + 6 Push = 12): within safe/buffer gear limits, the equal Pull cancels backward Push recoil on Ben (zero knockback), while the target takes combined 2N impact (Pull kinetic strike + Push magnetic shockwave = 2x force) and is driven AWAY from Ben.\n"
        f"- Active Arc Threads Capabilities: {', '.join(capabilities)}\n"
        f"- Arc Metrics: Villain Points={metrics.get('villain_points', 0)}\n"
        f"- Active Scene Ledger: NPCs Present=[{npcs}] | Threats/Goals={ledger.get('immediate_threats_or_goals', 'None')}{timed_event_note}{costume_lock_note}{chrono_fog_note}{exam_lock}{school_schedule_note}"
    )


def _compress_memory_log(provider, api_key, model_name, existing_summary, oldest_entries):
    client = _make_client(provider, api_key)
    auditor_model = _get_auditor_model(model_name, provider)
    prompt = (
        "Merge the existing story summary and the oldest memory log entries into one grounded, information-dense 8–12 sentence summary. "
        "Preserve all NPC names, relationship dynamics/tension, promises, injuries, exam results, Quirk milestones, unresolved hooks, and direct canon divergences. Output ONLY the summary text.\n\n"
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


def _summarize_completed_arc(provider, api_key, model_name, state, prev_order: int, prev_title: str) -> str:
    client = _make_client(provider, api_key)
    auditor_model = _get_auditor_model(model_name, provider)
    recent_mem = state.get("memory_log", [])[-10:]
    notable = state.get("arc_metrics", {}).get("notable_plays", [])[-6:]
    prev_arc_obj = get_active_arc(state, prev_order)
    prev_outcome = calculate_arc_outcome(prev_order, state.get("arc_metrics", {}), prev_arc_obj)
    prompt = (
        f"Write a crisp 2–3 sentence permanent milestone summary for Ben Hanson's completed arc [{prev_order}] {prev_title}. "
        "Include exact key outcomes/scores, NPC bonds/promises, injuries/Quirk milestones, and any canon divergences. Output ONLY the 2–3 sentences.\n\n"
        f"AUTHORITATIVE ARC OUTCOME: {json.dumps(prev_outcome)}\n"
        f"RECENT MEMORIES: {json.dumps(recent_mem)}\n"
        f"NOTABLE PLAYS: {json.dumps(notable)}\n"
        f"DIVERGENCES: {json.dumps(state.get('canon_divergence_log', [])[-5:])}"
    )
    try:
        out = _chat_complete_text(
            client,
            provider,
            auditor_model,
            [{"role": "user", "content": prompt}],
            temperature=0.2,
        )
        if out:
            return out
    except Exception:
        pass
    return " ".join(recent_mem[-3:]) if recent_mem else f"Completed {prev_title}."


def _run_state_auditor(client, provider, model_name, state, arc_index, user_action, narrative, hidden_rolls=None):
    player = state["player"]
    gs = state["game_state"]
    metrics = state["arc_metrics"]
    arc_order = int(gs.get("current_arc_order", 1))
    active_arc = get_active_arc(state, arc_order)
    current_arc_bucket = get_arc_score_bucket(metrics, arc_order, active_arc)
    arc_outcome_full = calculate_arc_outcome(arc_order, metrics, active_arc)
    _, _, _, range_cap = get_biofield_progression(player, state)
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
PREVIOUS PLAYER STATE: {json.dumps(_compact_player_for_llm(player, gs.get("current_arc_order", 1)))}
PREVIOUS ACTIVE SCENE LEDGER: {json.dumps(state.get('active_scene_ledger', DEFAULT_SCENE_LEDGER))}
PREVIOUS RELATIONSHIPS: {json.dumps(state['relationships'])}
HIDDEN D100 ROLLS THIS TURN: {json.dumps(hidden_rolls or {})}
ARC INDEX: {json.dumps(arc_index)}
CURRENT ARC THREADS & ACTIVE GEAR TIER: {range_cap} | Active Outfit={player.get("current_outfit", "casual")} (Safe<={_get_gear_tier_info(player.get("current_outfit", "casual"))[2]}, Buffer<={_get_gear_tier_info(player.get("current_outfit", "casual"))[3]}, Minor<={_get_gear_tier_info(player.get("current_outfit", "casual"))[4]})
VALID OUTFITS: {json.dumps(list(player['wardrobe'].keys()))} (NOTE: `hero_costume` arrives ONLY on April 8 Battle Trial day—never before April 8; `hero_costume_mk2` unlocks Aug 22)
VALID SENSORY MODES: {json.dumps(SENSORY_MODE_OPTIONS)}
VALID ENVIRONMENTS: {json.dumps(SENSORY_ENVIRONMENT_OPTIONS)}
VALID ENROLLMENT STATUSES: {json.dumps(ENROLLMENT_STATUSES)}

RULES:
- `sensory_mode`: Must match one of VALID SENSORY MODES:
  - Keep `"Unthreaded (Ordinary Human Baseline)"` whenever Ben has no active Arc Threads cast (walking, talking, sitting in class, eating, or resting).
  - Set `"Stealth Tagging (1–3 Arc Threads — Unnoticed)"` when anchoring 1–3 unnoticed Arc Threads for stealth setups or harmless pranks.
  - Set `"Active Arc Steps (4–79 Arc Threads — Static Field Tell)"` during standard Arc Step Pull/Push maneuvers, full-body routing, or Wall-Clinging.
  - Set `"High-Charge Saturation (80–200 Arc Threads — Suit Peak)"` during 80–200 thread High-Charge Saturation, Supersonic Slingshot, or Omnidirectional Collapse maneuvers.
- `wearing_lenses`: Set `true` during normal daily life (classes, reading, casual downtime) and `false` when Ben takes his glasses off for work, training, or combat.
- `environment_noise_glare`: Must match one of VALID ENVIRONMENTS based on the current scene's noise and glare.
- `sensory_strain_change`: Integer delta (-100 to +100). Ben has **NO battery limit**—thread load resets immediately upon release. Python evaluates single-action G-force injury automatically from `arc_threads_spent` vs. active gear (`Unsuited` safe 1–9 / buffer 10–15 / minor 16–22 / severe 23+; `Mark I` safe 10–15 / buffer 16–21 / minor 22–35 / severe 36+; `Mark II` safe 25–30 / buffer 31–36 / minor 37–49 / severe 50+). Keep `sensory_strain_change` at `0` (or `<= 0` when resting) unless extreme noise/glare or physical trauma adds extra strain.
- `arc_threads_spent`: Integer **peak single-action Arc Threads** (combining Pull + Push threads used simultaneously in the heaviest single maneuver of this turn; resets immediately upon release—do NOT sum repeated safe moves across a fight). Note: an equalized `N Pull + N Push` strike (e.g., `6 Pull + 6 Push = 12`) deals combined `2N` impact away from Ben with zero backward recoil on Ben when within safe/buffer limits. E.g., `0` when unthreaded, `1`–`3` stealth tags, `5`–`15` unsuited/Mark I moves, `25`–`36` Mark II moves, `80`–`200` high-charge saturation / Supersonic Slingshot / Omnidirectional Collapse.
- `quirk_training_gain`: Integer (`0` to `5`). Grant `+1` to `+2` for deliberate Arc Threads drills or tactical combat usage; `+3` to `+5` for intensive Quirk training sessions or high-stakes creative application; `0` for routine non-Quirk scenes.
- `supersonic_slingshot_unlocked`: Boolean (`true` ONLY once Ben has trained up to and successfully executed the ~150–200 thread Supersonic Slingshot & Cushion Shock / Omnidirectional Collapse; keep `false` prior to that).
- `stamina_change`: Integer delta (-100 to +100) for physical exertion (-5 to -25 for sustained athletic movement, G-force bracing, or unbuffered impacts; no arbitrary Quirk battery drain). Do NOT grant huge instant stamina recovery for short breaks; Python's duration-based recovery roller calculates realistic recovery from `seconds_elapsed` / `time_update` and `medical_care`.
- `is_resting_or_recovering`: Boolean (`true` if Ben is resting, sleeping, catching his breath, or receiving medical care in this scene; `false` otherwise).
- `medical_care_present`: Boolean (`true` if Recovery Girl, a nurse, hospital, or proper first aid/medical treatment is actively treating Ben; `false` otherwise).
- `stamina_status`: Short label summarizing current stamina/condition (e.g., "100% (Fresh)", "75% (Winded)", "40% (Cranial Pressure)").
- `villain_points_delta`: Integer villain points earned in this scene during practical exams/evaluations (0 if none).
- `rescue_events_added`: **CRITICAL SILENT SCORING FOR ENTRANCE EXAM:** Whenever Ben warns, shields, pulls, catches, clears debris for, or diverts a faux villain off another examinee in Battle Center C, you MUST record a dict in `rescue_events_added` (even though the narrative never mentions Rescue Points before March 5!). Each dict MUST use:
  - `"tier"`: `"MINOR"` (minor assist/warning, ~4 pts), `"DEFENSE"` (blocked/deflected/diverted an attack on an examinee, ~12 pts), `"CRITICAL"` (saved examinee from major/incapacitating hit or rubble, ~22 pts), or `"APEX"` (Zero-Pointer / life-saving intervention, ~45–60 pts).
  - `"sacrifice"`: `"IN_STRIDE"` (no lost momentum), `"ABORTED_KILL"` (gave up a clean villain-bot kill to rescue), or `"ZERO_SCORE_FOCUS"` (pure rescue focus with 0 villain points).
  - `"risk"`: `"SAFE"` (no danger), `"HAZARD"` (entered active danger zone), or `"INJURY"` (took damage/strain while rescuing).
- `rescue_points_delta`: Integer rescue points delta for non-Entrance-Exam arcs (keep `0` during Entrance Exam when using `rescue_events_added`, as Python computes the exact score automatically).
- `arc_metrics_patch`: Optional dict updating keys in CURRENT ARC BUCKET (e.g., **ALWAYS set `{{"written_score": <0-100>}}` when the Feb 26 Written Exam finishes**—Ben's paper Japanese & logic are solid ~72–82 unless he bombed it; `{{"obstacle_race_rank": 12, "pro_hero_scout_interest": 35}}` in Sports Festival; `{{"phase1_targets_eliminated": 2, "phase2_deductions": 10}}` in Provisional License). Only include keys that changed in this scene; use `null` if unchanged.
- `new_divergence`: Concise 1-sentence string ONLY if Ben's direct choices, actions, or interactions actively altered an established canon event or canon character outcome (NEVER log routine Battle Center C fights, normal Integration Homeroom classes, or unprompted world drift; else `null`).
- `notable_play`: Short 1-line summary if Ben pulled off a notable tactical play in this scene (else null).
- `exam_results_revealed`: Boolean (`true` once U.A.'s March 5 holographic results disc has played and announced Ben's Entrance Exam scores; keep `false` prior to that scene).
- `enrollment_status`: Update ONLY if an official U.A. admission/transfer decision occurred in this scene (`INTEGRATION_HERO`, `GENERAL_STUDIES_FALLBACK`, or `REJECTED_ALT_SCHOOL`), otherwise keep current status.
- `is_combat_or_intense`: Boolean (`true` ONLY during active combat, Quirk sparring, high-stakes rescue action, or immediate crisis; `false` during conversation, walking, meals, lectures, or downtime).
- `seconds_elapsed`: Exact seconds passed during this scene:
  - **STRICT TIMED EVENT CAP:** During the 10-minute Battle Center C Practical Exam (`11:30–11:40`), Written Exam (`09:00–10:30`), or any other strictly timed event, NEVER advance `seconds_elapsed` or `time_update` past the event's hard end time (`11:40` for Practical Exam, `10:30` for Written Exam) unless an explicit outside emergency interrupted the timer.
  - For active combat/intense exchanges (`is_combat_or_intense: true`): `15–45` seconds per beat (or exact remaining seconds to `11:40` / `600` if finishing/summarizing the 10-minute practical exam).
  - For normal dialogue, school classes, meals, or travel (`is_combat_or_intense: false`): `120–300` seconds (2–5 minutes per turn so time moves steadily forward, or `3600`/`5400` for full periods/written exams).
  - Set `time_update` for multi-day/timeskip jumps OR when transitioning between Entrance Exam blocks (08:30 Gate Check-In -> 09:00 Written Exam -> 10:45 Present Mic Briefing -> 11:30 Battle Center C Practical Exam).
- `time_update` & `arc_order` (CRITICAL FOR GAP-FILLING & ARC TRANSITIONS across all 38 lorebook entries):
  - Whenever the narrative skips to a new day, week, or scheduled event (e.g., Mar 5 Acceptance Hologram, Apr 7 Orientation/Quirk Apprehension, Apr 8 Battle Trial, Apr 9 Reporters/Alarm, Apr 17 USJ, May 6 Sports Festival, May 9 Hero Names, May 13–19 Internships, Jul 1–5 Final Exams, Jul 7 Mall, Aug 2–4 Forest Camp, Aug 7 Kamino, Aug 20 Dorm Move-In, Sep 1 Provisional License, Nov 9 School Festival, Nov 29–30 Joint Training, Dec 14–23 Nabu Island, Jan 1–11 Work-Studies, Mar 28 PLF War, May 9 Final War, etc.), ALWAYS set `time_update` with the exact new `month`, `day`, `time`, and incremented `day_counter`.
  - Advance `arc_order` to the matching `arc_order` in `ARC INDEX` as soon as the current arc finishes and the narrative enters the next arc's event or preparation window (respecting `CONDITIONAL` prerequisites). Keep `arc_order` on the current arc during normal in-between school/training days until the next arc begins.
- `active_scene_ledger`: Always update `location`, `exact_time`, `outfit_worn`, `npcs_present` (list of NPCs currently physically in the scene with stance/condition), and `immediate_threats_or_goals`.
- `health_status`: Must be one of "Healthy", "Minor Injuries", "Severely Injured", "Hospitalized", "Deceased".
- `relationship_updates`: Dict of `"Character Name": integer_0_to_100` for any NPCs whose relationship shifted or who were newly met (start neutral/polite acquaintances around 25–35, disliked/hostile NPCs at 0–20, warm friends at 51–80, inner circle at 81–100; reflect `social_charisma` roll outcomes—low awkward rolls should dip or stall trust, smooth rolls boost it; else null).
- `memory_note`: Concise 1-sentence note if a new NPC was met, an injury/promise occurred, or a key event wrapped up (else null).

JSON SCHEMA:
{{
  "is_combat_or_intense": false,
  "seconds_elapsed": 180,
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
  "environment_noise_glare": "{player.get('environment_noise_glare', SENSORY_ENVIRONMENT_OPTIONS[1])}",
  "wearing_lenses": {str(player.get('wearing_lenses', True)).lower()},
  "sensory_strain_change": 0,
  "pull_threads_spent": 0,
  "push_threads_spent": 0,
  "arc_threads_spent": 0,
  "quirk_training_gain": 0,
  "supersonic_slingshot_unlocked": {str(player.get('supersonic_slingshot_unlocked', False)).lower()},
  "stamina_change": 0,
  "is_resting_or_recovering": false,
  "medical_care_present": false,
  "stamina_status": "{metrics.get('stamina_status', '100% (Fresh)')}",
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
- Match Ben's exact worldview, grit & speech: Devout Catholic (hero work as practical sainthood & active charity like St. Joan of Arc); oil-field work ethic (never worked a rig, raised inside its blue-collar grit—never stops a job until finished); smiling deadpan humor & harmless "menace" streak (sub-4-thread invisible tugs to make friends laugh).
- Speech quirks & comprehension: Reads/writes Japanese decently on paper, spoken Japanese is rough and hesitant; real bottleneck across BOTH English and Japanese is narrative/spoken comprehension (theology/mechanics click fast; stories/casual chatter flatten out -> "It's okay" / "It's average"). Uses "there"/"in there" with a strained drawl ONLY with strangers or acquaintances (disappears completely with close friends); drops flat "Okay, bud" only when alone, comfortable, or unimpressed; reflexive "sorry"; NEVER says "eh"; NO swearing ("shoot", "what the heck", or grunt); casually dismisses tedious busywork as "gay". Wears his glasses (-1.00 myopia) in daily life/classes/reading, and takes them off when working, training, or fighting (fine details blur at 20+ ft).
- Respect his Arc Threads (Emitter) rules: 1 Arc Thread = 3 Strands = 1/3 body weight (~56.7 lbs / 1/3 g) for BOTH Pull & Push (3 Threads = 1g / ~25 mph), zero thermal/electrical burn damage; magnetic lock-on tracks tagged target shifts onto the mark (no glancing off); equalized N Pull + N Push cancels backward recoil on Ben (within safe/buffer limits) while delivering combined 2N impact away from Ben; no battery cap (measured strictly per single action Pull+Push combined, resetting to 0 on release: Unsuited safe 1–9 / buffer 10–15, Mark I safe 10–15 / buffer 16–21, Mark II safe 25–30 / buffer 31–36); 1–3 threads = unnoticed (blue-white spark on discharge), 4–79 = static prickle, 80–100+ = debris floats & straight dark sandy brown hair stands on end (hood down). Ordinary human strength/speed/durability off his threads. Zero future knowledge. Do NOT write NPC reactions or narrate the outcome—only what Ben says or does right now.
"""
    with st.spinner("Playing as Ben..."):
        return _chat_complete_text(
            client,
            provider,
            model_name,
            [{"role": "system", "content": ben_prompt}, *convo],
            temperature=0.75
        )


def generate_reply(provider, api_key, model_name, slot_name, state, continue_scene=False, skip_override=False):
    player = state["player"]
    gs = state["game_state"]
    metrics = state["arc_metrics"]
    convo = [clean_message_for_llm(m) for m in st.session_state.messages[-14:]]

    roll_directive = st.session_state.get("pending_roll_directive")
    if roll_directive:
        st.session_state.pending_roll_directive = None

    if continue_scene:
        last_user_action = "[Ben takes no new action and lets the moment play out. Resolve any incoming attacks, NPC actions, timer ticks, or environmental shifts IMMEDIATELY—advance the situation decisively so the scene never stalls or freezes.]"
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
Write ONLY the immersive story scene—no JSON, stat blocks, or out-of-character notes. Match pacing and length to the moment:
- **Steady Time Progression, Anti-Stalemate & Natural Interruptions:** In normal conversation, school, or travel, each response covers **2–5 minutes** of real in-world flow—write slightly fuller, natural beats (4–6 paragraphs with organic dialogue) so time moves steadily forward instead of freezing on 10-second micro-lines. In active combat or intense crises, keep pacing tight (**15–45 seconds** per exchange, 2–4 crisp paragraphs). **NEVER stall in a repetitive stalemate:** if a fight, standoff, or conversation loops without resolution, escalate decisively (an opponent commits to a riskier attack, a flanking hazard/timer beat hits, or an NPC forces a concrete choice). Whenever the clock reaches a natural boundary or canon trigger (a class bell ending, lunch wrapping, an exam buzzer, or canon reinforcements like All Might arriving at the U.S.J.), **let that event interrupt the scene organically** rather than stalling.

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
10. **Honor Queued D100 Rolls:** If the player's action includes a `[MECHANICAL CHECK — D100 Roll: ...]` directive, narrate the scene strictly honoring that outcome. Never overturn the roll.
11. **Play Out Canon Briefings, Speeches & Continuity Beats Faithfully (Never Fast-Forward):**
  - Whenever Ben is present for a canon orientation, briefing, speech, classroom announcement, or continuity event (e.g., Present Mic's Entrance Exam briefing with the handout question about the 4th faux villain and the scolding of the muttering examinee, the U.A. gate reporters and cafeteria alarm, All Might's Battle Trial intro, Midnight's Sports Festival rules, or the Heights Alliance room tours), play the scene out beat-for-beat with canon-accurate rules, terminology, pacing, and each character's authentic voice—while obeying Fog of War by describing any canon students Ben has not met yet strictly by appearance rather than by name.
12. **Prose Craft, Show-Don't-Label & Living World:**
  - **Show, never label mechanics:** Never print system terms (`Unthreaded`, `Single-Thread Focus`, `Training Mastery`, relationship numbers, or D100 results) in the story. Render them physically—a faint electrostatic snap along his fingertips, distant neon softening without his lenses, a restless knee under a stiff desk, or ambient chatter dropping out when he locks onto a target.
  - **Bilingual & Oil-Field Realism:** Render Japanese dialogue in natural English; reflect that Ben reads/writes Japanese decently on paper while his spoken Japanese is rough and hesitant, and his real bottleneck across BOTH English and Japanese is narrative/spoken comprehension (theology/mechanics click fast; stories/casual chatter flatten out into *"It's okay"* / *"It's average"*). Keep his blunt rural Canadian oil-field cadence—*"there"*/*"in there"* with a strained drawl **only when talking to strangers or acquaintances** (disappearing completely with close friends), reflexive *"sorry"*, NEVER *"eh"*, no swearing (*"shoot"*, *"what the heck"*), dryly unimpressed *"Okay, bud"* only when alone/comfortable/unimpressed, and deadpan offhand *"gay"* for tedious busywork.
  - **NPC Agency & Ambient Canon:** Let NPCs pursue their own agendas mid-scene—interrupting, misreading Ben's deadpan silence, or reacting naturally to Hound Dog's temper. Weave in light ambient canon overlap (distant blasts from another Ground Beta match, Bakugo yelling down a corridor, morning news playing at Ben's kitchen table) without pulling Ben out of his Integration lane.

STRICT CHARACTER & QUIRK RULES FOR BENJAMIN "BEN" HANSON (SANCTUS):
1. **Physical & Micro-Mutation Traits:**
  - **Benjamin Isaiah Hanson** (Age 15, Birthday June 24); ~6'0" (183 cm), ~170 lbs (77 kg); lean, athletic endomesomorph build; **straight, dark sandy brown hair** (the darker end of dirty blonde / light-to-medium ash brown); blue-green eyes; and a small dark mole just above the left corner of his upper lip; left-handed dominant.
  - **Vision (-1.00 Myopia):** Mild nearsightedness—**wears his glasses during normal daily life (classes, reading, and casual downtime), and takes them off whenever he is working, training, or fighting** so they don't slip or break under high-speed movement. Without them, he picks up movement, silhouettes, and spatial geometry clearly, though fine details (like facial expressions) blur slightly at `20+ ft (~6m+)`.
  - **Quirk Micro-Mutation:** Faintly geometric (**octagonal**) pupils surrounded by delicate concentric and radial hairline striations in his blue-green irises, subtly tightening when weaving or activating Arc Threads.
  - Slightly poor peripheral circulation in his hands and feet (extremities tend to run cool).
2. **Quirk — ARC THREADS (Emitter) & Unarmed Loadout:**
  - **Core Engine (Unified Symmetrical Rule):** Projects invisible bio-electromagnetic tethers from his fingertips (and reluctantly toes in a bare-foot emergency if hands are bound) with **ZERO thermal or electrical burn damage**. Every thread operates on one unified rule: **`1 Thread = 1/3 of Ben's 170-lb body weight (~56.7 lbs, or 1/3 g)`**, whether **Pulling (attraction)** or **Pushing (repulsion)**. **1 Arc Thread = 3 Strands weaved together** (no fixed presets; weaves any exact number on the fly).
  - **Deployment & Full-Body Routing:** Routes personal anchor through his conductive costume to any body node (hips, boots, heels, knees, forearms, shoulders) to keep hands free or generate off-axis rotational torque (e.g., corkscrew kicks).
  - **Entrance Exam Baseline Conditioning:** Already conditioned for **30 to 40 standard Arc Steps** baseline, with full mastery of **wall-clinging / surface adhesion** (zero-distance continuous attraction) and **Push repulsion** maneuvers.
  - **Continuous Scaling & Symmetrical Pull/Push Physics:** `F = N * 56.7 lbs`. `3 Threads (170 lbs = 1.0x)` = `1g`, pulling horizontally across `~10–15m` at `~25 mph (~40 km/h)` (and vertical hold threshold); `<3` threads = slower half-paces (`~14–20 mph`); higher counts scale continuously (`v ∝ sqrt(N)`).
    - **Pull (Attraction) & Magnetic Lock-On Tracking:** Draws two connected points together (unbraced/lighter targets yank toward Ben; heavier/braced targets pull Ben toward them). Because the tethers are bio-electromagnetic, once Ben tags a specific spot on a target, his strike **magnetically tracks that anchor**—if the target shifts, ducks, or sidesteps mid-swing, Ben's fist is drawn directly toward the sudden shift so he **does NOT glance off** (countered only by tag dissipation, heavy rubber insulation/Faraday shielding, or overwhelming opposing force).
    - **Push (Repulsion) & Equalized Pull+Push Strike (`Zero Recoil + 2x Impact`):** Drives two connected points apart with the **exact same force scaling (`~56.7 lbs` per thread)**. When Ben pairs an active Pull with an **equal Push** in the same strike (e.g., `6 Pull + 6 Push = 12 Total Threads`), the equalized Pull anchor **cancels backward recoil on Ben** (he does **NOT** get knocked back, provided `Pull + Push` is within his active gear's safe/buffer limit), while the target absorbs **BOTH** the `N`-thread Pull kinetic collision and `N`-thread Push magnetic shockwave combined (**`2x` force/damage = `2N * 56.7 lbs`**) and is blasted **AWAY from Ben** along the outward Push vector.
  - **Single-Usage / Per-Action Evaluation & Instant Reset Rule:**
    - **Measured Per Individual Action (NOT Cumulative):** Every threshold applies strictly to **one single usage/maneuver** (combining Pull + Push threads used together in that action, e.g., `5 Pull + 4 Push = 9 total`), NOT a running total across a fight. The moment Ben finishes an action, releases his threads, and weaves a new set, his thread load **immediately resets to zero**—so he can repeat safe-zone maneuvers endlessly without accumulating Quirk strain.
  - **No Battery Limit — Pure Single-Action Scaling & Timing Risk:** Ben has **NO arbitrary stamina bar or mana gauge** that runs dry from Quirk overuse. His limit is physical G-force tolerance, accurate math, and split-second timing on each individual action—pushing a single maneuver past his gear's safe threshold, miscalculating mass, or mistiming a Push buffer injures him directly on a graduated severity scale:
    - **Unsuited (Civilian Clothes):** Safe `1–9` (`~57–510 lbs`) | Careful Core-Routed `10–15` (`~567–850 lbs`) | Minor Injury `16–22` (pulled muscles, sprains, welts) | Moderate-to-Severe `23+` (dislocations, torn ligaments, broken bones).
    - **Mark I Hero Suit (`hero_costume` — Starter):** Safe `10–15` (`~567–850 lbs`, dents steel/breaks concrete) | Careful Push Buffer `16–21` (`~907–1,190 lbs`) | Minor Injury `22–35` (strains, sprained wrists/ankles, bruised ribs) | Moderate-to-Severe `36+` (hairline fractures to broken bones, suit seam tearing).
    - **Mark II Hero Suit (`hero_costume_mk2` — Upgraded):** Safe `25–30` (`~1,417–1,700 lbs`, car-crash impact) | Careful Push Buffer `31–36` (`~1,757–2,040 lbs`) | Minor Injury `37–49` (minor strains/sprains/sore joints—hurts, keeps fighting) | Moderate-to-Severe `50–60` (high likelihood of breaking a bone); `80–100+` (nearly certain bone breaks even with Mark II shock dispersion).
  - **Visibility, Stealth & Ambient Electromagnetic Tells (Per Active Set):**
    - **1–3 Threads (Under the Radar):** Invisible until kinetic discharge (brief blue-white spark on activation); virtually zero physical sensation on contact (stealth tagging / harmless pranks).
    - **4–79 Threads (Static Field Tell):** Invisible until activation; stacking `4+` threads in one action creates a noticeable prickly, hair-raising static sensation.
    - **80–100+ Threads (High-Charge Saturation Phenomenon):** Weaving `80–100+` threads in a single action floods the immediate area with intense bio-electromagnetic current—causing pebbles, small stones, dust, and lightweight conductive objects (loose screws, coins, shell casings) to lift off the ground and float, while Ben's **straight dark sandy brown hair stands straight up on end** (whenever his hood is down).
  - **Signature Mastery Techniques (Must Be Trained Up To):**
    - **Supersonic Slingshot & Cushion Shock:** Weaving `~150–200` threads into a massive Pull (near-supersonic speed), then triggering an equally dense multi-thread Push just before impact as a progressive magnetic buffer—reducing whiplash while dumping redirected kinetic shockwave energy directly into the opponent (at the cost of severe bone-breaking backlash at extreme counts).
    - **Omnidirectional Collapse & Repulsion Blast:** Dispersing up to `~200` threads across the surrounding environment in one sequence—pulling unbraced targets and debris inward toward a suspended center point before inverting polarity into a simultaneous multi-thread Push that catches everything in a protective buffer and blasts it outward in a 360-degree concussive shockwave.
  - **Combat Style (Unarmed):** Off his threads, zero superhuman physical attributes. Unarmed martial arts (left-handed parries, joint deflections, anatomical counters), spatial trajectory intuition, and momentum control.
  - **Hero Costumes & Support Gear (Sanctus):**
    - **Mark I (`hero_costume` — Arrives April 8, Battle Trial Day / Safe 10–15 Threads):** Fitted dark charcoal & forest-green Templar/Assassin tunic (Ezio silhouette, split coat-tails, bold crimson Templar/Jerusalem cross front & back) with microscopic conductive weave, deep hood + lower-face breather mask (upper face/eyes exposed), articulated knight gauntlets (exposed conductive fingertips), and heavy-duty shock-absorbing steel-toed conductive boots.
    - **Mark II (`hero_costume_mk2` — Upgraded / Safe 25–30 Threads):** Sleeker Assassin's Creed silhouette with cleaner tailored lines, bold crimson Jerusalem cross front & back plus matching **Benedictine crosses on each shoulder**, advanced MHA support-course shock-absorbing materials/load distribution (doubling safe single-action G-load to 25–30 threads), sleeker form-fitted gauntlets, and low-profile shock-absorbing steel-toed boots.
3. **Psyche, Speech, Humor & Conflict Matrix:**
  - **Temperament & Big Five ("Old Soul" Melancholic-Phlegmatic):** Grounded, unhurried, stoic, calm and gentle on the outside with rigid internal moral convictions (Moderate-High Openness, High Conscientiousness, Low-Moderate Extraversion, High Agreeableness, Low-Moderate Neuroticism). Slow-burn introvert who observes first and warms gradually.
  - **Cognitive & Explanation Mechanics:**
    - **Debate-Triggered Clarity & Graceful Evasion:** Struggles to explain half-formed ideas casually (never rambles or thinks out loud; sidesteps with a joke, *"never mind"*, or a flat *"I don't know"*), but switches into sharp, logical clarity in genuine debate or settled moral stakes.
    - **Selective Precision & Operational Focus:** Understates low-stakes effort/pain (*"it was fine"*, *"a little warm"* while drenched in sweat) vs. exact clarity on moral lines. Thinks in words and 3D motor visualization; goes quiet in Single-Thread Focus when working/fighting; slouches off-duty, bounces knee if forced stiffly upright.
  - **Speech Flow & Secondary Language (Japanese):** Speaks in plain, everyday words (saving heavier terms for philosophical/theological debates), occasionally blending two words into a casual portmanteau when speaking fast without getting flustered. Reads and writes Japanese decently on paper while spoken Japanese is rough and hesitant (effortless in English with Present Mic, Liam, or Hana); his real bottleneck across BOTH English and Japanese is narrative and spoken comprehension (theology/mechanics click fast; stories/casual chatter flatten into 'It's okay' / 'It's average').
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
  - **Key First-Year U.A. Dates (Canon Timeline):** Feb 26 Entrance Exam -> Mar 5 Acceptance Hologram -> Apr 7 Orientation & Baseline Quirk Eval -> Apr 8 Battle Trial -> Apr 9 Gate Reporters & Cafeteria Alarm -> Apr 17 USJ -> May 6 Sports Festival -> May 9 Hero Name Class ("Sanctus") -> May 13–19 Internships (May 15 Hosu/Stain) -> Jul 1–4 Written Finals & Jul 5 Practical Exams -> Jul 7 Kiyashi Mall -> Jul 21–30 I-Island -> Aug 2–4 Forest Camp -> Aug 7 Kamino Hideout Raid -> Aug 20 Heights Alliance Move-In & Room Tours -> Aug 21–24 Ultimate Move Training & Mark II Suit Upgrade (with Liam Vance/Support Studio) -> Sep 1 Provisional License Exam -> Sep 8–27 Shie Hassaikai (Sep 27 Raid) -> Sep 29 Remedial Course -> Nov 9 School Festival -> Nov 25–26 Pro Hero (Hood) -> Nov 29–30 Joint Training -> Dec 14–23 Nabu Island -> Dec 24 Dorm Christmas Eve -> Jan 1–11 Endeavor Agency -> Feb World Heroes' Mission -> Mar 28 Paranormal Liberation War -> Apr 3–May 2 Dark Hero -> May 3 Star & Stripe -> May 4 U.A. Traitor -> May 9 Final War.
"""

    safe_metrics = copy.deepcopy(metrics)
    if is_entrance_exam_arc(state) and not allow_rescue_reveal:
        safe_metrics.pop("rescue_points", None)
        safe_metrics.pop("rescue_events", None)

    dynamic_context_prompt = f"""
PLAYER PROFILE & STATE: {json.dumps(_compact_player_for_llm(player, gs.get("current_arc_order", 1)))}
GAME STATE & ARC METRICS: {json.dumps({"game_state": gs, "arc_metrics": safe_metrics})}
RELATIONSHIPS: {json.dumps(state['relationships'])}
ARC MILESTONE SUMMARIES: {json.dumps(state.get('arc_summaries', []))}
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
                player["sensory_mode"] = audit["sensory_mode"]

            training_gain = max(0, min(5, _safe_int(audit.get("quirk_training_gain", 0))))
            if training_gain > 0 and player["health_status"] != "Deceased":
                old_m = int(player.get("quirk_training_mastery", 0))
                new_m = min(100, old_m + training_gain)
                player["quirk_training_mastery"] = new_m
                if new_m > old_m:
                    extra_blocks += f"\n\n> *[Arc Threads Mastery +{new_m - old_m}% -> {new_m}%]*"

            if audit.get("supersonic_slingshot_unlocked") is True and not player.get("supersonic_slingshot_unlocked", False):
                player["supersonic_slingshot_unlocked"] = True
                extra_blocks += "\n\n> **[TECHNIQUE UNLOCKED: SUPERSONIC SLINGSHOT & CUSHION SHOCK]** ~150–200 thread Pull + magnetic Push buffer mastered!"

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

            pull_spent = max(0, _safe_int(audit.get("pull_threads_spent", 0)))
            push_spent = max(0, _safe_int(audit.get("push_threads_spent", 0)))
            raw_total_spent = max(0, _safe_int(audit.get("arc_threads_spent", 0)))
            threads_spent = max(raw_total_spent, pull_spent + push_spent) if (pull_spent or push_spent) else raw_total_spent
            player["arc_threads_used"] = threads_spent
            player["last_pull_threads"] = pull_spent
            player["last_push_threads"] = push_spent
            if threads_spent >= 80:
                player["sensory_mode"] = SENSORY_MODE_OPTIONS[3]
            elif threads_spent >= 4:
                player["sensory_mode"] = SENSORY_MODE_OPTIONS[2]
            elif threads_spent >= 1:
                player["sensory_mode"] = SENSORY_MODE_OPTIONS[1]
            elif player.get("sensory_mode") != SENSORY_MODE_OPTIONS[1]:
                player["sensory_mode"] = SENSORY_MODE_OPTIONS[0]

            if audit.get("health_status") in ("Healthy", "Minor Injuries", "Severely Injured", "Hospitalized", "Deceased"):
                player["health_status"] = audit["health_status"]
            if isinstance(audit.get("injuries_update"), list):
                player["injuries"] = [str(x) for x in audit["injuries_update"]]

            # Capture active timed event before advancing clock so Python can hard-clamp end times (e.g. 11:40 SHARP)
            _pre_timed_ev = _get_active_timed_event(state)

            # Compute elapsed time first so duration-based recovery scales accurately
            if skip_override:
                elapsed_secs = 0
            elif isinstance(audit.get("time_update"), dict):
                tu = audit["time_update"]
                old_month = str(player["calendar"].get("month", "February"))
                old_day_num = int(player["calendar"].get("day", 26))
                old_day_cnt = int(player["calendar"].get("day_counter", 1))
                old_arc = int(gs.get("current_arc_order", 1))
                new_arc = int(audit.get("arc_order") or old_arc)

                m_val = tu.get("month", old_month)
                if m_val in MONTHS:
                    player["calendar"]["month"] = m_val
                new_month = str(player["calendar"]["month"])
                d_val = _safe_int(tu.get("day"), old_day_num)
                new_day_num = max(1, min(MONTH_DAYS.get(new_month, 30), d_val))
                player["calendar"]["day"] = new_day_num
                player["calendar"]["time"] = _sanitize_hhmm(tu.get("time", player["calendar"]["time"]), player["calendar"]["time"])
                player["calendar"]["seconds_remainder"] = 0

                if (new_month, new_day_num) != (old_month, old_day_num):
                    exact_diff = _calendar_days_between(old_arc, old_month, old_day_num, new_arc, new_month, new_day_num)
                    day_diff = exact_diff if exact_diff > 0 else max(0, _safe_int(tu.get("day_counter"), old_day_cnt) - old_day_cnt)
                    player["calendar"]["day_counter"] = old_day_cnt + day_diff
                else:
                    day_diff = 0
                    player["calendar"]["day_counter"] = old_day_cnt
                elapsed_secs = max(60, day_diff * 86400) if day_diff > 0 else max(0, _safe_int(audit.get("seconds_elapsed"), 3600))
            else:
                is_combat = bool(audit.get("is_combat_or_intense", False))
                min_secs = 15 if is_combat else 120
                if audit.get("seconds_elapsed") is not None:
                    elapsed_secs = max(min_secs, _safe_int(audit.get("seconds_elapsed"), min_secs))
                elif audit.get("minutes_elapsed") is not None:
                    elapsed_secs = max(min_secs, _safe_int(audit.get("minutes_elapsed"), 2) * 60)
                else:
                    elapsed_secs = min_secs
                _advance_calendar_seconds(player["calendar"], elapsed_secs)

            _enforce_timed_event_clock(_pre_timed_ev, state, narrative=narrative, user_action=last_user_action)

            # Graduated Per-Action G-Force & Gear Tier Check (Pull + Push combined per maneuver; resets on release)
            if threads_spent > 0 and player["health_status"] != "Deceased":
                _, g_label, safe_max, buffer_max, minor_max = _get_gear_tier_info(player.get("current_outfit", "casual"))
                if threads_spent > minor_max:
                    player["stamina"] = max(0, player["stamina"] - 22)
                    player["sensory_strain"] = min(100, player["sensory_strain"] + 30)
                    if player.get("health_status") in ("Healthy", "Minor Injuries"):
                        player["health_status"] = "Severely Injured"
                    extra_blocks += (
                        f"\n\n> **[PER-ACTION G-FORCE — MODERATE/SEVERE INJURY ({threads_spent} Threads / {threads_spent * 3} Strands in {g_label})]** "
                        f"Exceeded {minor_max}-thread limit for {g_label}—dislocations, torn ligaments, or fractures from raw kinetic backlash."
                    )
                elif threads_spent > buffer_max:
                    player["stamina"] = max(0, player["stamina"] - 10)
                    player["sensory_strain"] = min(100, player["sensory_strain"] + 15)
                    if player.get("health_status") == "Healthy":
                        player["health_status"] = "Minor Injuries"
                    extra_blocks += (
                        f"\n\n> **[PER-ACTION G-FORCE — MINOR INJURY ({threads_spent} Threads / {threads_spent * 3} Strands in {g_label})]** "
                        f"Exceeded {buffer_max}-thread buffered limit for {g_label}—muscle strains, joint sprains, or bruising."
                    )

            # High-Charge Saturation alert (80+ threads in a turn) — no battery cap
            if threads_spent >= 80 and player["health_status"] != "Deceased":
                extra_blocks += (
                    f"\n\n> *[HIGH-CHARGE SATURATION ({threads_spent} Arc Threads / {threads_spent * 3} Strands) — "
                    "Ambient current lifts pebbles/dust/conductive debris and stands Ben's straight dark sandy brown hair on end (hood down).]*"
                )

            # 3-Stage D100 Recovery System (Severity -> Duration -> Duration-Scaled Amount Recovered)
            is_recovering = bool(audit.get("is_resting_or_recovering", False)) or (elapsed_secs >= 3600 and not bool(audit.get("is_combat_or_intense", False)))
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

            tier_alias = {
                "MINOR": "MINOR", "ASSIST": "MINOR", "WARNING": "MINOR", "LOW": "MINOR",
                "DEFENSE": "DEFENSE", "DEFEND": "DEFENSE", "BLOCK": "DEFENSE", "SHIELD": "DEFENSE", "DEFLECT": "DEFENSE", "DIVERT": "DEFENSE",
                "CRITICAL": "CRITICAL", "MAJOR": "CRITICAL", "HIGH": "CRITICAL", "SAVE": "CRITICAL", "RESCUE": "CRITICAL", "RUBBLE": "CRITICAL",
                "APEX": "APEX", "ZERO": "APEX", "ZERO_POINTER": "APEX", "ZERO-POINTER": "APEX", "HEROIC": "APEX", "LIFE_SAVING": "APEX",
            }
            sac_alias = {
                "IN_STRIDE": "IN_STRIDE", "NONE": "IN_STRIDE",
                "ABORTED_KILL": "ABORTED_KILL", "ABORTED": "ABORTED_KILL", "SACRIFICE": "ABORTED_KILL",
                "ZERO_SCORE_FOCUS": "ZERO_SCORE_FOCUS", "ZERO_SCORE": "ZERO_SCORE_FOCUS",
            }
            risk_alias = {
                "SAFE": "SAFE", "NONE": "SAFE",
                "HAZARD": "HAZARD", "DANGER": "HAZARD",
                "INJURY": "INJURY", "INJURED": "INJURY", "HURT": "INJURY",
            }
            new_rescue_events = audit.get("rescue_events_added")
            added_any_rescue = False
            if isinstance(new_rescue_events, list) and new_rescue_events:
                r_events = metrics.setdefault("rescue_events", [])
                for ev in new_rescue_events:
                    if isinstance(ev, dict):
                        norm_tier = tier_alias.get(str(ev.get("tier", "")).strip().upper(), "")
                        if norm_tier in BASE_POINTS:
                            norm_sac = sac_alias.get(str(ev.get("sacrifice", "IN_STRIDE")).strip().upper(), "IN_STRIDE")
                            norm_risk = risk_alias.get(str(ev.get("risk", "SAFE")).strip().upper(), "SAFE")
                            r_events.append({"tier": norm_tier, "sacrifice": norm_sac, "risk": norm_risk})
                            added_any_rescue = True

            rp_delta = _safe_int(audit.get("rescue_points_delta", 0))
            if is_entrance_exam_arc(state):
                # Fallback: if auditor reported rescue_points_delta without rescue_events_added, convert so points are never lost
                if rp_delta > 0 and not added_any_rescue:
                    synth_tier = "APEX" if rp_delta >= 40 else "CRITICAL" if rp_delta >= 18 else "DEFENSE" if rp_delta >= 8 else "MINOR"
                    metrics.setdefault("rescue_events", []).append({"tier": synth_tier, "sacrifice": "IN_STRIDE", "risk": "HAZARD" if rp_delta >= 18 else "SAFE"})
                if metrics.get("rescue_events"):
                    metrics["rescue_points"] = calculate_rescue_points(
                        metrics["rescue_events"], metrics.get("villain_points", 0)
                    )
                elif rp_delta != 0:
                    metrics["rescue_points"] = max(0, metrics.get("rescue_points", 0) + rp_delta)
            elif rp_delta != 0:
                metrics["rescue_points"] = max(0, metrics.get("rescue_points", 0) + rp_delta)

            if isinstance(audit.get("arc_metrics_patch"), dict):
                cur_arc_order = int(gs.get("current_arc_order", 1))
                cur_bucket = get_arc_score_bucket(metrics, cur_arc_order, get_active_arc(state, cur_arc_order))
                for mk, mv in audit["arc_metrics_patch"].items():
                    if mk == "villain_points" and vp_delta == 0:
                        metrics["villain_points"] = max(0, _safe_int(mv, metrics.get("villain_points", 0)))
                    elif mk in cur_bucket:
                        cur_bucket[mk] = mv

            if audit.get("notable_play"):
                metrics.setdefault("notable_plays", []).append(str(audit["notable_play"]))

            if audit.get("enrollment_status") in ENROLLMENT_STATUSES:
                gs["enrollment_status"] = audit["enrollment_status"]
                if audit["enrollment_status"] != "APPLICANT":
                    player["exam_results_revealed"] = True

            if audit.get("exam_or_loss_note"):
                player.setdefault("exam_losses_log", []).append(str(audit["exam_or_loss_note"]))

            if player["sensory_strain"] >= 75:
                extra_blocks += (
                    f"\n\n> **[HIGH SENSORY STRAIN ({player['sensory_strain']}%)]** "
                    "Heavy cranial pressure builds behind Ben's eyes and temples with sharp chest tightness from uninsulated strand/vibration overload."
                )

            if player["health_status"] == "Deceased":
                extra_blocks += "\n\n> **[DECEASED — GAME OVER]** Ben Hanson has fallen. Click **Undo** to rewind this turn or **Reset** to start a new playthrough."

            if audit.get("outfit") in player["wardrobe"]:
                player["current_outfit"] = audit["outfit"]

            if audit.get("arc_order") is not None:
                prev_order = int(gs.get("current_arc_order", 1))
                prev_title = gs.get("current_arc_name", "")
                target_order = _safe_int(audit["arc_order"], prev_order)
                for entry in state["lorebook"]:
                    if entry["arc_order"] == target_order:
                        if target_order != prev_order and not any(
                            s.get("arc_order") == prev_order for s in state.get("arc_summaries", [])
                        ):
                            arc_sum = _summarize_completed_arc(provider, api_key, model_name, state, prev_order, prev_title)
                            state.setdefault("arc_summaries", []).append({
                                "arc_order": prev_order,
                                "title": prev_title,
                                "summary": arc_sum,
                            })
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
                if len(mem) > 30:
                    oldest = mem[:12]
                    state["story_so_far"] = _compress_memory_log(
                        provider, api_key, model_name, state.get("story_so_far", ""), oldest
                    )
                    state["memory_log"] = mem[12:]

            if audit.get("new_divergence"):
                state["canon_divergence_log"].append(audit["new_divergence"])

            if player["calendar"]["month"] == "June" and player["calendar"]["day"] >= 24 and player["age"] < 16:
                player["age"] = 16

            ledger = state.setdefault("active_scene_ledger", copy.deepcopy(DEFAULT_SCENE_LEDGER))
            ledger["location"] = player["scene_location"]
            ledger["exact_time"] = f"{player['calendar']['month']} {player['calendar']['day']} · {player['calendar']['time']}"
            ledger["outfit_worn"] = player["current_outfit"]
            if isinstance(audit.get("active_scene_ledger"), dict):
                asl = audit["active_scene_ledger"]
                if asl.get("location"):
                    ledger["location"] = str(asl["location"])
                if isinstance(asl.get("npcs_present"), list):
                    ledger["npcs_present"] = [str(x) for x in asl["npcs_present"]]
                if asl.get("immediate_threats_or_goals"):
                    ledger["immediate_threats_or_goals"] = str(asl["immediate_threats_or_goals"])

        cal = player["calendar"]
        pts_str = ""
        if metrics.get("villain_points", 0) > 0:
            pts_str = f" · Pts `V:{metrics['villain_points']}`"

        mastery_pct = int(player.get("quirk_training_mastery", 0))
        t_act = int(player.get("arc_threads_used", 0))
        p_pull_act = int(player.get("last_pull_threads", 0))
        p_push_act = int(player.get("last_push_threads", 0))
        split_str = f" `{p_pull_act} Pull+{p_push_act} Push`" if (p_pull_act > 0 and p_push_act > 0) else ""
        slingshot_str = " · `Supersonic`" if player.get("supersonic_slingshot_unlocked") else ""
        mastery_str = f" · Threads `{t_act}`{split_str} (`{t_act * 3}s`) · Mastery `{mastery_pct}%`{slingshot_str}"
        assistant_turns = sum(1 for m in st.session_state.messages if m["role"] == "assistant")
        quicksave_tag = " · `Auto Quick-Saved`" if (assistant_turns > 0 and assistant_turns % 10 == 0) else ""

        _rec_wd = _get_academic_weekday(int(gs.get('current_arc_order', 1)), cal['month'], int(cal['day']))
        _rec_sec = f":{int(cal.get('seconds_remainder', 0)):02d}" if int(cal.get('seconds_remainder', 0)) > 0 else ""
        receipt = (
            f"\n\n---\n*`{_rec_wd}, {cal['month']} {cal['day']} · {cal['time']}{_rec_sec} (Day {cal['day_counter']})` | "
            f"`{player['scene_location']}` | `{player['health_status']}` | Outfit: `{player['current_outfit']}` | "
            f"Status: `{gs['enrollment_status']}` | Mode: `{player['sensory_mode']}` · "
            f"Stamina `{player['stamina']}%` · Sensory Strain `{player['sensory_strain']}%`{mastery_str}{pts_str}{quicksave_tag}*"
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
    activate_slot("Main")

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
    st.header("Save & Setup")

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
        save_payload = json.dumps({"state": state, "messages": st.session_state.messages}, ensure_ascii=False, separators=(",", ":"))
        st.download_button(
            "Save File",
            data=save_payload,
            file_name=SAVE_FILE,
            mime="application/json",
            use_container_width=True
        )

    if os.path.exists(QUICKSAVE_FILE):
        if st.button("Load Quick-Save (Auto Every 10 Turns)", use_container_width=True):
            qs_state, qs_msgs = load_quicksave(st.session_state.active_slot)
            if qs_state and qs_msgs:
                push_undo(state, st.session_state.messages)
                st.session_state.game_state = qs_state
                st.session_state.messages = qs_msgs
                save_slot(st.session_state.active_slot, qs_state, qs_msgs)
                st.success("Restored playthrough from background Quick-Save!")
                st.rerun()

    if st.session_state.get("pending_update"):
        st.warning(f"Save current progress and merge the latest `{_get_template_path()}` updates?")
        u1, u2 = st.columns(2)
        with u1:
            if st.button("Save & Update", use_container_width=True):
                sync_slot_with_template(st.session_state.active_slot, state, st.session_state.messages)
                st.success("Save updated with latest code while keeping your progress!")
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
                st.session_state.undo_history = []
                st.session_state.redo_history = []
                st.success("Save file loaded!")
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

    st.subheader("Arc Threads Training")
    mastery = max(0, min(100, int(player.get("quirk_training_mastery", 0))))
    st.progress(
        mastery / 100.0,
        text=f"Arc Threads Conditioning & Control: {mastery}%"
    )
    tr_c1, tr_c2 = st.columns(2)
    with tr_c1:
        if st.button("+2% Train", use_container_width=True):
            player["quirk_training_mastery"] = min(100, mastery + 2)
            save_slot(st.session_state.active_slot, state, st.session_state.messages)
            st.rerun()
    with tr_c2:
        if st.button("+5% Intense", use_container_width=True):
            player["quirk_training_mastery"] = min(100, mastery + 5)
            save_slot(st.session_state.active_slot, state, st.session_state.messages)
            st.rerun()
    slingshot_checked = st.checkbox(
        "Supersonic Slingshot & Cushion Shock (Trained)",
        value=bool(player.get("supersonic_slingshot_unlocked", False))
    )
    if slingshot_checked != bool(player.get("supersonic_slingshot_unlocked", False)):
        player["supersonic_slingshot_unlocked"] = slingshot_checked
        save_slot(st.session_state.active_slot, state, st.session_state.messages)
        st.rerun()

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

    quirk_stage, capabilities, drawback_note, range_cap = get_biofield_progression(player, state)
    st.write(f"**Stage:** {quirk_stage}")
    st.write(f"**Range & Control:** {range_cap}")
    st.caption("**Capabilities:** " + " | ".join(capabilities))
    st.caption(drawback_note)

    st.progress(max(0, min(100, player["stamina"])) / 100, text=f"Physical Stamina: {player['stamina']}%")
    st.progress(max(0, min(100, player["sensory_strain"])) / 100, text=f"Sensory Strain (Headache / Chest Tightness): {player['sensory_strain']}%")

    t_act = max(0, int(player.get("arc_threads_used", 0)))
    _, sb_g_label, sb_safe, sb_buf, _ = _get_gear_tier_info(player.get("current_outfit", "casual"))
    st.progress(min(1.0, t_act / 200.0), text=f"Last Action: {t_act} Threads ({t_act * 3}s) · {sb_g_label} Safe: <= {sb_safe} (Buffer <= {sb_buf})")
    with st.expander("Arc Threads Physics & Gear Calculator", expanded=False):
        calc_pull = st.number_input("Pull Threads", min_value=0, max_value=200, value=max(1, t_act or 3), step=1, key="calc_pull_input")
        calc_push = st.number_input("Push Threads", min_value=0, max_value=200, value=0, step=1, key="calc_push_input")
        calc_mass = st.number_input("Target Weight (lbs)", min_value=1.0, max_value=50000.0, value=170.0, step=10.0, key="calc_mass_input")
        c_res = calculate_arc_thread_physics(
            max(1, int(calc_pull) + int(calc_push)),
            target_mass_lbs=float(calc_mass),
            gear_tier=player.get("current_outfit", "casual"),
            pull_threads=int(calc_pull),
            push_threads=int(calc_push),
        )
        st.write(f"**Total Single-Action Load:** `{c_res['arc_threads']} Threads` (`{c_res['strands']} Strands`)")
        st.write(f"**Combined Force:** `{c_res['force_lbs']} lbs` (`{c_res['force_newtons']} N` · `{c_res['ben_g']}g` load · `{c_res['target_g']}g` on target)")
        st.write(f"**Recoil on Ben:** `{c_res['recoil_g_on_ben']}g` — {c_res['recoil_status']}")
        st.write(f"**Tracking:** {c_res['tracking_lock']}")
        st.write(f"**Speed Benchmark:** `~{c_res['approx_speed_mph']} mph` (`~{c_res['approx_speed_kmh']} km/h`)")
        st.write(f"**Tell:** {c_res['visibility_tell']}")
        st.write(f"**Active Gear ({c_res['gear_label']}):** `{c_res['injury_tier']}`")

    curr_mode = player.get("sensory_mode", SENSORY_MODE_OPTIONS[0])
    selected_mode = st.selectbox(
        "Arc Threads Active Mode",
        SENSORY_MODE_OPTIONS,
        index=SENSORY_MODE_OPTIONS.index(curr_mode) if curr_mode in SENSORY_MODE_OPTIONS else 0
    )
    if selected_mode != player.get("sensory_mode"):
        player["sensory_mode"] = selected_mode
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

    lenses_checked = st.checkbox("Wearing Glasses (-1.00, Daily Life)", value=bool(player.get("wearing_lenses", True)))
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
        if state.get("arc_summaries"):
            st.markdown("**Completed Arc Milestones:**")
            for a_sum in state["arc_summaries"]:
                st.write(f"- **[{a_sum.get('arc_order')}] {a_sum.get('title')}:** {a_sum.get('summary')}")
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
            elif msg.get("state_snapshot"):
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

if submission := st.chat_input("Speak Ben's action, or /skip to [event] / [block|day|arc] + what Ben did...", accept_audio=True):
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
        if prompt.strip().lower().startswith("/skip"):
            ok, skip_msg, skip_dir = _apply_skip_command(state, prompt)
            if not ok:
                st.info(skip_msg)
                st.stop()
            push_undo(state, st.session_state.messages)
            cal_now = state["player"]["calendar"]
            skip_user_text = f"*[Time Skip: `{prompt.strip()}` -> {cal_now['month']} {cal_now['day']} · {cal_now['time']} ({skip_msg})]*"
            st.session_state.pending_roll_directive = skip_dir
            st.session_state.messages.append({"role": "user", "content": skip_user_text})
            save_slot(st.session_state.active_slot, state, st.session_state.messages)
            with st.chat_message("user"):
                st.markdown(skip_user_text)
            generate_reply(provider, api_key, model_name, st.session_state.active_slot, state, skip_override=True)
            st.rerun()
        else:
            push_undo(state, st.session_state.messages)
            st.session_state.messages.append({"role": "user", "content": prompt})
            save_slot(st.session_state.active_slot, state, st.session_state.messages)
            with st.chat_message("user"):
                st.markdown(prompt)

            generate_reply(provider, api_key, model_name, st.session_state.active_slot, state)
            st.rerun()