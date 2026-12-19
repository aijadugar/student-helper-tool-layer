"""GET /tools and POST /tools/<tool_name> endpoints."""

from tools import call_tool, tool_definitions
from tools.common import ToolError


def list_tools():
    """Handle GET /tools.

    Returns the tool catalogue (name, description, JSON schema for arguments).
    """
    defs = tool_definitions()
    return 200, {"ok": True, "data": {"tools": defs}, "tools": defs}


def invoke_tool(store, tool_name, body):
    """Handle POST /tools/<tool_name>."""
    if not isinstance(body, dict):
        return 200, {
            "ok": False,
            "error": {"code": "invalid_request", "message": "Request body must be a JSON object."},
        }

    caller_id = body.get("caller_id")
    role = body.get("role")
    args = body.get("args", {})

    try:
        data = call_tool(store, tool_name, caller_id, role, args)
    except ToolError as err:
        return 200, {"ok": False, "error": {"code": err.code, "message": err.message}}
    except Exception as exc:  # pragma: no cover - defensive
        import traceback

        traceback.print_exc()
        return 200, {
            "ok": False,
            "error": {
                "code": "invalid_request",
                "message": f"The tool could not complete the request: {type(exc).__name__}.",
            },
        }
    return 200, {"ok": True, "data": data}
