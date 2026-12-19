"""In-memory data store for the Alcovia assistant tool layer.

All data is loaded from data/. Mutations made by action tools live in memory
(and are appended to actions_log.jsonl). POST /reset reloads the original
dataset and clears the action log.
"""

import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from threading import RLock

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
ACTIONS_LOG = ROOT / "actions_log.jsonl"

# "now" and all data use Asia/Kolkata (UTC+05:30, no DST).
IST = timezone(timedelta(hours=5, minutes=30))

_ISO_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_DMY_DATE_RE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")


def parse_datetime(value, default_tz=IST):
    """Parse an ISO-8601 datetime string into an aware datetime.

    Accepts a trailing 'Z'. Naive datetimes are interpreted in IST.
    Raises ValueError for anything that is not a valid datetime with a time.
    """
    if not isinstance(value, str):
        raise ValueError("datetime must be a string")
    s = value.strip()
    if not s:
        raise ValueError("datetime is empty")
    if "T" not in s and " " not in s:
        raise ValueError("datetime must include both a date and a time")
    if s.endswith(("Z", "z")):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=default_tz)
    return dt


def parse_date(value, allow_dmy=False):
    """Parse a calendar date.

    Accepts YYYY-MM-DD, and (for log rows) DD/MM/YYYY.
    Returns a datetime.date. Raises ValueError if invalid.
    """
    if not isinstance(value, str):
        raise ValueError("date must be a string")
    s = value.strip()
    m = _ISO_DATE_RE.match(s)
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    if allow_dmy:
        m = _DMY_DATE_RE.match(s)
        if m:
            # Dataset uses DD/MM/YYYY (e.g. 17/12/2026, 07/12/2026, 09/11/2026).
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    raise ValueError("invalid date: %r" % (value,))


def format_datetime(dt):
    """Render an aware datetime in IST using the same shape as the dataset."""
    return dt.astimezone(IST).replace(microsecond=0).isoformat()


class Store:
    def __init__(self, data_dir=DATA_DIR, actions_log=ACTIONS_LOG):
        self.data_dir = Path(data_dir)
        self.actions_log = Path(actions_log)
        self.lock = RLock()
        self.reset()

    def reset(self):
        with self.lock:
            def load(name):
                with open(self.data_dir / f"{name}.json", "r", encoding="utf-8") as f:
                    return json.load(f)

            self.students = load("students")
            self.parents = load("parents")
            self.coaches = load("coaches")
            self.roadmaps = load("roadmaps")
            self.sessions = load("sessions")
            self.progress_logs = load("progress_logs")
            self.faqs = load("faqs")
            self.meta = load("meta")

            self.now = parse_datetime(self.meta["now"])
            self.students_by_id = {
                s["student_id"].strip().upper(): s for s in self.students
            }
            self.parents_by_id = {
                p["parent_id"].strip().upper(): p for p in self.parents
            }
            self.coaches_by_id = {
                c["coach_id"].strip().upper(): c for c in self.coaches
            }
            self.roadmaps_by_student = {
                r["student_id"].strip().upper(): r for r in self.roadmaps
            }
            self.sessions_by_id = {}
            for s in self.sessions:
                sid = s["session_id"].strip().upper()
                # Keep the first row if the sheet contains duplicate rows.
                self.sessions_by_id.setdefault(sid, s)

            self.actions = []
            self._task_counter = 0
            self._feedback_counter = 0

            # Clear / create the action log so every run starts clean.
            with open(self.actions_log, "w", encoding="utf-8"):
                pass

    def next_task_id(self):
        self._task_counter += 1
        return f"T-{self._task_counter:04d}"

    def next_feedback_id(self):
        self._feedback_counter += 1
        return f"FB-{self._feedback_counter:04d}"

    def append_action(self, record):
        """Persist one successful action to memory and actions_log.jsonl."""
        with self.lock:
            self.actions.append(record)
            with open(self.actions_log, "a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")

    def reschedule_count_this_month(self, student_id):
        """Number of reschedules already performed for this student this month."""
        month = self.now.astimezone(IST).strftime("%Y-%m")
        count = 0
        for rec in self.actions:
            if rec.get("tool") != "reschedule_session":
                continue
            task = rec.get("result", {}).get("session", {})
            if str(task.get("student_id", "")).upper() != student_id:
                continue
            try:
                ts = parse_datetime(rec.get("timestamp"))
            except ValueError:
                continue
            if ts.astimezone(IST).strftime("%Y-%m") == month:
                count += 1
        return count


store = Store()
