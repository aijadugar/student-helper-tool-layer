"""Registry of tool definitions and dispatch for tool calls."""

from . import (
    escalate_to_coach,
    get_progress,
    get_roadmap,
    list_sessions,
    list_students,
    log_feedback,
    reschedule_session,
    search_faqs,
)
from .common import ToolError, resolve_caller

_MODULES = [
    list_students,
    get_roadmap,
    list_sessions,
    get_progress,
    search_faqs,
    reschedule_session,
    escalate_to_coach,
    log_feedback,
]

_TOOLS = {module.TOOL["name"]: module for module in _MODULES}


def tool_definitions():
    """Tool metadata for GET /tools, written for a model to read."""
    return [
        {
            "name": module.TOOL["name"],
            "description": module.TOOL["description"],
            "input_schema": module.TOOL["input_schema"],
            "parameters": module.TOOL["input_schema"],
        }
        for module in _MODULES
    ]


def call_tool(store, tool_name, caller_id, role, args):
    """Execute a tool for a caller.

    Returns the tool's data dict on success. Raises ToolError with a
    client-facing code/message on any refusal or bad input.
    """
    module = _TOOLS.get(tool_name)
    if module is None:
        raise ToolError("not_found", f"Unknown tool '{tool_name}'.")

    if args is None:
        args = {}
    if not isinstance(args, dict):
        raise ToolError("invalid_request", "args must be a JSON object.")

    with store.lock:
        caller = resolve_caller(store, caller_id, role)
        return module.run(store, caller, args)
