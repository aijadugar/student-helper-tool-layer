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
| GET | `/tools` | Tool catalogue: name, description, JSON schema for arguments |
| POST | `/tools/<tool_name>` | Call a tool: `{"caller_id", "role", "args"}` |
| POST | `/reset` | Restore the original dataset and clear `actions_log.jsonl` |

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
- `reschedule_session` enforces the policy in the current FAQs: scheduled
  sessions only, at least 12 hours' notice, new time at least 12 hours ahead,
  max 3 reschedules per student per calendar month, and no sessions 30 Dec–3 Jan.
  Changes persist in memory and are visible to later `list_sessions` calls.
- Action tools append one JSON line per successful call to `actions_log.jsonl`.
