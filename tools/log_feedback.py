"""log_feedback tool."""

from .common import ToolError, require_student_access
from store import format_datetime

NAME = "log_feedback"

DESCRIPTION = (
    "Record feedback or a complaint from a teen or parent about the programme, a "
    "session, a mentor or a workshop. Pass the student it relates to and the user's "
    "feedback text (keep their meaning and important details; do not add facts they "
    "did not say). This stores the feedback only (actions_log.jsonl); it does not "
    "message anyone and does not resolve the issue - use escalate_to_coach as well if "
    "the user wants a coach to act on it. Only works for a student the caller is "
    "allowed to access."
)

INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "student_id": {
            "type": "string",
            "description": "The student the feedback relates to, e.g. 'ST010'.",
        },
        "text": {
            "type": "string",
            "description": "The feedback or complaint text as reported by the user.",
        },
    },
    "required": ["student_id", "text"],
    "additionalProperties": False,
}

TOOL = {"name": NAME, "description": DESCRIPTION, "input_schema": INPUT_SCHEMA}


def run(store, caller, args):
    for key in ("student_id", "text"):
        if key not in args:
            raise ToolError("invalid_request", f"{key} is required.")
    student = require_student_access(store, caller, args.get("student_id"))
    sid = student["student_id"].strip().upper()

    text = args.get("text")
    if not isinstance(text, str) or not text.strip():
        raise ToolError("invalid_request", "text must be a non-empty string.")
    text = text.strip()

    feedback_id = store.next_feedback_id()
    feedback = {"feedback_id": feedback_id, "student_id": sid}
    store.append_action(
        {
            "tool": NAME,
            "timestamp": format_datetime(store.now),
            "caller_id": caller.caller_id,
            "role": caller.role,
            "args": {"student_id": sid, "text": text},
            "result": {"feedback": feedback},
        }
    )
    return {"feedback": feedback}
