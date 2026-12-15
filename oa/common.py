"""Paths, settings and small helpers shared by every stage."""

import json
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARCHIVE = ROOT / "archive"
FILES = ARCHIVE / "files"
DATA = ROOT / "data"
QUESTIONS = DATA / "questions.jsonl"
INTERVIEWS = DATA / "interviews.jsonl"
STATE = ROOT / "state.json"
LOGS = ROOT / "logs"
PROFILE = ROOT / "chrome_profile"
PROMPTS = ROOT / "prompts"
LEETCODE = DATA / "leetcode.jsonl"
CACHE = ROOT / "cache"  # other practice sites' problem lists, downloaded again when old
GITHUB_REPO = "MSR327/Arigatho"

BASE_URL = "https://www.oahelper.in"
# Every joined OAHelper group is read, except these (an event and the site team's chat) and
# internship groups: the user prepares for placements only (29 Oct).
SKIP_GROUPS = {"navratri-challenge", "oahelper-team"}
SKIP_ROLES = {"Internship"}
GROUPS_FILE = DATA / "groups.json"  # name, company/college and kind of each group, saved by fetch
BACKFILL_FROM = "2026-07-20"
REQUEST_GAP = 1.0  # seconds between requests to oahelper.in
BATCH_SIZE = 40  # messages per Gemini batch call
# Fastest/cheapest Gemini model that does each job well: sorting, deduplication, re-tagging, and
# interview extraction work well on Flash-Lite; naming the nearest practice problem benefits from
# Flash's broader coding-problem recall.
MODELS = {
    "sort": "gemini-3.5-flash-lite",
    "dedupe": "gemini-3.5-flash-lite",
    "enrich": "gemini-3.5-flash-lite",
    "nearest": "gemini-3.5-flash",
    "interview": "gemini-3.5-flash-lite",
}
GEMINI_REQUEST_GAP = 2.0  # seconds between Gemini API calls to avoid bursting free-tier RPM
KEYCHAIN_SERVICE = "oa-tracker"
GEMINI_KEYCHAIN_SERVICE = "oa-tracker-gemini"

# Grouped for the README; TOPICS (the flat list the model chooses from) is built from these.
TOPIC_GROUPS = {
    "DSA": ["Arrays", "Strings", "Hashing", "Two Pointers", "Sliding Window", "Binary Search",
            "Sorting", "Greedy", "DP", "Graphs", "Trees", "Heaps", "Stack/Queue", "Linked List",
            "Math", "Bit Manipulation", "Recursion/Backtracking"],
    "CS & software": ["SQL", "OS/DBMS/CN MCQ", "OOP", "Code Output (C/C++/Java/Python)",
                      "Python & Pandas", "ML/AI", "Web Dev", "Software Engineering"],
    "EE & core": ["Circuits", "Analog Electronics", "Digital Electronics", "Signals & Systems",
                  "Control Systems", "Communication", "Mechanical"],
    "Finance & business": ["Finance", "Guesstimates & Cases"],
    "General": ["Aptitude", "Verbal", "Puzzles", "HR & Behavioral", "OA Format", "Other"],
}
TOPICS = [t for group in TOPIC_GROUPS.values() for t in group]


# Same place, different spellings (keys are lowercase). Applied to every question.
COLLEGE_ALIASES = {
    "iit (ism) dhanbad": "IIT Dhanbad", "iit ism dhanbad": "IIT Dhanbad",
    "ism dhanbad": "IIT Dhanbad", "nit karnataka": "NIT Surathkal",
    "nitk surathkal": "NIT Surathkal", "nit tiruchirappalli": "NIT Trichy",
    "iit (bhu) varanasi": "IIT BHU", "iit bhu varanasi": "IIT BHU", "iit kgp": "IIT Kharagpur",
    "dtu": "Delhi Technological University",
    "bhu": "IIT BHU",  # the groups are IIT/NIT/IIIT-only, so a "_BHU" poster is from IIT (BHU)
}
COMPANY_ALIASES = {
    "eternal": "Eternal (Zomato)", "zomato": "Eternal (Zomato)", "amex": "American Express",
    "info edge": "InfoEdge",
}


def load_groups():
    """{slug: {"name", "company", "role"}} as last saved by fetch."""
    return json.loads(GROUPS_FILE.read_text()) if GROUPS_FILE.exists() else {}


def skip_group(slug, role):
    return slug in SKIP_GROUPS or role in SKIP_ROLES


def canonical(name, aliases):
    name = " ".join(name.split())
    return aliases.get(name.lower(), name)


def log(msg):
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    print(line, flush=True)
    LOGS.mkdir(exist_ok=True)
    with (LOGS / "run.log").open("a") as f:
        f.write(line + "\n")


def short_error(e):
    """One-line error text. Playwright errors append a call log with request cookies."""
    first = (str(e).splitlines() or [""])[0]
    return f"{type(e).__name__}: {first[:160]}"


def notify(msg):
    safe = msg.replace('"', "'")
    subprocess.run(["osascript", "-e", f'display notification "{safe}" with title "OA tracker"'],
                   check=False)


def load_creds(service=KEYCHAIN_SERVICE):
    r = subprocess.run(["security", "find-generic-password", "-s", service, "-g"],
                       capture_output=True, text=True)
    acct = re.search(r'"acct"<blob>="([^"]*)"', r.stdout)
    pwd = re.search(r'^password: "(.*)"$', r.stderr, re.M)
    return (acct.group(1), pwd.group(1)) if r.returncode == 0 and acct and pwd else None


def save_creds(user, pwd, service=KEYCHAIN_SERVICE):
    subprocess.run(["security", "add-generic-password", "-U", "-s", service, "-a", user, "-w", pwd],
                   capture_output=True, check=False)


def load_gemini_key():
    """Return GEMINI_API_KEY from the environment or macOS Keychain, or None."""
    env = os.environ.get("GEMINI_API_KEY", "").strip()
    if env:
        return env
    creds = load_creds(GEMINI_KEYCHAIN_SERVICE)
    return creds[1].strip() if creds and creds[1].strip() else None


def read_jsonl(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def append_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
