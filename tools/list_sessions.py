"""list_sessions tool."""

from .common import ToolError, public_session, require_student_access
from store import parse_datetime

NAME = "list_sessions"

DESCRIPTION = (
    "List a student's sessions, sorted by start time (earliest first). Optionally "
    "filter with status='upcoming' (sessions whose start is at or after the current "
    "time) or status='past' (sessions whose start is before the current time); omit "
    "status to get all sessions. Each session includes its status (scheduled, "
    "completed, cancelled) and the family-visible summary. Internal notes are never "
    "returned. Only works for a student the caller is allowed to access."
)

INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "student_id": {
            "type": "string",
            "description": "The student's id, e.g. 'ST001'.",
        },
        "status": {
            "type": "string",
            "enum": ["upcoming", "past"],
            "description": "Optional filter: 'upcoming' or 'past'. Omit to list all sessions.",
        },
    },
    "required": ["student_id"],
    "additionalProperties": False,
}

TOOL = {"name": NAME, "description": DESCRIPTION, "input_schema": INPUT_SCHEMA}


def run(store, caller, args):
    if "student_id" not in args:
        raise ToolError("invalid_request", "student_id is required.")
    student = require_student_access(store, caller, args.get("student_id"))
    sid = student["student_id"].strip().upper()

    status_filter = args.get("status")
    if status_filter is not None:
        if not isinstance(status_filter, str) or status_filter not in ("upcoming", "past"):
            raise ToolError(
                "invalid_request",
                "status must be 'upcoming', 'past', or omitted.",
            )

    rows = []
    seen = set()
    for session in store.sessions:
        if session["student_id"].strip().upper() != sid:
            continue
        session_id = session["session_id"].strip().upper()
        if session_id in seen:
            continue
        seen.add(session_id)
        start = parse_datetime(session["start"])
        if status_filter == "upcoming" and start < store.now:
            continue
        if status_filter == "past" and start >= store.now:
            continue
        rows.append((start, session_id, session))

    rows.sort(key=lambda row: (row[0], row[1]))
    return {"sessions": [public_session(session) for _, _, session in rows]}
