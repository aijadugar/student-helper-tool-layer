"""get_progress tool."""

from .common import ToolError, require_student_access
from store import parse_date

NAME = "get_progress"

DESCRIPTION = (
    "Get a student's dated progress log entries, sorted by date (earliest first). "
    "Optionally pass 'from' and/or 'to' dates (YYYY-MM-DD, inclusive) to filter to a "
    "date range. Returns entries with log_id, student_id, date (YYYY-MM-DD) and text. "
    "Returns an empty list if the student has no entries in range. Only works for a "
    "student the caller is allowed to access."
)

INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "student_id": {
            "type": "string",
            "description": "The student's id, e.g. 'ST012'.",
        },
        "from": {
            "type": "string",
            "description": "Optional start date, inclusive, in YYYY-MM-DD format.",
        },
        "to": {
            "type": "string",
            "description": "Optional end date, inclusive, in YYYY-MM-DD format.",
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

    def date_arg(key):
        value = args.get(key)
        if value is None:
            return None
        if isinstance(value, str) and not value.strip():
            raise ToolError("invalid_request", f"'{key}' must be a valid date (YYYY-MM-DD).")
        try:
            return parse_date(value, allow_dmy=False)
        except ValueError:
            raise ToolError("invalid_request", f"'{key}' must be a valid date in YYYY-MM-DD format.")

    date_from = date_arg("from")
    date_to = date_arg("to")
    if date_from and date_to and date_from > date_to:
        raise ToolError("invalid_request", "'from' cannot be after 'to'.")

    entries = []
    for log in store.progress_logs:
        if str(log.get("student_id", "")).strip().upper() != sid:
            continue
        try:
            log_date = parse_date(log.get("date"), allow_dmy=True)
        except ValueError:
            # An unparseable date cannot be placed truthfully in a range.
            continue
        if date_from and log_date < date_from:
            continue
        if date_to and log_date > date_to:
            continue
        entries.append((log_date, log.get("log_id", ""), log))

    entries.sort(key=lambda row: (row[0], row[1]))
    return {
        "entries": [
            {
                "log_id": log["log_id"],
                "student_id": sid,
                "date": log_date.isoformat(),
                "text": log["text"],
            }
            for log_date, _, log in entries
        ]
    }
