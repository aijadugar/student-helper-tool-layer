"""get_roadmap tool."""

from .common import ToolError, require_student_access

NAME = "get_roadmap"

DESCRIPTION = (
    "Get a student's roadmap: their goals for the year, each broken into milestones "
    "with a status (done, in_progress, not_started) and a due_date. Only works for a "
    "student the caller is allowed to access. If no roadmap is on file for the student "
    "the tool returns not_found rather than guessing. Use the returned IDs and fields "
    "when answering questions like 'what's left on the roadmap?'."
)

INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "student_id": {
            "type": "string",
            "description": "The student's id, e.g. 'ST001'. Must be a student the caller can access.",
        }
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

    roadmap = store.roadmaps_by_student.get(sid)
    if roadmap is None:
        raise ToolError("not_found", f"No roadmap is on file for student {sid}.")

    goals = []
    for goal in roadmap.get("goals", []):
        milestones = [
            {
                "milestone_id": m["milestone_id"],
                "title": m["title"],
                "status": m["status"],
                "due_date": m["due_date"],
            }
            for m in goal.get("milestones", [])
        ]
        goals.append(
            {
                "goal_id": goal["goal_id"],
                "title": goal["title"],
                "milestones": milestones,
            }
        )

    return {
        "student_id": roadmap["student_id"],
        "updated_at": roadmap["updated_at"],
        "goals": goals,
    }
