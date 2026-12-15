"""Stage 2: have Gemini turn archived messages into structured OA questions."""

import argparse
import base64
import http.client
import inspect
import json
import re
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import date, datetime

from oa import leetcode, sites as practice_sites
from oa.common import (ARCHIVE, BATCH_SIZE, COLLEGE_ALIASES, COMPANY_ALIASES, GEMINI_REQUEST_GAP,
                       LOGS, MODELS, PROMPTS, QUESTIONS, ROOT, STATE, TOPIC_GROUPS, TOPICS,
                       append_jsonl, canonical, load_gemini_key, load_groups, log, notify,
                       read_jsonl, short_error, skip_group)
from oa.store import Archive, attachment_relpath, load_state, save_state

REV = 2  # rows sorted or enriched with the v2 topic list and LeetCode matching
ENRICH_BATCH = 30  # questions per Gemini call when re-tagging existing questions
GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"
INLINE_LIMIT = 10_000_000  # switch attachments to Gemini Files API above 10 MB per request
GEMINI_MEDIA_MIMES = {"image/png", "image/jpeg", "image/webp", "image/gif", "application/pdf"}
GEMINI_TEXT_MIMES = {"text/plain", "text/csv", "text/markdown"}

LEETCODE_SCHEMA = {"anyOf": [
    {"type": "null"},
    {"type": "object", "properties": {"number": {"type": "integer"}, "title": {"type": "string"}},
     "required": ["number", "title"], "additionalProperties": False}]}

SORT_SCHEMA = {
    "type": "object",
    "properties": {"shares": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "company": {"type": "string"},
            "college": {"type": "string"},
            "date": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"},
            "role": {"enum": ["intern", "fte", "unknown"]},
            "position": {"type": "string"},
            "round": {"enum": ["oa", "interview", "other"]},
            "source_ids": {"type": "array", "items": {"type": "integer"}, "minItems": 1},
            "questions": {"type": "array", "minItems": 1, "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "text": {"type": "string"},
                    "topics": {"type": "array", "items": {"enum": TOPICS},
                               "minItems": 1, "maxItems": 3},
                    "leetcode": LEETCODE_SCHEMA,
                },
                "required": ["title", "text", "topics", "leetcode"], "additionalProperties": False}},
        },
        "required": ["company", "college", "date", "role", "position", "round", "source_ids",
                     "questions"],
        "additionalProperties": False}}},
    "required": ["shares"], "additionalProperties": False,
}

# Company names from OAHelper's per-company group catalog, so batches agree on spelling.
GROUP_COMPANIES = [
    "Accenture", "Adobe", "Amazon", "Apple", "Blinkit", "BPCL", "BridgeHorn", "Calix",
    "Capgemini", "Cashfree", "Chargebee", "Cisco", "Cognizant", "Cohesity", "Deloitte",
    "ENTNT", "Eternal", "Futures First", "Google", "Gullak Money", "HP", "HSBC", "Humming Wave",
    "IBM", "ICICI", "IndusInd Bank", "InMobi", "Infosys", "Ivy Homes", "Juspay", "Kickdrum",
    "Kratikal", "L.E.K. Consulting", "Microsoft", "Morgan Stanley", "Myntra", "Nvidia", "Paytm",
    "Porter", "Quince", "Reliance", "Renesas Electronics", "Rystad Energy", "Silicon Labs",
    "Squarepoint", "TCS", "Teradata", "Thorogood", "Tredence", "TresVista", "Triology",
    "Virtusa", "Visa", "Zomato", "Zscaler",
]


class LLMError(Exception):
    pass


class UsageLimit(LLMError):
    pass


def format_message(rec):
    lines = [f"[{rec['id']}] {rec['sent_at'][:10]} {rec['author_tag'] or '?'}"]
    if rec["reply_to"]:
        r = rec["reply_to"]
        lines.append(f'  reply to [{r["id"]}] ({r["author_tag"] or "?"}): "{r["text"][:300]}"')
    if rec["attachment"]:
        lines.append(f"  attachment: {attachment_relpath(rec)} ({rec['attachment']['mime']})")
    if rec["text"]:
        lines.append("  " + rec["text"].replace("\n", "\n  "))
    return "\n".join(lines)


def group_context(slug, groups):
    """One line telling the model where these messages were posted."""
    g = groups.get(slug)
    if not g:
        return "These messages come from an OAHelper placement group chat."
    name, place = g.get("name") or slug, g.get("company") or ""
    if g.get("role") == "Campus":
        return (f'These messages come from "{name}", the placement group of {place}: an OA discussed '
                f"here was most likely held at {place}, unless a message says otherwise.")
    if g.get("role") == "OA preparation":
        return (f'These messages come from "{name}", the group for {place} OAs: the company is '
                f"{place} unless a message says otherwise.")
    return f'These messages come from the OAHelper group "{name}".'


def group_rank(slug, groups):
    """Order to sort groups in, so a run stopped by the usage limit has done the most useful
    ones: company OA groups, the user's campus, the placement/intern batches, other campuses."""
    role = (groups.get(slug) or {}).get("role")
    if slug.startswith("campus-iit-kharagpur"):
        return 1
    return {"OA preparation": 0, None: 2, "Internship": 3, "Campus": 4}.get(role, 5)


def build_batch_prompt(batch, companies, groups=None):
    template = (PROMPTS / "sort.md").read_text()
    parts, current = [], None
    for r in batch:
        if r["group"] != current:
            current = r["group"]
            parts.append(f"── Posted in: {group_context(current, groups or {})} ──")
        parts.append(format_message(r))
    return template.format(
        companies=", ".join(companies) or "(none yet)",
        topics=", ".join(TOPICS),
        messages="\n\n".join(parts),
    )


# Populated on rate-limit stops so schedule_resume knows when resume.sh should retry.
RATE_LIMIT = {"resets_at": None}
_LAST_CALL = [0.0]


def _upload_gemini_file(path, mime, key, urlopen):
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/upload/v1beta/files",
        data=path.read_bytes(),
        headers={
            "x-goog-api-key": key,
            "X-Goog-Upload-Protocol": "raw",
            "X-Goog-Upload-Command": "upload, finalize",
            "Content-Type": mime,
            "X-Goog-Upload-Header-Content-Length": str(path.stat().st_size),
            "X-Goog-Upload-Header-Content-Type": mime,
        },
        method="POST",
    )
    with urlopen(req, timeout=120) as resp:
        meta = json.loads(resp.read().decode())
    return meta["file"]["uri"]


def _build_parts(prompt, files, key, urlopen):
    parts = [{"text": prompt}]
    inline_bytes = 0
    for label, path, mime in files or ():
        if not path.exists():
            continue
        if mime in GEMINI_TEXT_MIMES or path.suffix.lower() in {".csv", ".txt", ".md"}:
            text = path.read_text(errors="replace")[:50_000]
            parts.append({"text": f"Attachment {label}:\n{text}"})
        elif mime in GEMINI_MEDIA_MIMES:
            size = path.stat().st_size
            parts.append({"text": f"Attachment {label}:"})
            if inline_bytes + size <= INLINE_LIMIT:
                inline_bytes += size
                b64 = base64.b64encode(path.read_bytes()).decode("ascii")
                parts.append({"inlineData": {"mimeType": mime, "data": b64}})
            else:
                uri = _upload_gemini_file(path, mime, key, urlopen)
                parts.append({"fileData": {"mimeType": mime, "fileUri": uri}})
        else:
            parts.append({"text": f"Attachment {label} ({mime}): binary file not readable inline."})
    return parts


def _parse_rate_limit(body_text):
    """Return (message, is_daily, retry_seconds) from a Gemini 429 JSON error body."""
    msg, is_daily, delay = body_text[:400], False, None
    try:
        err = json.loads(body_text).get("error", {})
        msg = err.get("message") or msg
        for d in err.get("details") or []:
            dtype = d.get("@type", "")
            if "RetryInfo" in dtype and d.get("retryDelay"):
                m = re.match(r"([\d.]+)s", str(d["retryDelay"]))
                if m:
                    delay = float(m.group(1))
            if "QuotaFailure" in dtype:
                for v in d.get("violations") or []:
                    if re.search(r"day|daily", str(v.get("quotaId", "")) + str(v.get("quotaMetric", "")), re.I):
                        is_daily = True
    except ValueError:
        pass
    if re.search(r"per day|daily", msg, re.I):
        is_daily = True
    return msg[:400], is_daily, delay


def _extract_json(resp_data):
    candidates = resp_data.get("candidates") or []
    if not candidates:
        block = (resp_data.get("promptFeedback") or {}).get("blockReason")
        raise LLMError(f"empty Gemini response (blockReason={block})")
    parts = (candidates[0].get("content") or {}).get("parts") or []
    raw = "".join(p.get("text", "") for p in parts).strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.S).strip()
    try:
        return json.loads(raw)
    except ValueError as e:
        raise LLMError(f"invalid JSON from Gemini: {e}: {raw[:200]}") from e


def run_gemini(prompt, schema, model=None, files=None, urlopen=None, sleep=time.sleep):
    key = load_gemini_key()
    if not key:
        raise LLMError("missing GEMINI_API_KEY (set env var or Keychain 'oa-tracker-gemini')")
    model = model or MODELS["sort"]
    urlopen = urlopen or urllib.request.urlopen
    parts = _build_parts(prompt, files, key, urlopen)
    url = f"{GEMINI_BASE}/models/{model}:generateContent"
    payload = json.dumps({
        "contents": [{"parts": parts}],
        "generationConfig": {"responseMimeType": "application/json", "responseJsonSchema": schema},
    }).encode("utf-8")

    for attempt in range(1, 4):
        elapsed = time.monotonic() - _LAST_CALL[0]
        if _LAST_CALL[0] and elapsed < GEMINI_REQUEST_GAP:
            sleep(GEMINI_REQUEST_GAP - elapsed)
        req = urllib.request.Request(
            url, data=payload,
            headers={"Content-Type": "application/json", "x-goog-api-key": key},
            method="POST",
        )
        try:
            _LAST_CALL[0] = time.monotonic()
            with urlopen(req, timeout=180) as resp:
                return _extract_json(json.loads(resp.read().decode("utf-8")))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            if e.code == 429:
                msg, is_daily, delay = _parse_rate_limit(body)
                if not is_daily and attempt < 3:
                    wait = min((delay or 15.0) + 2.0, 65.0)
                    log(f"Gemini rate limit (attempt {attempt}), retrying in {wait:.0f}s")
                    sleep(wait)
                    _LAST_CALL[0] = 0.0
                    continue
                RATE_LIMIT["resets_at"] = int(time.time()) + (3600 if is_daily else max(int(delay or 0) + 60, 300))
                raise UsageLimit(msg) from e
            if e.code in (500, 502, 503, 504) and attempt < 3:
                sleep(5 * attempt)
                continue
            raise LLMError(f"Gemini HTTP {e.code}: {body[:300]}") from e
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError) as e:
            if attempt < 3:
                sleep(5 * attempt)
                continue
            raise LLMError(f"Gemini network error: {e}") from e
    raise LLMError("Gemini call failed after retries")


def to_questions(shares, batch_ids, problems=None):
    rows, seq = [], Counter()
    for s in shares:
        if not s["company"].strip() or not s["college"].strip():
            raise ValueError(f"empty company/college: {s}")
        date.fromisoformat(s["date"])
        if s["role"] not in ("intern", "fte", "unknown"):
            raise ValueError(f"bad role {s['role']!r}")
        if not s["source_ids"] or not set(s["source_ids"]) <= batch_ids:
            raise ValueError(f"source_ids {s['source_ids']} not in batch")
        base = min(s["source_ids"])
        for q in s["questions"]:
            if not q["topics"] or len(q["topics"]) > 3 or not set(q["topics"]) <= set(TOPICS):
                raise ValueError(f"bad topics {q['topics']}")
            seq[base] += 1
            rows.append({"qid": f"{base}-{seq[base]}",
                         "company": canonical(s["company"], COMPANY_ALIASES),
                         "college": canonical(s["college"], COLLEGE_ALIASES),
                         "date": s["date"], "role": s["role"],
                         "position": (s.get("position") or "").strip(),
                         "round": s.get("round") or "oa",
                         "title": q["title"].strip(), "text": q["text"].strip(),
                         "topics": q["topics"], "source_ids": sorted(s["source_ids"]),
                         "leetcode": problems.match(q.get("leetcode")) if problems else None,
                         "rev": REV, "md": True, "deduped": False, "duplicate_of": None})
    return rows


def is_sortable(rec):
    return not rec["deleted"] and bool(rec["text"].strip() or rec["attachment"])


def known_companies(rows):
    seen = set(GROUP_COMPANIES)
    seen.update(r["company"] for r in rows)
    return sorted(seen)


def _call_runner(runner, prompt, schema, files=()):
    if files and "files" in inspect.signature(runner).parameters:
        return runner(prompt, schema, files=files)
    return runner(prompt, schema)


def sort_pending(archive, state, runner=None, batch_size=BATCH_SIZE, limit=None,
                 save=lambda: None, questions_path=QUESTIONS, problems=None):
    runner = runner or (lambda prompt, schema, files=(): run_gemini(
        prompt, schema, model=MODELS["sort"], files=files))
    done = set(state["sorted_ids"])
    pending = [r for r in archive.all() if r["id"] not in done]
    if limit is not None:
        pending = pending[:limit]
    skip = [r["id"] for r in pending if not is_sortable(r)]
    state["sorted_ids"] += skip
    save()
    groups = load_groups()
    # internship groups' messages are left unsorted (not marked done), so this can be undone
    todo = sorted((r for r in pending if is_sortable(r)
                   and not skip_group(r["group"], groups.get(r["group"], {}).get("role"))),
                  key=lambda r: (group_rank(r["group"], groups), r["group"], r["id"]))
    batches = [todo[i:i + batch_size] for i in range(0, len(todo), batch_size)]
    existing = read_jsonl(questions_path)
    new_rows = []
    for batch in batches:
        ids = {r["id"] for r in batch}
        prompt = build_batch_prompt(batch, known_companies(existing + new_rows), groups)
        files = [(f"for [{r['id']}] ({rel})", ROOT / rel, r["attachment"]["mime"])
                 for r in batch if (rel := attachment_relpath(r)) and r.get("attachment")]
        rows = None
        for attempt in (1, 2):
            try:
                rows = to_questions(_call_runner(runner, prompt, SORT_SCHEMA, files)["shares"], ids, problems)
                break
            except UsageLimit:
                raise
            except (LLMError, ValueError, KeyError, TypeError) as e:
                log(f"batch {min(ids)}-{max(ids)} attempt {attempt} failed: {short_error(e)}")
        if rows is None:
            append_jsonl(LOGS / "failed_batches.jsonl", [{"ids": sorted(ids)}])
            continue
        append_jsonl(questions_path, rows)
        state["sorted_ids"] += sorted(ids)
        save()
        new_rows += rows
        log(f"batch {min(ids)}-{max(ids)}: {len(rows)} questions")
    return new_rows


DEDUPE_SCHEMA = {
    "type": "object",
    "properties": {"matches": {"type": "array", "items": {
        "type": "object",
        "properties": {"qid": {"type": "string"},
                       "duplicate_of": {"type": ["string", "null"]}},
        "required": ["qid", "duplicate_of"], "additionalProperties": False}}},
    "required": ["matches"], "additionalProperties": False,
}


def _brief(r):
    return f"- {r['qid']}: {r['title']} :: {r['text'][:400]}"


def normalize_rows(rows):
    for r in rows:
        r["company"] = canonical(r["company"], COMPANY_ALIASES)
        r["college"] = canonical(r["college"], COLLEGE_ALIASES)
    return rows


def dedupe(new_rows, all_rows, runner=run_gemini, failed=None):
    new_ids = {r["qid"] for r in new_rows}
    order = {r["qid"]: i for i, r in enumerate(all_rows)}  # only point at earlier rows: no cycles
    dupes = {}
    for company in sorted({r["company"] for r in new_rows}):
        same = [r for r in all_rows if r["company"].lower() == company.lower()]
        existing = [r for r in same if r["qid"] not in new_ids and not r["duplicate_of"]]
        new = [r for r in same if r["qid"] in new_ids]
        if not existing and len(new) < 2:
            continue
        prompt = (PROMPTS / "dedupe.md").read_text().format(
            company=company, existing="\n".join(map(_brief, existing)) or "(none)",
            new="\n".join(map(_brief, new)))
        try:
            matches = runner(prompt, DEDUPE_SCHEMA)["matches"]
        except UsageLimit:
            raise
        except (LLMError, KeyError, TypeError) as e:
            log(f"dedupe {company} failed: {short_error(e)}")
            if failed is not None:
                failed.append(company)
            continue
        valid = {r["qid"] for r in same}
        for m in matches:
            if (m["qid"] in new_ids and m["duplicate_of"] in valid
                    and order[m["duplicate_of"]] < order[m["qid"]]):
                dupes[m["qid"]] = m["duplicate_of"]
    return dupes


def dedupe_pending(path=QUESTIONS, runner=None, chunk=60):
    """Check rows not yet checked for reposts (deduped is False), company by company in chunks.
    Saves progress when stopped by the usage limit; rows whose check failed stay unchecked."""
    runner = runner or (lambda prompt, schema: run_gemini(prompt, schema, model=MODELS["dedupe"]))
    rows = read_jsonl(path)
    pending = [r for r in rows if r.get("deduped") is False]
    matches, checked = {}, 0
    try:
        for company in sorted({r["company"] for r in pending}):
            mine = [r for r in pending if r["company"] == company]
            for i in range(0, len(mine), chunk):
                part, failed = mine[i:i + chunk], []
                matches.update(dedupe(part, rows, runner, failed))
                if failed:
                    continue
                for r in part:
                    r["deduped"] = True
                checked += len(part)
    finally:
        write_rows(path, rows)
        apply_duplicates(path, matches)
    return checked


def write_rows(path, rows):
    tmp = path.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    tmp.replace(path)


def apply_duplicates(path, dupes):
    rows = read_jsonl(path)
    parent = {r["qid"]: r["duplicate_of"] for r in rows}
    parent.update(dupes)

    def root(qid):  # follow repost -> original chains
        seen = {qid}
        while parent.get(qid) and parent[qid] not in seen:
            qid = parent[qid]
            seen.add(qid)
        return qid

    for r in rows:
        r["duplicate_of"] = root(r["qid"]) if parent.get(r["qid"]) else None
    write_rows(path, rows)


ENRICH_SCHEMA = {
    "type": "object",
    "properties": {"items": {"type": "array", "items": {
        "type": "object",
        "properties": {"qid": {"type": "string"},
                       "topics": {"type": "array", "items": {"enum": TOPICS},
                                  "minItems": 1, "maxItems": 3},
                       "leetcode": LEETCODE_SCHEMA},
        "required": ["qid", "topics", "leetcode"], "additionalProperties": False}}},
    "required": ["items"], "additionalProperties": False,
}


def build_enrich_prompt(rows):
    qs = "\n\n".join(f"[{r['qid']}] {r['company']}: {r['title']}\n{r['text'][:1500]}" for r in rows)
    return (PROMPTS / "enrich.md").read_text().format(topics=", ".join(TOPICS), questions=qs)


def enrich(path=QUESTIONS, runner=None, problems=None, batch_size=ENRICH_BATCH, limit=None):
    """Re-tag existing questions with the current topic list and LeetCode matches. Saves after
    every batch and skips rows already done, so it can stop (usage limit) and resume."""
    runner = runner or (lambda prompt, schema: run_gemini(prompt, schema, model=MODELS["enrich"]))
    rows = normalize_rows(read_jsonl(path))  # also applies newer name aliases
    todo = [r for r in rows if not r["duplicate_of"] and r.get("rev", 1) < REV]
    if limit is not None:
        todo = todo[:limit]
    by_qid = {r["qid"]: r for r in rows}
    done = 0
    for i in range(0, len(todo), batch_size):
        batch = todo[i:i + batch_size]
        ids = {r["qid"] for r in batch}
        try:
            items = runner(build_enrich_prompt(batch), ENRICH_SCHEMA)["items"]
        except UsageLimit:
            raise
        except (LLMError, KeyError, TypeError) as e:
            log(f"enrich batch {i // batch_size + 1} failed: {short_error(e)}")
            continue
        for it in items:
            r = by_qid.get(it.get("qid"))
            topics = it.get("topics") or []
            if it.get("qid") not in ids or not topics or len(topics) > 3 or not set(topics) <= set(TOPICS):
                continue
            r["topics"] = topics
            r["leetcode"] = problems.match(it.get("leetcode")) if problems else None
            r["rev"] = REV
            done += 1
        write_rows(path, rows)
        log(f"enrich batch {i // batch_size + 1}: {done}/{len(todo)} questions re-tagged")
    return done


NEAREST_BATCH = 25  # questions per Gemini call when finding practice problems
CODING = set(TOPIC_GROUPS["DSA"]) | {"SQL"}  # topics whose questions get a practice problem

NEAREST_SCHEMA = {
    "type": "object",
    "properties": {"items": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "qid": {"type": "string"},
            "problem": {"anyOf": [{"type": "null"}, {
                "type": "object",
                "properties": {"site": {"enum": practice_sites.SITES}, "id": {"type": "string"},
                               "title": {"type": "string"}, "how": {"enum": ["same", "variant", "idea"]},
                               "why": {"type": "string"}},
                "required": ["site", "id", "title", "how", "why"], "additionalProperties": False}]}},
        "required": ["qid", "problem"], "additionalProperties": False}}},
    "required": ["items"], "additionalProperties": False,
}


def build_nearest_prompt(rows):
    qs = "\n\n".join(f"[{r['qid']}] {r['company']}: {r['title']}\n{r['text'][:1500]}" for r in rows)
    return (PROMPTS / "nearest.md").read_text().format(sites=", ".join(practice_sites.SITES), questions=qs)


def nearest_pending(path=QUESTIONS, runner=None, sites=None, batch_size=NEAREST_BATCH, limit=None):
    """Give each coding question without a LeetCode match the nearest problem on a practice site.
    A row gets "nearest": the problem (checked on the site), or None when there is none, so each
    question is asked about once. Saves after every batch, so a usage-limit stop resumes here."""
    runner = runner or (lambda prompt, schema: run_gemini(prompt, schema, model=MODELS["nearest"]))
    rows = read_jsonl(path)
    todo = [r for r in rows if "nearest" not in r and not r["duplicate_of"] and r["role"] != "intern"
            and not r.get("leetcode") and set(r["topics"]) & CODING]
    if limit is not None:
        todo = todo[:limit]
    if not todo:
        return 0
    sites = sites or practice_sites.load()
    found = 0
    for i in range(0, len(todo), batch_size):
        batch = todo[i:i + batch_size]
        try:
            items = runner(build_nearest_prompt(batch), NEAREST_SCHEMA)["items"]
        except UsageLimit:
            raise
        except (LLMError, KeyError, TypeError) as e:
            log(f"nearest batch {i // batch_size + 1} failed: {short_error(e)}")
            continue
        picks = {it.get("qid"): it.get("problem") for it in items}
        for r in batch:
            pick = picks.get(r["qid"])
            try:
                p = sites.check(pick) if pick else None
            except practice_sites.Unreachable as e:  # asked again next run
                log(f"nearest {r['qid']}: {short_error(e)}")
                continue
            r["nearest"] = dict(p, how=pick["how"], why=pick["why"].strip()[:100]) if p else None
            found += bool(p)
        write_rows(path, rows)
        log(f"nearest batch {i // batch_size + 1}: {min(i + batch_size, len(todo))}/{len(todo)} "
            f"questions checked, {found} with a practice problem")
    return found


def schedule_resume(stopped):
    """After a rate-limit stop, ask resume.sh to rerun once the quota window resets."""
    marker = LOGS / "resume_at"
    if not stopped:
        marker.unlink(missing_ok=True)
    elif RATE_LIMIT["resets_at"]:
        at = int(RATE_LIMIT["resets_at"]) + 300
        LOGS.mkdir(parents=True, exist_ok=True)
        marker.write_text(str(at))
        log(f"will resume after the limit resets, at {datetime.fromtimestamp(at):%H:%M}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="only sort the first N pending messages")
    ap.add_argument("--dedupe-all", action="store_true",
                    help="one-off: normalise names and re-check every question for reposts")
    ap.add_argument("--enrich", action="store_true",
                    help="re-tag existing questions with the current topics and LeetCode matches")
    ap.add_argument("--nearest", action="store_true",
                    help="only find practice problems for questions that have none yet")
    args = ap.parse_args(argv)
    if args.nearest:
        try:
            n = nearest_pending(limit=args.limit)
            log(f"nearest: {n} questions got a practice problem")
        except UsageLimit as e:
            log(f"nearest stopped early (usage limit); run it again later: {e}")
        return 0
    if args.enrich:
        try:
            n = enrich(problems=leetcode.load(), limit=args.limit)
            log(f"enrich: {n} questions re-tagged")
        except UsageLimit as e:
            log(f"enrich stopped early (usage limit); run it again later: {e}")
        return 0
    if args.dedupe_all:
        rows = normalize_rows(read_jsonl(QUESTIONS))
        write_rows(QUESTIONS, rows)
        originals = [r for r in rows if not r["duplicate_of"]]
        dupes = dedupe(originals, rows)
        apply_duplicates(QUESTIONS, dupes)
        log(f"dedupe-all: {len(dupes)} reposts folded into originals")
        return 0
    archive, state = Archive(ARCHIVE), load_state(STATE)
    before, stopped = len(read_jsonl(QUESTIONS)), None
    try:
        # rows an earlier stopped run left unchecked go first, so the pages lose those reposts
        # now rather than only once the whole backlog is sorted
        dedupe_pending()
        sort_pending(archive, state, limit=args.limit,
                     save=lambda: save_state(STATE, state), problems=leetcode.load())
        dedupe_pending()  # this run's new rows
        nearest_pending()  # and their practice problems
    except UsageLimit as e:  # every later call would hit it too
        stopped = str(e)[:80]
        log(f"stopped early: {e}")
    new_rows = read_jsonl(QUESTIONS)[before:]
    schedule_resume(stopped)
    fresh = Counter(r["company"] for r in new_rows)
    summary = ", ".join(f"{c} {n}" for c, n in fresh.most_common(5))
    msg = f"{len(new_rows)} new questions" + (f": {summary}" if summary else "")
    if stopped:
        msg += " (stopped early: usage limit, continues next run)"
    log(msg)
    notify(msg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
