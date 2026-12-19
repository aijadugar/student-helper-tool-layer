# Alcovia assistant tool layer

HTTP service exposing the eight assistant tools. Pure Python standard library.

## Run

```bash
python server.py                 # http://127.0.0.1:8000
PORT=9000 python server.py       # custom port
```

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/tools` | Tool catalogue: plain JSON array of `{name, description, input_schema}` |
| POST | `/tools/<tool_name>` | Call a tool: `{"caller_id", "role", "args"}` |
| POST | `/reset` | Restore the original dataset and clear `actions_log.jsonl` |

## Calling a tool

Every tool is called with `POST /tools/<tool_name>` and a JSON body:

```json
{
  "caller_id": "P001",
  "role": "parent",
  "args": {}
}
```

Responses are always one of:

```json
{ "ok": true, "data": { ... } }
```

```json
{ "ok": false, "error": { "code": "forbidden", "message": "..." } }
```

`error.code` is one of `forbidden`, `not_found`, `invalid_request`, `needs_clarification`.

### Roles and access

- `teen` — `caller_id` is their own student ID (e.g. `ST001`); can access only themselves.
- `parent` — `caller_id` is a parent ID (e.g. `P001`); can access linked children only.
- `coach` — `caller_id` is a coach ID (e.g. `C01`); can access assigned students only.

### Tool examples

**`list_students`** — optional `name`
```json
POST /tools/list_students
{"caller_id": "P004", "role": "parent", "args": {}}
```
Optional filter: `"args": {"name": "Aarav"}`

**`get_roadmap`** — `student_id` required
```json
POST /tools/get_roadmap
{"caller_id": "ST001", "role": "teen", "args": {"student_id": "ST001"}}
```

**`list_sessions`** — `student_id` required; `status` optional (`upcoming` or `past`)
```json
POST /tools/list_sessions
{"caller_id": "ST001", "role": "teen", "args": {"student_id": "ST001", "status": "upcoming"}}
```

**`get_progress`** — `student_id` required; `from`/`to` optional (`YYYY-MM-DD`, inclusive)
```json
POST /tools/get_progress
{"caller_id": "P012", "role": "parent", "args": {"student_id": "ST012", "from": "2026-11-01", "to": "2026-12-21"}}
```

**`search_faqs`** — `query` required
```json
POST /tools/search_faqs
{"caller_id": "ST004", "role": "teen", "args": {"query": "how long is a mentor session"}}
```

**`reschedule_session`** — `session_id` and `new_datetime` required
```json
POST /tools/reschedule_session
{"caller_id": "P014", "role": "parent", "args": {"session_id": "S005", "new_datetime": "2026-12-28T17:30:00+05:30"}}
```
Enforces: scheduled sessions only, ≥12 hours' notice, new time ≥12 hours ahead, max 3 reschedules per student per calendar month, no sessions 30 Dec–3 Jan.

**`escalate_to_coach`** — `student_id`, `reason`, `summary` required
```json
POST /tools/escalate_to_coach
{"caller_id": "P009", "role": "parent", "args": {"student_id": "ST009", "reason": "mentor_change", "summary": "Parent asked to change mentor due to football practice; prefers weekday evenings after 6 PM."}}
```

**`log_feedback`** — `student_id` and `text` required
```json
POST /tools/log_feedback
{"caller_id": "ST010", "role": "teen", "args": {"student_id": "ST010", "text": "The last workshop was too fast."}}
```

`data/sample_calls.json` contains one working example per tool with the exact expected response.

## Layout

- [store.py](store.py) — data loading, `now` from `data/meta.json`, reset, action log, date parsing
- [tools/](tools/) — one module per tool plus shared identity/authorization helpers
- [endpoints/](endpoints/) — `/tools` and `/reset` handlers
- [server.py](server.py) — HTTP server wiring

## Behaviour notes

- Every call validates `caller_id`/`role` against the dataset; access is limited to
  self (teen), linked children (parent), or assigned students (coach). Other
  students' records return `forbidden`; unknown ids return `not_found`.
- `list_sessions` never exposes `internal_note`; only `summary_for_family` is
  returned as `summary`. Upcoming/past is decided by comparing start instants
  (timezone-aware) with `now`; duplicate session rows are de-duplicated.
- `get_progress` parses both `YYYY-MM-DD` and `DD/MM/YYYY` log dates, normalises
  them to ISO dates, and sorts chronologically.
- `search_faqs` hides internal-audience FAQs, returns only the newest entry when
  a question has been superseded, and returns no results rather than guessing.
- `reschedule_session` changes persist in memory and are visible to later
  `list_sessions` calls.
- Action tools append one JSON line per successful call to `actions_log.jsonl`.
