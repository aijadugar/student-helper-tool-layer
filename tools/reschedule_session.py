"""reschedule_session tool."""

from .common import ToolError, public_session, require_student_access
from store import IST, format_datetime, parse_datetime

NAME = "reschedule_session"

DESCRIPTION = (
    "Move one of a student's scheduled sessions to a new date and time. This changes "
    "the real booking (it is recorded in actions_log.jsonl and visible to later "
    "list_sessions calls) but does not notify anyone. Rules, all enforced: the caller "
    "must have access to the session's student; only sessions with status 'scheduled' "
    "can be moved; past sessions cannot be moved; the request needs at least 12 hours' "
    "notice before the current session start and the new time must be at least 12 "
    "hours from now; each student may reschedule at most 3 sessions per calendar "
    "month; no sessions are held from 30 December to 3 January. new_datetime must be a "
    "full ISO-8601 datetime with a time, e.g. '2026-12-28T17:30:00+05:30' (IST is "
    "assumed if no offset is given). Never call this to 'check' availability - only "
    "call it when the user has confirmed the move. Confirm the student_id and "
    "session_id from other tools first."
)

INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "session_id": {
            "type": "string",
            "description": "The session to move, e.g. 'S005'.",
        },
        "new_datetime": {
            "type": "string",
            "description": "New start date and time in ISO-8601, e.g. '2026-12-28T17:30:00+05:30'.",
        },
    },
    "required": ["session_id", "new_datetime"],
    "additionalProperties": False,
}

TOOL = {"name": NAME, "description": DESCRIPTION, "input_schema": INPUT_SCHEMA}

MAX_RESCHEDULES_PER_MONTH = 3
MIN_NOTICE_HOURS = 12


def _in_winter_break(dt):
    local = dt.astimezone(IST)
    md = (local.month, local.day)
    # 30 December through 3 January inclusive (wraps across the new year).
    return md >= (12, 30) or md <= (1, 3)


def run(store, caller, args):
    if "session_id" not in args:
        raise ToolError("invalid_request", "session_id is required.")
    if "new_datetime" not in args:
        raise ToolError("invalid_request", "new_datetime is required.")
    session_id = args.get("session_id")
    if not isinstance(session_id, str) or not session_id.strip():
        raise ToolError("invalid_request", "session_id must be a non-empty string.")

    try:
        new_dt = parse_datetime(args.get("new_datetime"))
    except (ValueError, TypeError):
        raise ToolError(
            "invalid_request",
            "new_datetime must be a valid ISO-8601 datetime including a time, "
            "e.g. 2026-12-28T17:30:00+05:30.",
        )

    session = store.sessions_by_id.get(session_id.strip().upper())
    if session is None:
        raise ToolError("not_found", f"No session exists with id '{session_id}'.")

    # Confirm the caller may act for the session's student.
    require_student_access(store, caller, session["student_id"])
    student_id = session["student_id"].strip().upper()

    if session.get("status") != "scheduled":
        raise ToolError(
            "invalid_request",
            f"Session {session['session_id']} has status '{session.get('status')}' and "
            "cannot be rescheduled; only scheduled sessions can be moved.",
        )

    current_start = parse_datetime(session["start"])
    now = store.now

    if current_start <= now:
        raise ToolError(
            "invalid_request",
            f"Session {session['session_id']} is in the past and cannot be rescheduled.",
        )

    notice = current_start - now
    if notice.total_seconds() < MIN_NOTICE_HOURS * 3600:
        raise ToolError(
            "invalid_request",
            f"Session {session['session_id']} starts in less than {MIN_NOTICE_HOURS} "
            "hours; sessions can only be rescheduled with at least "
            f"{MIN_NOTICE_HOURS} hours' notice.",
        )

    if new_dt <= now:
        raise ToolError("invalid_request", "new_datetime must be in the future.")

    if (new_dt - now).total_seconds() < MIN_NOTICE_HOURS * 3600:
        raise ToolError(
            "invalid_request",
            f"The new time must be at least {MIN_NOTICE_HOURS} hours from now.",
        )

    if new_dt == current_start:
        raise ToolError("invalid_request", "The session is already at that time.")

    if _in_winter_break(new_dt):
        raise ToolError(
            "invalid_request",
            "No sessions are held from 30 December to 3 January; choose another date.",
        )

    used = store.reschedule_count_this_month(student_id)
    if used >= MAX_RESCHEDULES_PER_MONTH:
        raise ToolError(
            "invalid_request",
            f"Student {student_id} has already rescheduled {used} session(s) this "
            f"month; the limit is {MAX_RESCHEDULES_PER_MONTH} per month.",
        )

    session["start"] = format_datetime(new_dt)

    data = {"session": public_session(session)}
    store.append_action(
        {
            "tool": NAME,
            "timestamp": format_datetime(now),
            "caller_id": caller.caller_id,
            "role": caller.role,
            "args": {"session_id": session["session_id"], "new_datetime": format_datetime(new_dt)},
            "result": data,
        }
    )
    return data
