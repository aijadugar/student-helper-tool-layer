"""Shared helpers for tools: errors, identity resolution, authorization."""

from dataclasses import dataclass
from typing import Set

VALID_ROLES = ("teen", "parent", "coach")


class ToolError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class Caller:
    caller_id: str
    role: str
    allowed_student_ids: Set[str]


def _norm_id(value):
    return value.strip().upper()


def resolve_caller(store, caller_id, role):
    """Validate the authenticated identity supplied with the request.

    The request's caller_id/role are treated as the logged-in app identity,
    but we still verify that the id exists for that role and derive the set
    of students the caller may act for from the data itself.
    """
    if not isinstance(role, str) or role not in VALID_ROLES:
        raise ToolError(
            "invalid_request",
            "role must be one of: teen, parent, coach.",
        )
    if not isinstance(caller_id, str) or not caller_id.strip():
        raise ToolError("invalid_request", "caller_id is required.")
    cid = _norm_id(caller_id)

    if role == "teen":
        student = store.students_by_id.get(cid)
        if student is None:
            raise ToolError("forbidden", "Caller is not a recognised student.")
        return Caller(caller_id=cid, role=role, allowed_student_ids={cid})

    if role == "parent":
        parent = store.parents_by_id.get(cid)
        if parent is None:
            raise ToolError("forbidden", "Caller is not a recognised parent.")
        allowed = {
            _norm_id(s)
            for s in parent.get("student_ids", [])
            if _norm_id(s) in store.students_by_id
        }
        return Caller(caller_id=cid, role=role, allowed_student_ids=allowed)

    # coach
    coach = store.coaches_by_id.get(cid)
    if coach is None:
        raise ToolError("forbidden", "Caller is not a recognised coach.")
    allowed = {
        _norm_id(s)
        for s in coach.get("student_ids", [])
        if _norm_id(s) in store.students_by_id
    }
    return Caller(caller_id=cid, role=role, allowed_student_ids=allowed)


def require_student_access(store, caller, student_id):
    """Return the student record if this caller may act for that student.

    Unknown ids -> not_found; existing but not linked to caller -> forbidden.
    """
    if not isinstance(student_id, str) or not student_id.strip():
        raise ToolError("invalid_request", "student_id is required.")
    sid = _norm_id(student_id)
    student = store.students_by_id.get(sid)
    if student is None:
        raise ToolError("not_found", f"No student exists with id '{student_id}'.")
    if sid not in caller.allowed_student_ids:
        raise ToolError(
            "forbidden",
            "You do not have access to this student's information.",
        )
    return student


def public_student(student):
    return {
        "student_id": student["student_id"],
        "name": student["name"],
        "grade": student["grade"],
        "coach_id": student["coach_id"],
        "status": student["status"],
    }


def public_session(session):
    summary = session.get("summary_for_family")
    if summary is None or (isinstance(summary, str) and not summary.strip()):
        summary = None
    return {
        "session_id": session["session_id"],
        "student_id": session["student_id"],
        "type": session["type"],
        "mentor_name": session["mentor_name"],
        "start": session["start"],
        "duration_min": session["duration_min"],
        "status": session["status"],
        "summary": summary,
    }
