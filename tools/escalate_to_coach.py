"""escalate_to_coach tool."""

from .common import ToolError, require_student_access
from store import format_datetime

NAME = "escalate_to_coach"

DESCRIPTION = (
    "Create a task for the student's assigned coach so they follow up. Use when the "
    "request needs a human coach: e.g. changing a mentor, a scheduling problem that "
    "cannot be resolved with reschedule_session, academic or wellbeing concerns, or a "
    "complaint. 'reason' is a short machine-friendly label such as 'mentor_change', "
    "'scheduling', 'academic', 'wellbeing', 'payment' or 'other'. 'summary' should be a "
    "clear, factual sentence or two the coach can act on. This records the task only "
    "(actions_log.jsonl); it does not message or notify anyone. Only works for a "
    "student the caller is allowed to access; the coach is taken from the student's "
    "record, do not pass one."
)

INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "student_id": {
            "type": "string",
            "description": "The student the request concerns, e.g. 'ST009'.",
        },
        "reason": {
            "type": "string",
            "description": "Short category label, e.g. 'mentor_change', 'scheduling', 'academic', 'wellbeing', 'payment', 'other'.",
        },
        "summary": {
            "type": "string",
            "description": "Short factual summary of what the coach needs to do, written for the coach.",
        },
    },
    "required": ["student_id", "reason", "summary"],
    "additionalProperties": False,
}

TOOL = {"name": NAME, "description": DESCRIPTION, "input_schema": INPUT_SCHEMA}


def run(store, caller, args):
    for key in ("student_id", "reason", "summary"):
        if key not in args:
            raise ToolError("invalid_request", f"{key} is required.")

    student = require_student_access(store, caller, args.get("student_id"))
    sid = student["student_id"].strip().upper()

    reason = args.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        raise ToolError("invalid_request", "reason must be a non-empty string.")
    summary = args.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        raise ToolError("invalid_request", "summary must be a non-empty string.")

    reason = reason.strip()
    summary = summary.strip()

    task_id = store.next_task_id()
    task = {
        "task_id": task_id,
        "student_id": sid,
        "coach_id": student["coach_id"],
        "reason": reason,
    }
    store.append_action(
        {
            "tool": NAME,
            "timestamp": format_datetime(store.now),
            "caller_id": caller.caller_id,
            "role": caller.role,
            "args": {"student_id": sid, "reason": reason, "summary": summary},
            "result": {"task": task},
        }
    )
    return {"task": task}
