"""list_students tool."""

from .common import ToolError, public_student

NAME = "list_students"

DESCRIPTION = (
    "List the students the logged-in caller is allowed to act for. A teen gets only "
    "themselves; a parent gets only their linked children; a coach gets only the "
    "students assigned to them. Optionally filter by name (case-insensitive, partial "
    "match on the student's name). Use this first to resolve which student a question "
    "is about; never guess a student_id. Returns student_id, name, grade, coach_id and "
    "status."
)

INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "name": {
            "type": "string",
            "description": (
                "Optional name or partial name to filter by, e.g. 'Tara' or 'aarav'. "
                "Matching is case-insensitive and ignores leading/trailing spaces."
            ),
        }
    },
    "required": [],
    "additionalProperties": False,
}

TOOL = {"name": NAME, "description": DESCRIPTION, "input_schema": INPUT_SCHEMA}

_STOPWORDS = {"the", "a", "an"}


def _norm_name(text):
    # Collapse whitespace and casefold so messy stored names such as
    # " aarav khanna" still match "Aarav Khanna".
    return " ".join(text.strip().split()).casefold()


def run(store, caller, args):
    name_filter = args.get("name")
    if name_filter is not None:
        if not isinstance(name_filter, str):
            raise ToolError("invalid_request", "name must be a string.")
        query = _norm_name(name_filter)
        if query in _STOPWORDS:
            query = ""
    else:
        query = ""

    results = []
    for student in store.students:
        sid = student["student_id"].strip().upper()
        if sid not in caller.allowed_student_ids:
            continue
        if query and query not in _norm_name(student["name"]):
            continue
        results.append(public_student(student))

    results.sort(key=lambda s: s["student_id"])
    return {"students": results}
