"""Stdlib SQLite record store with deterministic promotion, note, and lookup gates.

Supports both Aim 1 (``domain="security"``) and Aim 2 (``domain="engineering"``)
under ``srsmem-record/v1``.  Every mutation to durable claim status passes through
``validate()`` / ``promote()`` / ``reject()`` / ``reopen()``; direct status edits
via ``update_finding()`` fail closed with ``GateError``.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote as _uri_quote

from .record import (
    CHAIN_STATUSES,
    CLASSIFICATIONS_BY_DOMAIN,
    CONFIDENCES,
    DOMAINS,
    NOTE_KINDS,
    NOTE_STATUSES,
    SCHEMA_VERSION,
    SEVERITY_ORDER,
    SLUG_RE,
    STATUSES_BY_DOMAIN,
    TRUST_LABELS,
    RecordError,
    norm_severity,
    validate_record,
)

NOTE_MAX = 400
DEFAULT_MIN_TRIALS = 10
CHECK_VERDICTS = ("pass", "pass_with_caveats", "fail", "needs_work")
PASSING_CHECK_VERDICTS = ("pass", "pass_with_caveats")
CLOSED_CHAIN_STATUSES = ("rejected", "refuted", "closed")

INITIAL_STATUS_BY_DOMAIN = {
    "security": "lead",
    "engineering": "hypothesis",
}
STAGE1_STATUS_BY_DOMAIN = {
    "security": "static_confirmed",
    "engineering": "analyzed",
}
STAGE2_STATUS_BY_DOMAIN = {
    "security": "dynamic_verified",
    "engineering": "verified",
}
STAGE3_STATUS_BY_DOMAIN = {
    "security": "disclosed",
    "engineering": "approved",
}
TERMINAL_RELEASE_BY_DOMAIN = {
    "security": ("fixed", "published"),
    "engineering": ("shipped",),
}
RUNTIME_CLASSIFICATIONS_BY_DOMAIN = {
    "security": ("dynamic", "platform"),
    "engineering": ("unit", "integration", "benchmark", "build"),
}
DEFAULT_PREFIX_BY_DOMAIN = {
    "security": "CLAIM",
    "engineering": "ENG",
}
PASSING_TRIAL_RESULTS_BY_DOMAIN = {
    "security": ("verified_dynamic",),
    "engineering": ("pass", "verified_dynamic"),
}

PROMOTION_ORDER_BY_DOMAIN = {
    "security": ["lead", "static_confirmed", "dynamic_verified", "disclosed", "fixed", "published"],
    "engineering": ["hypothesis", "analyzed", "verified", "approved", "shipped"],
}

QUOTE_RE = re.compile(
    r'"([^"\n]{6,})"|`([^`\n]{6,})`|(?<![A-Za-z0-9])\'([^\'\n]{6,})\'(?![A-Za-z0-9])'
)
FENCE_RE = re.compile(r"```[A-Za-z0-9_-]*\n(.*?)```", re.S)
TEMPLATE_HINT = re.compile(r"<[^>]+>|\{|\}|\*|\.\.\.|…")

ALLOWED_FINDING_FIELDS = {
    "title",
    "component",
    "surface",
    "category",
    "severity",
    "confidence",
    "source",
    "source_ref",
    "file_lines",
    "context_model",
    "preconditions",
    "description",
    "impact",
    "remediation",
    "poc_path",
    "evidence_dir",
    "artifact_path",
    "artifact_sha256",
    "classification",
    "disclosure_ref",
    "fix_version",
    "advisory_url",
    "trust",
}

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS engagements(
  slug TEXT PRIMARY KEY,
  domain TEXT NOT NULL DEFAULT 'security',
  title TEXT DEFAULT '',
  target TEXT DEFAULT '',
  repo TEXT DEFAULT '',
  version TEXT DEFAULT '',
  commit_sha TEXT DEFAULT '',
  local_only INTEGER NOT NULL DEFAULT 0,
  min_trials INTEGER NOT NULL DEFAULT 10,
  status TEXT DEFAULT 'active',
  notes TEXT DEFAULT '',
  meta_json TEXT DEFAULT '{}',
  created_at TEXT DEFAULT '',
  updated_at TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS findings(
  pk INTEGER PRIMARY KEY AUTOINCREMENT,
  engagement TEXT NOT NULL REFERENCES engagements(slug),
  fid TEXT NOT NULL,
  title TEXT NOT NULL,
  component TEXT DEFAULT '',
  surface TEXT DEFAULT '',
  category TEXT DEFAULT '',
  severity TEXT DEFAULT 'info',
  confidence TEXT DEFAULT 'low',
  status TEXT NOT NULL DEFAULT 'lead',
  source TEXT DEFAULT '',
  source_ref TEXT DEFAULT '',
  file_lines TEXT DEFAULT '',
  context_model TEXT DEFAULT '',
  preconditions TEXT DEFAULT '',
  description TEXT DEFAULT '',
  impact TEXT DEFAULT '',
  remediation TEXT DEFAULT '',
  poc_path TEXT DEFAULT '',
  evidence_dir TEXT DEFAULT '',
  artifact_path TEXT DEFAULT '',
  artifact_sha256 TEXT DEFAULT '',
  classification TEXT DEFAULT 'unclassified',
  disclosure_ref TEXT DEFAULT '',
  fix_version TEXT DEFAULT '',
  advisory_url TEXT DEFAULT '',
  trust TEXT NOT NULL DEFAULT 'trusted',
  created_at TEXT DEFAULT '',
  updated_at TEXT DEFAULT '',
  UNIQUE(engagement, fid)
);
CREATE TABLE IF NOT EXISTS trials(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  finding_pk INTEGER NOT NULL REFERENCES findings(pk) ON DELETE CASCADE,
  group_name TEXT NOT NULL DEFAULT '',
  trial INTEGER NOT NULL,
  result TEXT NOT NULL,
  method TEXT DEFAULT '',
  evidence_path TEXT DEFAULT '',
  evidence_text TEXT DEFAULT '',
  timestamp TEXT DEFAULT '',
  source_file TEXT DEFAULT '',
  UNIQUE(finding_pk, group_name, trial, result)
);
CREATE TABLE IF NOT EXISTS checks(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  finding_pk INTEGER NOT NULL REFERENCES findings(pk) ON DELETE CASCADE,
  checker TEXT DEFAULT 'independent',
  verdict TEXT NOT NULL,
  notes TEXT DEFAULT '',
  checked_at TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS notes(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  engagement TEXT NOT NULL REFERENCES engagements(slug),
  kind TEXT NOT NULL,
  text TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'active',
  source TEXT DEFAULT '',
  evidence TEXT DEFAULT '',
  commit_sha TEXT DEFAULT '',
  fid TEXT DEFAULT '',
  trust TEXT NOT NULL DEFAULT 'trusted',
  superseded_by INTEGER,
  closed_reason TEXT DEFAULT '',
  created_at TEXT DEFAULT '',
  updated_at TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS chains(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  engagement TEXT NOT NULL REFERENCES engagements(slug),
  cid TEXT NOT NULL,
  steps_json TEXT NOT NULL,
  title TEXT DEFAULT '',
  goal TEXT DEFAULT '',
  impact TEXT DEFAULT '',
  precondition_check TEXT DEFAULT '',
  confidence TEXT DEFAULT '',
  status TEXT NOT NULL DEFAULT 'proposed',
  trust TEXT NOT NULL DEFAULT 'trusted',
  created_at TEXT DEFAULT '',
  UNIQUE(engagement, cid)
);
CREATE TABLE IF NOT EXISTS coverage_cells(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  engagement TEXT NOT NULL REFERENCES engagements(slug),
  component TEXT NOT NULL,
  entry_point TEXT DEFAULT '',
  surface TEXT DEFAULT '',
  harness TEXT DEFAULT '',
  model TEXT DEFAULT '',
  status TEXT DEFAULT '',
  finding_fids TEXT DEFAULT '',
  notes TEXT DEFAULT '',
  updated_at TEXT DEFAULT '',
  UNIQUE(engagement, component, entry_point, surface, harness, model)
);
CREATE TABLE IF NOT EXISTS jobs(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  engagement TEXT NOT NULL REFERENCES engagements(slug),
  kind TEXT DEFAULT 'worker',
  command TEXT DEFAULT '',
  status TEXT DEFAULT 'queued',
  created_at TEXT DEFAULT '',
  updated_at TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  engagement TEXT NOT NULL,
  at TEXT DEFAULT '',
  actor TEXT DEFAULT 'cli',
  action TEXT DEFAULT '',
  detail TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS lookups(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  engagement TEXT NOT NULL,
  at TEXT DEFAULT '',
  actor TEXT DEFAULT 'cli',
  command TEXT NOT NULL,
  query TEXT DEFAULT '',
  reason TEXT DEFAULT ''
);
"""


class GateError(RecordError):
    """Raised when a deterministic record or promotion gate blocks an action."""


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _norm_ws(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _extract_quotes(text: str) -> list[str]:
    out: list[str] = []
    for m in QUOTE_RE.finditer(text or ""):
        q = next(g for g in m.groups() if g)
        if q.strip():
            out.append(q)
    for block in FENCE_RE.findall(text or ""):
        for line in block.splitlines():
            line = line.strip()
            if len(line) >= 6:
                out.append(line)
    return out


def _resolve_path(raw: str, base_dir: Path | None) -> Path:
    p = Path(raw)
    if p.is_absolute() or base_dir is None:
        return p
    return base_dir / p


def _cited_source_files(file_lines: str, base_dir: Path | None) -> list[Path]:
    if base_dir is None:
        return []
    out: list[Path] = []
    roots = [base_dir]
    if (base_dir / "sandbox").is_dir():
        roots.append(base_dir / "sandbox")
    for part in re.split(r"[;,]", file_lines or ""):
        part = part.strip()
        if not part or ":" not in part:
            continue
        rel = part.rsplit(":", 1)[0].strip()
        if not rel or "*" in rel or not Path(rel).suffix:
            continue
        for root in roots:
            direct = root / rel
            if direct.is_file():
                out.append(direct)
                break
            if root.is_dir():
                try:
                    matches = list(root.rglob(rel))
                except OSError:
                    matches = []
                if matches:
                    out.append(matches[0])
                    break
    return out


def _evidence_corpus(
    finding: dict[str, Any],
    trials: list[dict[str, Any]],
    base_dir: Path | None,
    *,
    max_bytes: int = 4_000_000,
) -> str:
    blobs: list[str] = []
    seen: set[str] = set()

    def add_file(path: Path) -> None:
        try:
            if not path.is_file():
                return
            key = str(path.resolve())
            if key in seen:
                return
            seen.add(key)
            if path.stat().st_size <= max_bytes:
                blobs.append(path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            return

    for t in trials:
        if t.get("evidence_text"):
            blobs.append(str(t["evidence_text"]))
        if t.get("evidence_path"):
            add_file(_resolve_path(str(t["evidence_path"]), base_dir))
    for key in ("poc_path", "artifact_path"):
        if finding.get(key):
            add_file(_resolve_path(str(finding[key]), base_dir))
    if finding.get("evidence_dir"):
        evdir = _resolve_path(str(finding["evidence_dir"]), base_dir)
        if evdir.is_dir():
            try:
                for p in sorted(evdir.rglob("*")):
                    if p.is_file() and p.suffix in (".json", ".jsonl", ".txt", ".log", ".md"):
                        add_file(p)
            except OSError:
                pass
    for p in _cited_source_files(str(finding.get("file_lines") or ""), base_dir):
        add_file(p)
    return _norm_ws(" ".join(blobs))


def _dir_files(directory: Path, pattern: str = "*") -> list[str]:
    if not directory.is_dir():
        return []
    return sorted(p.name for p in directory.glob(pattern) if p.is_file())


class Store:
    """SQLite-backed record store with deterministic gates."""

    def __init__(self, db_path: Path | str, *, readonly: bool = False):
        self.path = Path(db_path)
        self.readonly = readonly
        if readonly:
            if not self.path.is_file():
                raise GateError(f"no store at {self.path}")
            uri = "file:" + _uri_quote(str(self.path.resolve())) + "?mode=ro"
            self.conn = sqlite3.connect(uri, uri=True)
            self.conn.row_factory = sqlite3.Row
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.conn = sqlite3.connect(str(self.path))
            self.conn.row_factory = sqlite3.Row
            self.conn.execute("PRAGMA foreign_keys = ON")
            self.conn.executescript(SCHEMA)
            self.conn.commit()

    def close(self) -> None:
        if not self.readonly:
            self.conn.commit()
        self.conn.close()

    def __enter__(self) -> "Store":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def _require_writable(self) -> None:
        if self.readonly:
            raise GateError("store was opened read-only")

    def event(self, engagement: str, action: str, detail: str = "", actor: str = "cli") -> None:
        self._require_writable()
        self.conn.execute(
            "INSERT INTO events(engagement, at, actor, action, detail) VALUES (?,?,?,?,?)",
            (engagement, now_iso(), actor, action, detail),
        )
        self.conn.commit()

    def log_lookup(
        self,
        engagement: str,
        command: str,
        query: str = "",
        reason: str = "",
        *,
        actor: str = "cli",
    ) -> int:
        self._require_writable()
        cur = self.conn.execute(
            "INSERT INTO lookups(engagement, at, actor, command, query, reason) VALUES (?,?,?,?,?,?)",
            (engagement, now_iso(), actor, command, query, (reason or "").strip()),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def lookups(self, engagement: str) -> list[dict[str, Any]]:
        return [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM lookups WHERE engagement=? ORDER BY id", (engagement,)
            )
        ]

    # ---------- engagements ----------
    def init_engagement(
        self,
        slug: str,
        *,
        domain: str = "security",
        title: str = "",
        target: str = "",
        repo: str = "",
        version: str = "",
        commit: str = "",
        local_only: bool = False,
        min_trials: int = DEFAULT_MIN_TRIALS,
        notes: str = "",
    ) -> dict[str, Any]:
        self._require_writable()
        if not SLUG_RE.match(slug or ""):
            raise GateError(f"slug {slug!r} must match {SLUG_RE.pattern}")
        if domain not in DOMAINS:
            raise GateError(f"domain must be one of {', '.join(DOMAINS)}; got {domain!r}")
        if not isinstance(min_trials, int) or isinstance(min_trials, bool) or min_trials < 1:
            raise GateError("min_trials must be a positive integer")
        ts = now_iso()
        cur = self.conn.execute(
            "INSERT OR IGNORE INTO engagements("
            "slug, domain, title, target, repo, version, commit_sha, local_only, min_trials, notes, created_at, updated_at"
            ") VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                slug,
                domain,
                title or slug,
                target,
                repo,
                version,
                commit,
                1 if local_only else 0,
                min_trials,
                notes,
                ts,
                ts,
            ),
        )
        self.conn.commit()
        if cur.rowcount:
            self.event(
                slug,
                "init",
                f"domain={domain} repo={repo} version={version} commit={commit} min_trials={min_trials}",
            )
        return self.engagement(slug)  # type: ignore[return-value]

    def engagement(self, slug: str) -> dict[str, Any] | None:
        r = self.conn.execute("SELECT * FROM engagements WHERE slug=?", (slug,)).fetchone()
        return dict(r) if r else None

    def _require_engagement(self, slug: str) -> dict[str, Any]:
        eng = self.engagement(slug)
        if not eng:
            raise GateError(f"unknown engagement {slug!r}; run `sr init {slug}` first")
        return eng

    # ---------- claims / findings ----------
    def next_fid(self, slug: str, prefix: str | None = None) -> str:
        eng = self._require_engagement(slug)
        pref = prefix or DEFAULT_PREFIX_BY_DOMAIN[eng["domain"]]
        rows = self.conn.execute(
            "SELECT fid FROM findings WHERE engagement=? AND fid LIKE ?", (slug, f"{pref}-%")
        ).fetchall()
        nums: list[int] = []
        for r in rows:
            try:
                nums.append(int(str(r["fid"]).rsplit("-", 1)[1]))
            except (IndexError, ValueError):
                pass
        return f"{pref}-{(max(nums) if nums else 0) + 1:02d}"

    def add_finding(self, slug: str, **fields: Any) -> str:
        self._require_writable()
        eng = self._require_engagement(slug)
        domain = eng["domain"]
        if "status" in fields:
            raise GateError("cannot set status on add_finding; claims start at initial status and move via promote")
        prefix = fields.pop("prefix", None)
        fid = fields.pop("fid", None) or self.next_fid(slug, prefix=prefix)
        if not isinstance(fid, str) or not fid.strip() or "\n" in fid or "\r" in fid:
            raise GateError("fid must be a non-empty single-line string")
        unknown = set(fields) - ALLOWED_FINDING_FIELDS
        if unknown:
            raise GateError(f"unknown finding fields: {sorted(unknown)}")
        title = str(fields.get("title") or "").strip()
        if not title:
            raise GateError("title is required")
        fields["title"] = title
        sev = norm_severity(fields.get("severity") or "info")
        if sev not in SEVERITY_ORDER:
            raise GateError(f"invalid severity {fields.get('severity')!r}")
        fields["severity"] = sev
        cls = str(fields.get("classification") or "unclassified")
        if cls not in CLASSIFICATIONS_BY_DOMAIN[domain]:
            raise GateError(f"invalid classification {cls!r} for domain {domain!r}")
        fields["classification"] = cls
        trust = str(fields.get("trust") or "trusted")
        if trust not in TRUST_LABELS:
            raise GateError(f"trust must be one of {', '.join(TRUST_LABELS)}")
        fields["trust"] = trust
        fields["status"] = INITIAL_STATUS_BY_DOMAIN[domain]

        ts = now_iso()
        cols = ["engagement", "fid", "created_at", "updated_at"] + list(fields.keys())
        vals = [slug, fid, ts, ts] + list(fields.values())
        q = f"INSERT INTO findings({','.join(cols)}) VALUES ({','.join(['?'] * len(cols))})"
        try:
            self.conn.execute(q, vals)
        except sqlite3.IntegrityError as exc:
            raise GateError(f"finding {fid} already exists in {slug}") from exc
        self.conn.commit()
        self.event(slug, "add-finding", fid)
        return fid

    def finding(self, slug: str, fid: str) -> dict[str, Any] | None:
        r = self.conn.execute(
            "SELECT * FROM findings WHERE engagement=? AND fid=?", (slug, fid)
        ).fetchone()
        return dict(r) if r else None

    def findings(self, slug: str) -> list[dict[str, Any]]:
        rows = [
            dict(r)
            for r in self.conn.execute("SELECT * FROM findings WHERE engagement=?", (slug,))
        ]
        rows.sort(key=lambda r: (SEVERITY_ORDER.get(norm_severity(r.get("severity")), 9), r["fid"]))
        return rows

    def update_finding(self, slug: str, fid: str, **fields: Any) -> None:
        self._require_writable()
        eng = self._require_engagement(slug)
        domain = eng["domain"]
        if "status" in fields:
            raise GateError("do not set status with update-finding; use `sr promote`, `sr reject`, or `sr reopen`")
        bad = set(fields) - ALLOWED_FINDING_FIELDS
        if bad:
            raise GateError(f"unknown finding fields: {sorted(bad)}")
        if not fields:
            return
        if "severity" in fields:
            sev = norm_severity(fields["severity"])
            if sev not in SEVERITY_ORDER:
                raise GateError(f"invalid severity {fields['severity']!r}")
            fields["severity"] = sev
        if "classification" in fields:
            cls = str(fields["classification"])
            if cls not in CLASSIFICATIONS_BY_DOMAIN[domain]:
                raise GateError(f"invalid classification {cls!r} for domain {domain!r}")
            fields["classification"] = cls
        if "trust" in fields and fields["trust"] not in TRUST_LABELS:
            raise GateError(f"trust must be one of {', '.join(TRUST_LABELS)}")
        old = self.finding(slug, fid)
        if not old:
            raise GateError(f"no such finding {fid} in {slug}")
        sets = ", ".join(f"{k}=?" for k in fields) + ", updated_at=?"
        vals = list(fields.values()) + [now_iso(), slug, fid]
        self.conn.execute(f"UPDATE findings SET {sets} WHERE engagement=? AND fid=?", vals)
        self.conn.commit()
        changes = [
            f"{k} {old.get(k, '')} -> {v}" if str(old.get(k, "")) != str(v) else k
            for k, v in fields.items()
        ]
        self.event(slug, "update-finding", f"{fid}: " + ", ".join(changes))

    def _set_status(self, slug: str, fid: str, status: str) -> None:
        self._require_writable()
        self.conn.execute(
            "UPDATE findings SET status=?, updated_at=? WHERE engagement=? AND fid=?",
            (status, now_iso(), slug, fid),
        )
        self.conn.commit()

    # ---------- trials & checks ----------
    def add_trial(
        self,
        slug: str,
        fid: str,
        *,
        group_name: str,
        trial: int,
        result: str,
        method: str = "",
        evidence_path: str = "",
        evidence_text: str = "",
        timestamp: str = "",
        source_file: str = "",
    ) -> bool:
        self._require_writable()
        f = self.finding(slug, fid)
        if not f:
            raise GateError(f"no such finding {fid} in {slug}")
        cur = self.conn.execute(
            "INSERT OR IGNORE INTO trials("
            "finding_pk, group_name, trial, result, method, evidence_path, evidence_text, timestamp, source_file"
            ") VALUES (?,?,?,?,?,?,?,?,?)",
            (
                f["pk"],
                group_name,
                int(trial),
                result,
                method or "",
                evidence_path or "",
                (evidence_text or "")[:1000],
                timestamp or now_iso(),
                source_file or "",
            ),
        )
        self.conn.commit()
        if cur.rowcount > 0:
            self.event(slug, "add-trial", f"{fid} {group_name}#{trial} {result}")
        return cur.rowcount > 0

    def trials(self, finding_pk: int) -> list[dict[str, Any]]:
        return [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM trials WHERE finding_pk=? ORDER BY group_name, trial",
                (finding_pk,),
            )
        ]

    def add_check(
        self,
        slug: str,
        fid: str,
        *,
        checker: str = "independent",
        verdict: str,
        notes: str = "",
    ) -> int:
        self._require_writable()
        f = self.finding(slug, fid)
        if not f:
            raise GateError(f"no such finding {fid} in {slug}")
        if verdict not in CHECK_VERDICTS:
            raise GateError(f"verdict must be one of {', '.join(CHECK_VERDICTS)}; got {verdict!r}")
        cur = self.conn.execute(
            "INSERT INTO checks(finding_pk, checker, verdict, notes, checked_at) VALUES (?,?,?,?,?)",
            (f["pk"], checker or "independent", verdict, notes or "", now_iso()),
        )
        self.conn.commit()
        self.event(slug, "check-record", f"{fid} verdict={verdict} checker={checker}")
        return int(cur.lastrowid)

    def checks(self, finding_pk: int) -> list[dict[str, Any]]:
        return [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM checks WHERE finding_pk=? ORDER BY id", (finding_pk,)
            )
        ]

    def latest_check(self, finding_pk: int) -> dict[str, Any] | None:
        r = self.conn.execute(
            "SELECT * FROM checks WHERE finding_pk=? ORDER BY id DESC LIMIT 1", (finding_pk,)
        ).fetchone()
        return dict(r) if r else None

    # ---------- validation & lifecycle gates ----------
    def validate(
        self,
        slug: str,
        fid: str,
        target: str | None = None,
        *,
        base_dir: Path | str | None = None,
    ) -> dict[str, Any]:
        eng = self._require_engagement(slug)
        domain = eng["domain"]
        f = self.finding(slug, fid)
        if not f:
            return {"ok": False, "fid": fid, "issues": [f"no such finding {fid}"]}
        bdir = Path(base_dir) if base_dir is not None else self.path.parent
        issues: list[str] = []

        for field in ("title", "component", "severity", "category", "description", "context_model", "preconditions"):
            if not str(f.get(field) or "").strip():
                issues.append(f"missing required field: {field}")
        if norm_severity(f.get("severity")) not in SEVERITY_ORDER:
            issues.append(f"invalid severity {f.get('severity')!r}")
        if not str(f.get("file_lines") or "").strip() and not str(f.get("source_ref") or "").strip():
            issues.append("missing file_lines and source_ref")

        trials = self.trials(f["pk"])
        pass_results = PASSING_TRIAL_RESULTS_BY_DOMAIN[domain]
        passing_trials = [t for t in trials if t["result"] in pass_results]
        non_passing_pairs = {
            (t["group_name"], t["trial"]) for t in trials if t["result"] not in pass_results
        }
        passing_distinct = {
            (t["group_name"], t["trial"]) for t in passing_trials
        } - non_passing_pairs

        def trial_ev_ok(t: dict[str, Any]) -> bool:
            if (t.get("evidence_text") or "").strip():
                return True
            ep = (t.get("evidence_path") or "").strip()
            return bool(ep) and _resolve_path(ep, bdir).exists()

        bad_trials = [t for t in passing_trials if not trial_ev_ok(t)]

        poc_raw = (f.get("poc_path") or "").strip()
        poc_ok = bool(poc_raw) and _resolve_path(poc_raw, bdir).exists()
        evdir_raw = (f.get("evidence_dir") or "").strip()
        evdir_ok = bool(evdir_raw) and _resolve_path(evdir_raw, bdir).exists()
        art_raw = (f.get("artifact_path") or "").strip()
        art_path = _resolve_path(art_raw, bdir) if art_raw else None
        art_ok = bool(art_path) and art_path.is_file() and art_path.stat().st_size > 0
        art_hash = ""
        if art_ok and art_path is not None:
            try:
                art_hash = hashlib.sha256(art_path.read_bytes()).hexdigest()
            except OSError:
                art_ok = False
        art_declared = (f.get("artifact_sha256") or "").strip()

        order = PROMOTION_ORDER_BY_DOMAIN[domain]
        stage1 = STAGE1_STATUS_BY_DOMAIN[domain]
        stage2 = STAGE2_STATUS_BY_DOMAIN[domain]
        stage3 = STAGE3_STATUS_BY_DOMAIN[domain]
        terminal = TERMINAL_RELEASE_BY_DOMAIN[domain]
        need = target or f["status"]
        min_trials = int(eng.get("min_trials") or DEFAULT_MIN_TRIALS)

        need_s1 = (stage1, stage2, stage3) + terminal
        need_s2 = (stage2, stage3) + terminal
        need_s3 = (stage3,) + terminal

        if need in need_s1:
            if f["classification"] == "unclassified" or f["classification"] not in CLASSIFICATIONS_BY_DOMAIN[domain]:
                allowed = "/".join(c for c in CLASSIFICATIONS_BY_DOMAIN[domain] if c != "unclassified")
                issues.append(f"classification must be set ({allowed})")
            has_evidence = evdir_ok or len(trials) > 0 or bool(str(f.get("source_ref") or "").strip())
            if not has_evidence:
                issues.append("no evidence linked (need evidence_dir, trials, or source_ref)")
            if need == stage1 and f["classification"] in RUNTIME_CLASSIFICATIONS_BY_DOMAIN[domain]:
                chk = self.latest_check(f["pk"])
                if len(passing_distinct) < min_trials and not (
                    chk and chk["verdict"] in PASSING_CHECK_VERDICTS
                ):
                    issues.append(
                        f"{stage1} on runtime classification {f['classification']!r} requires "
                        f"{min_trials} passing trials or a passing independent check; "
                        f"keep unverified runtime claims at {INITIAL_STATUS_BY_DOMAIN[domain]}"
                    )

        quote_total = 0
        quote_bound = 0
        if need in need_s2:
            runtime_classes = RUNTIME_CLASSIFICATIONS_BY_DOMAIN[domain]
            if f["classification"] not in runtime_classes:
                issues.append(
                    f"{stage2} requires classification in {'/'.join(runtime_classes)}; got {f['classification']!r}"
                )
            if len(passing_distinct) < min_trials:
                issues.append(
                    f"runtime verification needs {min_trials} distinct passing trials; have {len(passing_distinct)}"
                )
            if bad_trials:
                issues.append(f"{len(bad_trials)} passing trials lack readable evidence")
            if not poc_ok:
                issues.append("poc_path missing or does not exist")
            # Evidence commitment persists: every target at or beyond stage 2
            # (stage2 itself, stage3, terminal) must keep artifact_path
            # existing/non-empty and, when declared, hash-matching.  The old
            # ``need == stage2`` conjunct skipped this for post-stage-2
            # promotions, letting a deleted or tampered artifact ride through.
            if not art_ok:
                issues.append("artifact_path must point to an existing non-empty artifact file")
            elif art_declared and art_declared != art_hash:
                issues.append("artifact_sha256 does not match artifact_path contents")
            if need == stage2 and f["status"] != stage2:
                text = " ".join(
                    str(f.get(k) or "")
                    for k in ("description", "impact", "context_model", "preconditions")
                )
                quotes = _extract_quotes(text)
                quote_total = len(quotes)
                if not quote_total:
                    issues.append(
                        "evidence binding: claim text carries no verbatim quote from cited evidence/source"
                    )
                else:
                    corpus = _evidence_corpus(f, trials, bdir)
                    unbound: list[str] = []
                    for q in quotes:
                        qn = _norm_ws(q)
                        if (qn and qn in corpus) or TEMPLATE_HINT.search(q):
                            quote_bound += 1
                        else:
                            unbound.append(q)
                    if unbound:
                        issues.append(
                            f"evidence binding: {len(unbound)} quoted span(s) not found verbatim in evidence: "
                            f"{[u[:60] for u in unbound[:2]]}"
                        )

        if need in need_s3:
            chk = self.latest_check(f["pk"])
            if not chk:
                issues.append(f"independent checker sign-off required before {stage3}")
            elif chk["verdict"] not in PASSING_CHECK_VERDICTS:
                issues.append(
                    f"latest checker verdict is {chk['verdict']!r} (need pass or pass_with_caveats)"
                )
            if not str(f.get("disclosure_ref") or "").strip():
                issues.append(f"disclosure_ref required before {stage3}")

        if need in terminal:
            if f["status"] not in ((stage3,) + terminal):
                issues.append(f"must be at {stage3} before {'/'.join(terminal)}")
            if not (str(f.get("advisory_url") or "").strip() or str(f.get("fix_version") or "").strip()):
                issues.append(f"advisory_url or fix_version required for {'/'.join(terminal)}")

        cur_idx = order.index(f["status"]) if f["status"] in order else -1
        if target and target in order and cur_idx >= 0 and order.index(target) <= cur_idx and target != f["status"]:
            issues.append(f"cannot move backward from {f['status']} to {target}")

        return {
            "ok": len(issues) == 0,
            "fid": fid,
            "domain": domain,
            "current": f["status"],
            "target": target or f["status"],
            "issues": issues,
            "metrics": {
                "trials_total": len(trials),
                "passing_distinct": len(passing_distinct),
                "min_trials": min_trials,
                "poc_exists": poc_ok,
                "evidence_dir_exists": evdir_ok,
                "artifact_ok": art_ok,
                "artifact_sha256": art_hash,
                "quote_total": quote_total,
                "quote_bound": quote_bound,
            },
        }

    def promote(
        self,
        slug: str,
        fid: str,
        to: str,
        *,
        base_dir: Path | str | None = None,
        actor: str = "cli",
    ) -> dict[str, Any]:
        self._require_writable()
        eng = self._require_engagement(slug)
        domain = eng["domain"]
        if to not in STATUSES_BY_DOMAIN[domain]:
            raise GateError(f"invalid status {to!r} for domain {domain!r}")
        if to == "rejected":
            raise GateError("use `sr reject` so the reason and evidence are recorded")
        cur = self.finding(slug, fid)
        if not cur:
            raise GateError(f"no such finding {fid} in {slug}")
        if cur["status"] == "rejected":
            raise GateError(f"{fid} is rejected; use `sr reopen` first")
        res = self.validate(slug, fid, target=to, base_dir=base_dir)
        if not res["ok"]:
            raise GateError("promotion blocked: " + "; ".join(res["issues"]))
        prev = cur["status"]
        self._set_status(slug, fid, to)
        self.event(slug, "promote", f"{fid}: {prev} -> {to}", actor=actor)
        res["promoted"] = True
        return res

    def reject(
        self,
        slug: str,
        fid: str,
        *,
        reason: str,
        evidence: str,
        commit: str = "",
        base_dir: Path | str | None = None,
    ) -> int:
        self._require_writable()
        f = self.finding(slug, fid)
        if not f:
            raise GateError(f"no such finding {fid} in {slug}")
        if f["status"] == "rejected":
            raise GateError(f"{fid} is already rejected")
        nid = self.add_note(
            slug,
            "dead_end",
            reason,
            evidence=evidence,
            commit=commit,
            fid=fid,
            base_dir=base_dir,
        )
        prev = f["status"]
        self._set_status(slug, fid, "rejected")
        self.event(slug, "reject", f"{fid}: {prev} -> rejected (note {nid})")
        return nid

    def reopen(self, slug: str, fid: str, *, reason: str) -> None:
        self._require_writable()
        eng = self._require_engagement(slug)
        f = self.finding(slug, fid)
        if not f:
            raise GateError(f"no such finding {fid} in {slug}")
        if f["status"] != "rejected":
            raise GateError(f"{fid} is {f['status']}, not rejected")
        if not (reason or "").strip():
            raise GateError("a reason is required")
        for n in self.notes(slug):
            if n["kind"] == "dead_end" and n["fid"] == fid:
                self.close_note(slug, n["id"], f"{fid} reopened: {reason.strip()}")
        initial = INITIAL_STATUS_BY_DOMAIN[eng["domain"]]
        self._set_status(slug, fid, initial)
        self.event(slug, "reopen", f"{fid}: rejected -> {initial}: {reason.strip()}")

    # ---------- notes ----------
    def _check_note(
        self,
        slug: str,
        kind: str,
        text: str,
        source: str,
        evidence: str,
        commit: str,
        trust: str,
        base_dir: Path | str | None,
    ) -> tuple[str, str]:
        eng = self._require_engagement(slug)
        if kind not in NOTE_KINDS:
            raise GateError(f"note kind must be one of {', '.join(NOTE_KINDS)}")
        if trust not in TRUST_LABELS:
            raise GateError(f"trust must be one of {', '.join(TRUST_LABELS)}")
        norm_text = " ".join((text or "").split())
        if not norm_text:
            raise GateError("note text is required")
        if len(norm_text) > NOTE_MAX:
            raise GateError(f"note is {len(norm_text)} characters; maximum is {NOTE_MAX}")
        if kind in ("decision", "constraint", "setup", "overview", "correction") and not (source or "").strip():
            raise GateError(f"a {kind} note needs --source")
        if kind == "overview" and "NEXT" not in norm_text.upper():
            raise GateError("an overview note needs a NEXT field")
        if kind == "dead_end":
            ev = (evidence or "").strip()
            if not ev:
                raise GateError("a dead_end note needs --evidence")
            if "://" not in ev:
                p = _resolve_path(ev, Path(base_dir) if base_dir is not None else self.path.parent)
                if not p.exists():
                    raise GateError(f"evidence not found: {p}")
            commit = (commit or eng.get("commit_sha") or eng.get("version") or "").strip()
            if not commit:
                raise GateError("a dead_end note needs --commit (or engagement commit_sha/version)")
        return norm_text, commit

    def add_note(
        self,
        slug: str,
        kind: str,
        text: str,
        *,
        source: str = "",
        evidence: str = "",
        commit: str = "",
        fid: str = "",
        trust: str = "trusted",
        base_dir: Path | str | None = None,
        _allow_overview: bool = False,
    ) -> int:
        self._require_writable()
        kind = kind.replace("-", "_")
        norm_text, commit_val = self._check_note(slug, kind, text, source, evidence, commit, trust, base_dir)
        if kind == "overview" and not _allow_overview:
            cur_ov = [n for n in self.notes(slug) if n["kind"] == "overview"]
            if cur_ov:
                raise GateError(
                    f"an active overview already exists (#{cur_ov[-1]['id']}); "
                    f"replace it with `sr note replace {slug} {cur_ov[-1]['id']} ...`"
                )
        ts = now_iso()
        cur = self.conn.execute(
            "INSERT INTO notes("
            "engagement, kind, text, status, source, evidence, commit_sha, fid, trust, created_at, updated_at"
            ") VALUES (?,?,?,'active',?,?,?,?,?,?,?)",
            (
                slug,
                kind,
                norm_text,
                (source or "").strip(),
                (evidence or "").strip(),
                commit_val,
                fid or "",
                trust,
                ts,
                ts,
            ),
        )
        self.conn.commit()
        nid = int(cur.lastrowid)
        self.event(slug, "note-add", f"{nid} {kind}")
        return nid

    def notes(self, slug: str, *, all_notes: bool = False) -> list[dict[str, Any]]:
        q = "SELECT * FROM notes WHERE engagement=?" + ("" if all_notes else " AND status='active'")
        return [dict(r) for r in self.conn.execute(q + " ORDER BY id", (slug,))]

    def _active_note(self, slug: str, nid: int) -> dict[str, Any]:
        r = self.conn.execute(
            "SELECT * FROM notes WHERE engagement=? AND id=?", (slug, int(nid))
        ).fetchone()
        if not r:
            raise GateError(f"no note {nid} in {slug}")
        if r["status"] != "active":
            raise GateError(f"note {nid} is already {r['status']}")
        return dict(r)

    def close_note(self, slug: str, nid: int, reason: str) -> None:
        self._require_writable()
        self._active_note(slug, nid)
        if not (reason or "").strip():
            raise GateError("a reason is required")
        self.conn.execute(
            "UPDATE notes SET status='closed', closed_reason=?, updated_at=? WHERE engagement=? AND id=?",
            (reason.strip(), now_iso(), slug, int(nid)),
        )
        self.conn.commit()
        self.event(slug, "note-close", f"{nid}: {reason.strip()}")

    def supersede_note(
        self,
        slug: str,
        nid: int,
        text: str,
        *,
        source: str = "",
        evidence: str = "",
        commit: str = "",
        trust: str = "trusted",
        base_dir: Path | str | None = None,
    ) -> int:
        self._require_writable()
        old = self._active_note(slug, nid)
        new_id = self.add_note(
            slug,
            old["kind"],
            text,
            source=source,
            evidence=evidence or old["evidence"],
            commit=commit or old["commit_sha"],
            fid=old["fid"],
            trust=trust,
            base_dir=base_dir,
            _allow_overview=True,
        )
        self.conn.execute(
            "UPDATE notes SET status='superseded', superseded_by=?, updated_at=? WHERE engagement=? AND id=?",
            (new_id, now_iso(), slug, int(nid)),
        )
        self.conn.commit()
        self.event(slug, "note-supersede", f"{nid} -> {new_id}")
        return new_id

    # ---------- chains ----------
    def next_cid(self, slug: str) -> str:
        nums: list[int] = []
        for c in self.chains(slug):
            try:
                nums.append(int(str(c["cid"]).rsplit("-", 1)[1]))
            except (IndexError, ValueError):
                pass
        return f"CHAIN-{(max(nums) if nums else 0) + 1:02d}"

    def add_chain(
        self,
        slug: str,
        steps: list[str],
        *,
        cid: str | None = None,
        title: str = "",
        goal: str = "",
        impact: str = "",
        precondition_check: str = "",
        confidence: str = "",
        status: str = "proposed",
        trust: str = "trusted",
    ) -> str:
        self._require_writable()
        self._require_engagement(slug)
        if not isinstance(steps, list) or not steps or not all(isinstance(s, str) and s.strip() for s in steps):
            raise GateError("steps must be a non-empty list of non-empty strings")
        conf = (confidence or "").strip().lower()
        if conf not in CONFIDENCES:
            raise GateError(f"confidence must be one of high, medium, low, or empty; got {confidence!r}")
        if status not in CHAIN_STATUSES:
            raise GateError(f"chain status must be one of {', '.join(CHAIN_STATUSES)}; got {status!r}")
        if trust not in TRUST_LABELS:
            raise GateError(f"trust must be one of {', '.join(TRUST_LABELS)}")
        chain_id = cid or self.next_cid(slug)
        # Write-gate parity with validate_record: a cid the exporter would reject
        # (blank or multi-line) must never be stored, since there is no chain
        # delete/repair command and one bad row poisons export/brief for the slug.
        if not isinstance(chain_id, str) or not chain_id.strip() or "\n" in chain_id or "\r" in chain_id:
            raise GateError("chain cid must be a non-empty single-line string")
        try:
            self.conn.execute(
                "INSERT INTO chains("
                "engagement, cid, steps_json, title, goal, impact, precondition_check, confidence, status, trust, created_at"
                ") VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (
                    slug,
                    chain_id,
                    json.dumps([s.strip() for s in steps]),
                    title,
                    goal,
                    impact,
                    precondition_check,
                    conf,
                    status,
                    trust,
                    now_iso(),
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise GateError(f"chain {chain_id} already exists in {slug}") from exc
        self.conn.commit()
        self.event(slug, "chain-add", f"{chain_id}: {title}")
        return chain_id

    def close_chain(self, slug: str, cid: str, *, status: str = "closed", reason: str) -> None:
        self._require_writable()
        if status not in CLOSED_CHAIN_STATUSES:
            raise GateError(f"close status must be one of {', '.join(CLOSED_CHAIN_STATUSES)}")
        row = self.conn.execute(
            "SELECT status FROM chains WHERE engagement=? AND cid=?", (slug, cid)
        ).fetchone()
        if not row:
            raise GateError(f"no chain {cid} in {slug}")
        current_status = row["status"]
        if current_status in CLOSED_CHAIN_STATUSES:
            raise GateError(f"chain {cid} is already {current_status}")
        if not (reason or "").strip():
            raise GateError("a reason is required to close a chain")
        self.conn.execute(
            "UPDATE chains SET status=? WHERE engagement=? AND cid=?",
            (status, slug, cid),
        )
        self.conn.commit()
        self.event(slug, "chain-close", f"{cid}: {status}: {reason.strip()}")

    def chains(self, slug: str) -> list[dict[str, Any]]:
        rows = [
            dict(r)
            for r in self.conn.execute("SELECT * FROM chains WHERE engagement=? ORDER BY id", (slug,))
        ]
        for r in rows:
            r["steps"] = json.loads(r.pop("steps_json"))
        return rows

    # ---------- coverage & jobs ----------
    def upsert_coverage(
        self,
        slug: str,
        *,
        component: str,
        status: str,
        entry_point: str = "",
        surface: str = "",
        harness: str = "",
        model: str = "",
        finding_fids: str = "",
        notes: str = "",
    ) -> None:
        self._require_writable()
        self._require_engagement(slug)
        if not (component or "").strip():
            raise GateError("coverage component is required")
        self.conn.execute(
            "INSERT OR REPLACE INTO coverage_cells("
            "engagement, component, entry_point, surface, harness, model, status, finding_fids, notes, updated_at"
            ") VALUES (?,?,?,?,?,?,?,?,?,?)",
            (slug, component, entry_point, surface, harness, model, status, finding_fids, notes, now_iso()),
        )
        self.conn.commit()
        self.event(slug, "coverage-set", f"{component}/{surface or entry_point}: {status}")

    def coverage(self, slug: str) -> list[dict[str, Any]]:
        return [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM coverage_cells WHERE engagement=? ORDER BY component, surface, harness",
                (slug,),
            )
        ]

    def add_job(self, slug: str, *, kind: str = "worker", command: str = "", status: str = "queued") -> int:
        self._require_writable()
        self._require_engagement(slug)
        ts = now_iso()
        cur = self.conn.execute(
            "INSERT INTO jobs(engagement, kind, command, status, created_at, updated_at) VALUES (?,?,?,?,?,?)",
            (slug, kind, command, status, ts, ts),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def jobs(self, slug: str) -> list[dict[str, Any]]:
        return [
            dict(r)
            for r in self.conn.execute("SELECT * FROM jobs WHERE engagement=? ORDER BY id", (slug,))
        ]

    # ---------- import / export srsmem-record/v1 ----------
    def import_record(self, record: dict[str, Any]) -> str:
        """Hydrate a SQLite store from a validated ``srsmem-record/v1`` dictionary."""
        self._require_writable()
        validate_record(record)
        slug = record["slug"]
        domain = record.get("domain", "security")
        eng = record.get("engagement") or {}
        disclosure = record.get("disclosure") or {}
        meta = {
            "updated_at": record.get("updated_at") or "",
            "final_files": list(disclosure.get("final_files") or []),
            "disclosure_files": list(disclosure.get("disclosure_files") or []),
            "release_files": list(disclosure.get("release_files") or []),
            "tasks": list(record.get("tasks") or []),
        }
        ts = now_iso()
        self.conn.execute(
            "INSERT INTO engagements("
            "slug, domain, title, target, repo, version, commit_sha, local_only, min_trials, meta_json, created_at, updated_at"
            ") VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                slug,
                domain,
                str(eng.get("target") or slug),
                str(eng.get("target") or ""),
                str(eng.get("repo") or ""),
                str(eng.get("version") or ""),
                str(eng.get("commit_sha") or ""),
                1 if eng.get("local_only") else 0,
                DEFAULT_MIN_TRIALS,
                json.dumps(meta, sort_keys=True),
                ts,
                str(record.get("updated_at") or ts),
            ),
        )
        for f in record.get("findings", []):
            cur = self.conn.execute(
                "INSERT INTO findings("
                "engagement, fid, title, severity, status, classification, source, disclosure_ref, trust, created_at, updated_at"
                ") VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (
                    slug,
                    f["fid"],
                    f["title"],
                    norm_severity(f.get("severity")),
                    f["status"],
                    f.get("classification", "unclassified"),
                    f.get("source") or "",
                    f.get("disclosure_ref") or "",
                    f.get("trust", "trusted"),
                    str(record.get("updated_at") or ts),
                    str(record.get("updated_at") or ts),
                ),
            )
            if f.get("check_verdict"):
                self.conn.execute(
                    "INSERT INTO checks(finding_pk, checker, verdict, notes, checked_at) VALUES (?,?,?,?,?)",
                    (cur.lastrowid, "imported", str(f["check_verdict"]), "", str(record.get("updated_at") or ts)),
                )
        for n in record.get("notes", []):
            nts = str(n.get("updated_at") or ts)
            self.conn.execute(
                "INSERT INTO notes("
                "id, engagement, kind, text, status, source, evidence, commit_sha, fid, trust, superseded_by, created_at, updated_at"
                ") VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    int(n["id"]),
                    slug,
                    n["kind"],
                    n["text"],
                    n.get("status", "active"),
                    n.get("source") or "",
                    n.get("evidence") or "",
                    n.get("commit_sha") or "",
                    n.get("fid") or "",
                    n.get("trust", "trusted"),
                    n.get("superseded_by"),
                    nts,
                    nts,
                ),
            )
        for c in record.get("chains", []):
            self.conn.execute(
                "INSERT INTO chains("
                "engagement, cid, steps_json, title, confidence, status, trust, created_at"
                ") VALUES (?,?,?,?,?,?,?,?)",
                (
                    slug,
                    c["cid"],
                    json.dumps(c["steps"]),
                    c.get("title") or "",
                    c.get("confidence") or "",
                    c.get("status", "proposed"),
                    c.get("trust", "trusted"),
                    ts,
                ),
            )
        for cell in record.get("coverage", []):
            self.conn.execute(
                "INSERT OR REPLACE INTO coverage_cells("
                "engagement, component, entry_point, surface, harness, model, status, notes, updated_at"
                ") VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    slug,
                    cell.get("component") or "",
                    cell.get("entry_point") or "",
                    cell.get("surface") or "",
                    cell.get("harness") or "",
                    cell.get("model") or "",
                    cell.get("status") or "",
                    cell.get("notes") or "",
                    ts,
                ),
            )
        for job in record.get("jobs", []):
            self.conn.execute(
                "INSERT INTO jobs(engagement, kind, status, created_at, updated_at) VALUES (?,?,?,?,?)",
                (slug, str(job.get("kind") or "worker"), str(job.get("status") or "queued"), ts, ts),
            )
        for ev in record.get("events", []):
            self.conn.execute(
                "INSERT INTO events(engagement, at, actor, action, detail) VALUES (?,?,?,?,?)",
                (slug, str(ev.get("at") or ""), "imported", str(ev.get("action") or ""), str(ev.get("detail") or "")),
            )
        self.conn.commit()
        return slug

    def export_record(self, slug: str, *, eng_dir: Path | str | None = None) -> dict[str, Any]:
        """Export a validated ``srsmem-record/v1`` dictionary from SQLite state."""
        eng = self._require_engagement(slug)
        domain = eng["domain"]
        meta = json.loads(eng.get("meta_json") or "{}") if eng.get("meta_json") else {}

        findings_out: list[dict[str, Any]] = []
        for f in self.findings(slug):
            item: dict[str, Any] = {
                "fid": f["fid"],
                "title": f["title"],
                "severity": norm_severity(f.get("severity") or "info"),
                "status": f["status"],
                "classification": f.get("classification") or "unclassified",
                "trust": f.get("trust") or "trusted",
            }
            if f.get("source"):
                item["source"] = f["source"]
            chk = self.latest_check(f["pk"])
            if chk and chk.get("verdict"):
                item["check_verdict"] = chk["verdict"]
            if f.get("disclosure_ref"):
                item["disclosure_ref"] = f["disclosure_ref"]
            findings_out.append(item)

        notes_out: list[dict[str, Any]] = []
        for n in self.notes(slug, all_notes=True):
            item = {
                "id": int(n["id"]),
                "kind": n["kind"],
                "status": n.get("status") or "active",
                "text": n["text"],
            }
            if item["status"] == "superseded" and isinstance(n.get("superseded_by"), int) and n["superseded_by"] > 0:
                item["superseded_by"] = int(n["superseded_by"])
            if n.get("source"):
                item["source"] = n["source"]
            if n.get("evidence"):
                item["evidence"] = n["evidence"]
            if n.get("trust") and n["trust"] != "trusted":
                item["trust"] = n["trust"]
            if n.get("updated_at") or n.get("created_at"):
                item["updated_at"] = n.get("updated_at") or n.get("created_at")
            notes_out.append(item)

        chains_out: list[dict[str, Any]] = []
        for c in self.chains(slug):
            item = {
                "cid": c["cid"],
                "steps": list(c["steps"]),
                "title": c.get("title") or "",
                "status": c.get("status") or "proposed",
                "confidence": str(c.get("confidence") or "").lower(),
            }
            if c.get("trust") and c["trust"] != "trusted":
                item["trust"] = c["trust"]
            chains_out.append(item)

        coverage_out = [
            {
                "component": cell.get("component") or "",
                "entry_point": cell.get("entry_point") or "",
                "surface": cell.get("surface") or "",
                "harness": cell.get("harness") or "",
                "model": cell.get("model") or "",
                "status": cell.get("status") or "",
                "notes": cell.get("notes") or "",
            }
            for cell in self.coverage(slug)
        ]

        final_files = set(meta.get("final_files") or [])
        disclosure_files = set(meta.get("disclosure_files") or [])
        release_files = set(meta.get("release_files") or [])
        tasks = set(meta.get("tasks") or [])
        if eng_dir is not None:
            ed = Path(eng_dir)
            final_files.update(_dir_files(ed / "final"))
            disclosure_files.update(_dir_files(ed / "disclosure"))
            release_files.update(_dir_files(ed / "release"))
            tasks.update(_dir_files(ed / "tasks", "*.md"))

        disclosure_obj: dict[str, Any] = {
            "final_files": sorted(final_files),
            "disclosure_files": sorted(disclosure_files),
        }
        if release_files:
            disclosure_obj["release_files"] = sorted(release_files)

        jobs_out = [
            {"id": j["id"], "kind": j.get("kind") or "worker", "status": j.get("status") or "queued"}
            for j in self.jobs(slug)
        ]
        events_out = [
            {"id": r["id"], "at": r["at"] or "", "action": r["action"] or ""}
            for r in self.conn.execute("SELECT id, at, action FROM events WHERE engagement=? ORDER BY id", (slug,))
        ]

        record: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "slug": slug,
        }
        if domain != "security":
            record["domain"] = domain
        if meta.get("updated_at"):
            record["updated_at"] = meta["updated_at"]
        elif eng.get("updated_at"):
            record["updated_at"] = eng["updated_at"]
        record.update(
            {
                "engagement": {
                    "target": eng.get("target") or "",
                    "repo": eng.get("repo") or "",
                    "version": eng.get("version") or "",
                    "commit_sha": eng.get("commit_sha") or "",
                    "local_only": bool(eng.get("local_only")),
                },
                "findings": findings_out,
                "notes": notes_out,
                "chains": chains_out,
                "coverage": coverage_out,
                "disclosure": disclosure_obj,
                "jobs": jobs_out,
                "tasks": sorted(tasks),
            }
        )
        if events_out:
            record["events"] = events_out
        return validate_record(record)
