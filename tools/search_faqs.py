"""search_faqs tool."""

import re
from datetime import date

from .common import ToolError

NAME = "search_faqs"

DESCRIPTION = (
    "Search the Alcovia programme FAQs for entries that answer the caller's question. "
    "Pass the user's question or key terms as 'query'. Returns the most relevant FAQs "
    "first, each with faq_id, question, answer and updated_at. Where an older FAQ has "
    "been replaced by a newer entry for the same question, only the current answer is "
    "returned; internal-only staff FAQs are never returned. If nothing relevant is "
    "found, results is empty - do not invent an answer. Cite the updated_at date when "
    "the answer may have changed."
)

INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "query": {
            "type": "string",
            "description": "The question or keywords to search for, e.g. 'how long is a mentor session'.",
        }
    },
    "required": ["query"],
    "additionalProperties": False,
}

TOOL = {"name": NAME, "description": DESCRIPTION, "input_schema": INPUT_SCHEMA}

_STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "if", "then", "so", "of", "to", "in",
    "on", "at", "for", "with", "by", "from", "about", "as", "is", "are", "was",
    "were", "be", "been", "being", "am", "do", "does", "did", "have", "has",
    "had", "can", "could", "will", "would", "should", "shall", "may", "might",
    "must", "i", "me", "my", "we", "our", "you", "your", "they", "their", "it",
    "its", "this", "that", "these", "those", "there", "here", "what", "which",
    "who", "whom", "whose", "when", "where", "why", "how", "long", "much", "many",
    "get", "got", "get", "please", "tell", "know",
}

# "long" is meaningful for "how long is a mentor session"; keep it out of stopwords.
_STOPWORDS.discard("long")


def _tokens(text):
    words = re.findall(r"[a-z0-9]+", str(text).lower())
    out = []
    for w in words:
        if w in _STOPWORDS:
            continue
        if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.append(w)
    return out


def _norm_question(text):
    return " ".join(re.findall(r"[a-z0-9]+", str(text).lower()))


def _current_faqs(faqs):
    """Exclude internal-only entries and superseded duplicates.

    When two FAQs have the same question, keep only the most recently updated one.
    """
    latest = {}
    for faq in faqs:
        if str(faq.get("audience", "")).strip().lower() != "all":
            continue
        key = _norm_question(faq["question"])
        prev = latest.get(key)
        if prev is None:
            latest[key] = faq
        else:
            prev_date = prev.get("updated_at", "")
            cur_date = faq.get("updated_at", "")
            if cur_date > prev_date or (
                cur_date == prev_date and faq.get("faq_id", "") > prev.get("faq_id", "")
            ):
                latest[key] = faq
    return list(latest.values())


def _parse_iso_date(value):
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return date.min


def run(store, caller, args):
    if "query" not in args:
        raise ToolError("invalid_request", "query is required.")
    query = args.get("query")
    if not isinstance(query, str) or not query.strip():
        raise ToolError("invalid_request", "query must be a non-empty string.")

    q_norm = _norm_question(query)
    q_tokens = set(_tokens(query))
    if not q_tokens:
        return {"results": []}

    scored = []
    for faq in _current_faqs(store.faqs):
        question_tokens = set(_tokens(faq.get("question", "")))
        answer_tokens = set(_tokens(faq.get("answer", "")))
        category_tokens = set(_tokens(faq.get("category", "")))

        score = 0.0
        score += 2.0 * len(q_tokens & question_tokens)
        score += 1.0 * len(q_tokens & answer_tokens)
        score += 0.5 * len(q_tokens & category_tokens)

        faq_q_norm = _norm_question(faq.get("question", ""))
        if q_norm and faq_q_norm:
            if q_norm == faq_q_norm:
                score += 6.0
            elif q_norm in faq_q_norm or faq_q_norm in q_norm:
                score += 3.0

        if score <= 0:
            continue
        scored.append((score, _parse_iso_date(faq.get("updated_at")), faq))

    scored.sort(
        key=lambda row: (
            -row[0],
            -(row[1].toordinal() if row[1] != date.min else 0),
            row[2].get("faq_id", ""),
        )
    )

    # Keep only genuinely relevant hits: a weak single-word overlap with an
    # otherwise unrelated FAQ should not be presented as an answer.
    if scored:
        top_score = scored[0][0]
        min_score = max(2.0, top_score * 0.4)
        scored = [row for row in scored if row[0] >= min_score]

    results = [
        {
            "faq_id": faq["faq_id"],
            "question": faq["question"],
            "answer": faq["answer"],
            "updated_at": faq["updated_at"],
        }
        for _, _, faq in scored[:5]
    ]
    return {"results": results}
