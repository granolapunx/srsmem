"""Strict JSON record loading, validation, and canonical hashing.

The record is read-only input to the projection.  Validation fails closed:
malformed, ambiguous, or contradictory records raise ``RecordError`` instead
of producing a partial brief.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

SCHEMA_VERSION = "srsmem-record/v1"
DOMAINS = ["security", "engineering"]
SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
SEVERITY_ALIASES = {
    "crit": "critical",
    "critical": "critical",
    "high": "high",
    "med": "medium",
    "medium": "medium",
    "moderate": "medium",
    "low": "low",
    "info": "info",
    "informational": "info",
}
SECURITY_STATUSES = [
    "lead",
    "static_confirmed",
    "dynamic_verified",
    "disclosed",
    "fixed",
    "published",
    "rejected",
]
ENGINEERING_STATUSES = [
    "hypothesis",
    "analyzed",
    "verified",
    "approved",
    "shipped",
    "rejected",
]
STATUSES = SECURITY_STATUSES
STATUSES_BY_DOMAIN = {
    "security": SECURITY_STATUSES,
    "engineering": ENGINEERING_STATUSES,
}
SECURITY_CLASSIFICATIONS = ["unclassified", "static", "ported", "platform", "dynamic"]
ENGINEERING_CLASSIFICATIONS = ["unclassified", "design", "unit", "integration", "benchmark", "build"]
CLASSIFICATIONS = SECURITY_CLASSIFICATIONS
CLASSIFICATIONS_BY_DOMAIN = {
    "security": SECURITY_CLASSIFICATIONS,
    "engineering": ENGINEERING_CLASSIFICATIONS,
}
NOTE_KINDS = ["decision", "constraint", "question", "dead_end", "setup", "overview", "correction"]
NOTE_STATUSES = ["active", "superseded", "closed"]
TRUST_LABELS = ["trusted", "unverified", "untrusted"]
CHAIN_STATUSES = ["proposed", "open", "blocked", "rejected", "refuted", "closed"]
CONFIDENCES = ["high", "medium", "low", ""]
SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


class RecordError(ValueError):
    """Raised when a record cannot be projected safely."""


def norm_severity(value) -> str:
    return SEVERITY_ALIASES.get(str(value or "").strip().lower(), str(value or "").strip().lower())


def _need(cond: bool, message: str) -> None:
    if not cond:
        raise RecordError(message)


def _string(value, field: str, *, required: bool = False, allow_empty: bool = True) -> str:
    if value is None:
        _need(not required, f"{field} is required")
        return ""
    _need(isinstance(value, str), f"{field} must be a string")
    if not allow_empty:
        _need(bool(value.strip()), f"{field} must not be empty")
    return value


def _string_list(value, field: str) -> list[str]:
    if value is None:
        return []
    _need(isinstance(value, list), f"{field} must be a list")
    out = []
    for i, item in enumerate(value):
        _need(isinstance(item, str), f"{field}[{i}] must be a string")
        out.append(item)
    return out


def _trust(obj: dict, field: str) -> None:
    trust = obj.get("trust", "trusted")
    _need(trust in TRUST_LABELS, f"{field}.trust must be one of {', '.join(TRUST_LABELS)}")


def _reject_json_constant(token: str) -> None:
    """``json.loads`` hook: bare NaN/Infinity/-Infinity are not strict JSON."""
    raise ValueError(f"non-standard JSON constant {token} is not allowed")


def _reject_nonfinite(value, where: str) -> None:
    """Reject NaN/Infinity floats anywhere in a record.

    A validated record must hash to strict, re-parseable JSON; the canonical
    emitter therefore refuses non-finite floats, so the validation gate has to
    refuse them first (fail closed with a field-specific message).
    """
    stack = [(value, where)]
    seen: set[int] = set()
    while stack:
        item, path = stack.pop()
        if isinstance(item, float):
            _need(math.isfinite(item), f"{path} is {item!r}; only finite JSON numbers are allowed")
        elif isinstance(item, (dict, list)):
            if id(item) in seen:
                continue
            seen.add(id(item))
            if isinstance(item, dict):
                for key, val in item.items():
                    stack.append((val, f"{path}.{key}"))
            else:
                for idx, val in enumerate(item):
                    stack.append((val, f"{path}[{idx}]"))


def _has_lone_surrogate(text: str) -> bool:
    return any(0xD800 <= ord(ch) <= 0xDFFF for ch in text)


def _reject_surrogates(value, where: str) -> None:
    """Reject lone UTF-16 surrogates anywhere in a record's keys or values."""
    stack = [(value, where)]
    seen: set[int] = set()
    while stack:
        item, path = stack.pop()
        if isinstance(item, str):
            _need(
                not _has_lone_surrogate(item),
                f"{path} contains a lone UTF-16 surrogate",
            )
        elif isinstance(item, (dict, list, tuple)):
            if id(item) in seen:
                continue
            seen.add(id(item))
            if isinstance(item, dict):
                for key, val in item.items():
                    if isinstance(key, str):
                        _need(
                            not _has_lone_surrogate(key),
                            f"{path} contains a lone UTF-16 surrogate in a key",
                        )
                    stack.append((val, f"{path}.{key}"))
            else:
                for idx, val in enumerate(item):
                    stack.append((val, f"{path}[{idx}]"))


def validate_record(record: dict) -> dict:
    """Validate one parsed record and return it unchanged.

    Raises ``RecordError`` with a field-specific message on any structural,
    duplicate-ID, status, or ambiguity problem.
    """
    _need(isinstance(record, dict), "record must be a JSON object")
    _reject_nonfinite(record, "record")
    _reject_surrogates(record, "record")

    version = record.get("schema_version", SCHEMA_VERSION)
    _need(isinstance(version, str), "schema_version must be a string")
    _need(version == SCHEMA_VERSION, f"unsupported schema_version {version!r}; expected {SCHEMA_VERSION!r}")

    domain = record.get("domain", "security")
    _need(isinstance(domain, str) and domain in DOMAINS,
          f"unsupported domain {domain!r}; expected one of {', '.join(DOMAINS)}")
    valid_statuses = STATUSES_BY_DOMAIN[domain]
    valid_classifications = CLASSIFICATIONS_BY_DOMAIN[domain]

    slug = _string(record.get("slug"), "slug", required=True, allow_empty=False)
    _need(bool(SLUG_RE.match(slug)), f"slug {slug!r} must match {SLUG_RE.pattern}")
    _need("\n" not in slug and "\r" not in slug, f"slug {slug!r} must be one line")

    eng = record.get("engagement")
    _need(isinstance(eng, dict), "engagement must be an object")
    for key in ("target", "repo", "version", "commit_sha"):
        if key in eng:
            _string(eng[key], f"engagement.{key}")
    if "local_only" in eng:
        _need(isinstance(eng["local_only"], bool), "engagement.local_only must be a boolean")

    if "updated_at" in record and record["updated_at"] not in (None, ""):
        _string(record["updated_at"], "updated_at")

    findings = record.get("findings")
    _need(isinstance(findings, list), "findings must be a list")
    seen_fids: set[str] = set()
    for i, f in enumerate(findings):
        where = f"findings[{i}]"
        _need(isinstance(f, dict), f"{where} must be an object")
        fid = _string(f.get("fid"), f"{where}.fid", required=True, allow_empty=False)
        _need("\n" not in fid and "\r" not in fid, f"{where}.fid must be one line")
        _need(fid not in seen_fids, f"duplicate finding fid {fid!r}")
        seen_fids.add(fid)
        _string(f.get("title"), f"{where}.title", required=True, allow_empty=False)
        sev = norm_severity(f.get("severity"))
        _need(sev in SEVERITY_ORDER, f"{where}.severity {f.get('severity')!r} is invalid")
        status = _string(f.get("status"), f"{where}.status", required=True, allow_empty=False)
        _need(status in valid_statuses, f"{where}.status {status!r} is invalid for domain {domain!r}")
        cls = f.get("classification", "unclassified")
        _need(isinstance(cls, str) and cls in valid_classifications,
              f"{where}.classification {cls!r} is invalid for domain {domain!r}")
        for key in ("check_verdict", "disclosure_ref", "source"):
            if key in f and f[key] is not None:
                _string(f[key], f"{where}.{key}")
        _trust(f, where)

    notes = record.get("notes", [])
    _need(isinstance(notes, list), "notes must be a list")
    seen_nids: set[int] = set()
    active_overviews: list[int] = []
    for i, n in enumerate(notes):
        where = f"notes[{i}]"
        _need(isinstance(n, dict), f"{where} must be an object")
        nid = n.get("id")
        _need(isinstance(nid, int) and not isinstance(nid, bool) and nid > 0,
              f"{where}.id must be a positive integer")
        _need(nid not in seen_nids, f"duplicate note id {nid}")
        seen_nids.add(nid)
        kind = _string(n.get("kind"), f"{where}.kind", required=True, allow_empty=False)
        _need(kind in NOTE_KINDS, f"{where}.kind {kind!r} is invalid")
        text = _string(n.get("text"), f"{where}.text", required=True, allow_empty=False)
        _need(len(" ".join(text.split())) <= 400, f"{where}.text exceeds 400 characters after whitespace normalization")
        status = n.get("status", "active")
        _need(isinstance(status, str) and status in NOTE_STATUSES,
              f"{where}.status {status!r} is invalid")
        sup = n.get("superseded_by")
        if sup is not None:
            _need(isinstance(sup, int) and not isinstance(sup, bool) and sup > 0,
                  f"{where}.superseded_by must be a positive integer")
            _need(status == "superseded", f"{where}.superseded_by is set but status is {status!r}")
        if kind == "overview" and status == "active":
            _need("NEXT" in text.upper(), f"{where} is an active overview without a NEXT field")
            active_overviews.append(nid)
        for key in ("source", "evidence"):
            if key in n and n[key] is not None:
                _string(n[key], f"{where}.{key}")
        if "updated_at" in n and n["updated_at"] not in (None, ""):
            _string(n["updated_at"], f"{where}.updated_at")
        _trust(n, where)
    _need(len(active_overviews) <= 1,
          "multiple active overview notes found; supersede the old one so current state is unambiguous")

    chains = record.get("chains", [])
    _need(isinstance(chains, list), "chains must be a list")
    seen_cids: set[str] = set()
    for i, c in enumerate(chains):
        where = f"chains[{i}]"
        _need(isinstance(c, dict), f"{where} must be an object")
        cid = _string(c.get("cid"), f"{where}.cid", required=True, allow_empty=False)
        _need("\n" not in cid and "\r" not in cid, f"{where}.cid must be one line")
        _need(cid not in seen_cids, f"duplicate chain cid {cid!r}")
        seen_cids.add(cid)
        steps = c.get("steps")
        _need(isinstance(steps, list) and steps and all(isinstance(s, str) and s.strip() for s in steps),
              f"{where}.steps must be a non-empty list of non-empty strings")
        _string(c.get("title", ""), f"{where}.title")
        status = c.get("status", "proposed")
        _need(isinstance(status, str) and status in CHAIN_STATUSES,
              f"{where}.status {status!r} is invalid")
        conf = c.get("confidence", "")
        _need(isinstance(conf, str) and conf in CONFIDENCES,
              f"{where}.confidence {conf!r} is invalid")
        if "trust" in c:
            _trust(c, where)

    coverage = record.get("coverage", [])
    _need(isinstance(coverage, list), "coverage must be a list")
    for i, cell in enumerate(coverage):
        where = f"coverage[{i}]"
        _need(isinstance(cell, dict), f"{where} must be an object")
        for key in ("component", "entry_point", "surface", "harness", "model", "status", "notes"):
            if key in cell and cell[key] is not None:
                _string(cell[key], f"{where}.{key}")

    disclosure = record.get("disclosure", {})
    _need(isinstance(disclosure, dict), "disclosure must be an object")
    _string_list(disclosure.get("final_files"), "disclosure.final_files")
    _string_list(disclosure.get("disclosure_files"), "disclosure.disclosure_files")
    _string_list(disclosure.get("release_files"), "disclosure.release_files")

    jobs = record.get("jobs", [])
    _need(isinstance(jobs, list), "jobs must be a list")
    for i, job in enumerate(jobs):
        _need(isinstance(job, dict), f"jobs[{i}] must be an object")
        if "status" in job:
            _string(job["status"], f"jobs[{i}].status")

    tasks = record.get("tasks", [])
    _need(isinstance(tasks, list), "tasks must be a list")

    events = record.get("events", [])
    _need(isinstance(events, list), "events must be a list")
    for i, ev in enumerate(events):
        _need(isinstance(ev, dict), f"events[{i}] must be an object")
        if "at" in ev:
            _string(ev["at"], f"events[{i}].at")

    return record


def load_record(path: Path | str) -> dict:
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as exc:
        raise RecordError(f"cannot read record {p}: {exc}") from exc
    try:
        data = json.loads(text, parse_constant=_reject_json_constant)
    except ValueError as exc:  # includes json.JSONDecodeError and rejected NaN/Infinity
        raise RecordError(f"invalid JSON in {p}: {exc}") from exc
    return validate_record(data)


def canonical_json(record: dict) -> str:
    """Canonical JSON: sorted keys, compact separators, UTF-8 text, no trailing newline.

    Non-finite floats are refused (``allow_nan=False``) so the digest input is
    always strict JSON that other tooling can re-parse and re-verify.  Lone
    UTF-16 surrogates are refused up front so encoding to UTF-8 fails closed
    with ``RecordError`` instead of ``UnicodeEncodeError``.
    """
    _reject_surrogates(record, "record")
    return json.dumps(
        record, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )


def canonical_record_sha256(record: dict) -> str:
    return hashlib.sha256(canonical_json(record).encode("utf-8")).hexdigest()


def file_sha256(path: Path | str) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def brief_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
