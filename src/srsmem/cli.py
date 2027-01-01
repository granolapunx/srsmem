"""Command-line interface for srsmem (projection, gated store, and bounded lookups)."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from .brief import DEFAULT_MAX_CHARS, render_brief
from .lookup import (
    find_records,
    format_chains_list,
    format_coverage_list,
    format_findings_list,
    format_notes_list,
    show_item,
)
from .record import (
    DOMAINS,
    SLUG_RE,
    RecordError,
    brief_sha256,
    canonical_record_sha256,
    file_sha256,
    load_record,
)
from .results import load_summary, render_summary
from .store import (
    CHECK_VERDICTS,
    DEFAULT_MIN_TRIALS,
    GateError,
    Store,
)


def _default_root() -> str:
    return os.environ.get("SRSMEM_ROOT", "records")


def _paths(args: argparse.Namespace, slug: str) -> tuple[Path, Path]:
    if getattr(args, "db", None):
        db = Path(args.db)
        return db.parent, db
    eng_dir = Path(args.root) / slug
    return eng_dir, eng_dir / "store.sqlite"


def _validate_slug(slug: str) -> None:
    if not isinstance(slug, str) or not SLUG_RE.match(slug) or "\n" in slug or "\r" in slug:
        raise GateError(f"slug {slug!r} must match {SLUG_RE.pattern}")


def _open_store(args: argparse.Namespace, slug: str, *, readonly: bool = False) -> tuple[Store, Path]:
    _validate_slug(slug)
    eng_dir, db = _paths(args, slug)
    return Store(db, readonly=readonly), eng_dir


def _is_record_path(target: str) -> bool:
    p = Path(target)
    return p.is_file() or target.endswith(".json") or os.sep in target or (os.altsep is not None and os.altsep in target)


def _maybe_log_lookup(args: argparse.Namespace, slug: str, command: str, query: str) -> bool:
    """Return True if a reason was supplied (so the store must be opened writable)."""
    return bool(getattr(args, "reason", None))


def _print_json(obj: Any) -> None:
    print(json.dumps(obj, indent=2, sort_keys=True, default=str))


# ---------------- projection & evaluation ----------------
def _cmd_brief(args: argparse.Namespace) -> int:
    target = args.record
    if _is_record_path(target):
        record = load_record(target)
    else:
        with _open_store(args, target, readonly=True)[0] as store:
            eng_dir, _ = _paths(args, target)
            record = store.export_record(target, eng_dir=eng_dir if eng_dir.is_dir() else None)
    text = render_brief(record, max_chars=args.max_chars)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    if args.sha256:
        print(brief_sha256(text))
    return 0


def _cmd_hash(args: argparse.Namespace) -> int:
    target = args.record
    if _is_record_path(target):
        record = load_record(target)
        out = {
            "canonical_record_sha256": canonical_record_sha256(record),
            "record_file_sha256": file_sha256(target),
        }
    else:
        eng_dir, _ = _paths(args, target)
        with _open_store(args, target, readonly=True)[0] as store:
            record = store.export_record(target, eng_dir=eng_dir if eng_dir.is_dir() else None)
        out = {"canonical_record_sha256": canonical_record_sha256(record)}
    if args.brief:
        out["brief_file_sha256"] = file_sha256(args.brief)
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


def _cmd_results(args: argparse.Namespace) -> int:
    data = load_summary(args.summary)
    text = render_summary(data)
    if args.check:
        existing = Path(args.check).read_text(encoding="utf-8")
        if existing != text:
            sys.stderr.write(f"results Markdown is out of date: {args.check}\n")
            return 1
        print(f"results Markdown matches generated output: {args.check}")
        return 0
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


# ---------------- store lifecycle & import/export ----------------
def _cmd_init(args: argparse.Namespace) -> int:
    store, eng_dir = _open_store(args, args.slug, readonly=False)
    with store:
        eng_dir.mkdir(parents=True, exist_ok=True)
        store.init_engagement(
            args.slug,
            domain=args.domain,
            title=args.title or args.slug,
            target=args.target or args.title or args.slug,
            repo=args.repo or "",
            version=args.version or "",
            commit=args.commit or "",
            local_only=bool(args.local_only),
            min_trials=args.min_trials,
            notes=args.notes or "",
        )
    print(f"initialized {args.slug} (domain={args.domain}) at {store.path}")
    return 0


def _cmd_import_record(args: argparse.Namespace) -> int:
    record = load_record(args.record)
    slug = record["slug"]
    store, eng_dir = _open_store(args, slug, readonly=False)
    with store:
        if store.engagement(slug):
            raise GateError(f"engagement {slug!r} already exists at {store.path}")
        store.import_record(record)
    print(f"imported {slug} into {store.path}")
    return 0


def _cmd_export(args: argparse.Namespace) -> int:
    store, eng_dir = _open_store(args, args.slug, readonly=True)
    with store:
        record = store.export_record(args.slug, eng_dir=eng_dir if eng_dir.is_dir() else None)
    rendered = json.dumps(record, indent=2, ensure_ascii=False) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(rendered, encoding="utf-8")
        print(f"exported {args.slug} -> {out}")
    else:
        sys.stdout.write(rendered)
    return 0


# ---------------- claims / findings & gates ----------------
_FINDING_OPTS = (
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
)


def _collect_finding_fields(args: argparse.Namespace) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    for opt in _FINDING_OPTS:
        val = getattr(args, opt, None)
        if val is not None:
            fields[opt] = val
    return fields


def _cmd_add_finding(args: argparse.Namespace) -> int:
    store, _ = _open_store(args, args.slug, readonly=False)
    with store:
        fields = _collect_finding_fields(args)
        if args.fid:
            fields["fid"] = args.fid
        if args.prefix:
            fields["prefix"] = args.prefix
        fid = store.add_finding(args.slug, **fields)
    print(fid)
    return 0


def _cmd_update_finding(args: argparse.Namespace) -> int:
    store, _ = _open_store(args, args.slug, readonly=False)
    with store:
        fields = _collect_finding_fields(args)
        if args.status is not None:
            fields["status"] = args.status
        store.update_finding(args.slug, args.fid, **fields)
    print(f"updated {args.fid}")
    return 0


def _cmd_add_trial(args: argparse.Namespace) -> int:
    store, _ = _open_store(args, args.slug, readonly=False)
    with store:
        added = store.add_trial(
            args.slug,
            args.fid,
            group_name=args.group,
            trial=args.trial,
            result=args.result,
            method=args.method or "",
            evidence_path=args.evidence_path or "",
            evidence_text=args.evidence_text or "",
        )
    print("added" if added else "duplicate")
    return 0


def _cmd_check_record(args: argparse.Namespace) -> int:
    store, _ = _open_store(args, args.slug, readonly=False)
    with store:
        cid = store.add_check(
            args.slug,
            args.fid,
            checker=args.checker,
            verdict=args.verdict,
            notes=args.notes or "",
        )
    print(cid)
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    store, eng_dir = _open_store(args, args.slug, readonly=True)
    with store:
        res = store.validate(args.slug, args.fid, target=args.target, base_dir=eng_dir)
    _print_json(res)
    return 0 if res["ok"] else 1


def _cmd_promote(args: argparse.Namespace) -> int:
    store, eng_dir = _open_store(args, args.slug, readonly=False)
    with store:
        res = store.promote(args.slug, args.fid, args.to, base_dir=eng_dir)
    print(f"promoted {args.fid} -> {args.to}")
    _print_json(res["metrics"])
    return 0


def _cmd_reject(args: argparse.Namespace) -> int:
    store, eng_dir = _open_store(args, args.slug, readonly=False)
    with store:
        nid = store.reject(
            args.slug,
            args.fid,
            reason=args.reason,
            evidence=args.evidence,
            commit=args.commit or "",
            base_dir=eng_dir,
        )
    print(f"rejected {args.fid} (note {nid})")
    return 0


def _cmd_reopen(args: argparse.Namespace) -> int:
    store, _ = _open_store(args, args.slug, readonly=False)
    with store:
        store.reopen(args.slug, args.fid, reason=args.reason)
    print(f"reopened {args.fid}")
    return 0


# ---------------- notes ----------------
def _cmd_note_add(args: argparse.Namespace) -> int:
    store, eng_dir = _open_store(args, args.slug, readonly=False)
    with store:
        nid = store.add_note(
            args.slug,
            args.kind,
            args.text,
            source=args.source or "",
            evidence=args.evidence or "",
            commit=args.commit or "",
            fid=args.fid or "",
            trust=args.trust,
            base_dir=eng_dir,
        )
    print(nid)
    return 0


def _cmd_note_replace(args: argparse.Namespace) -> int:
    store, eng_dir = _open_store(args, args.slug, readonly=False)
    with store:
        nid = store.supersede_note(
            args.slug,
            args.id,
            args.text,
            source=args.source or "",
            evidence=args.evidence or "",
            commit=args.commit or "",
            trust=args.trust,
            base_dir=eng_dir,
        )
    print(nid)
    return 0


def _cmd_note_close(args: argparse.Namespace) -> int:
    store, _ = _open_store(args, args.slug, readonly=False)
    with store:
        store.close_note(args.slug, args.id, args.reason)
    print(f"closed note {args.id}")
    return 0


def _cmd_note_list(args: argparse.Namespace) -> int:
    log = _maybe_log_lookup(args, args.slug, "note-list", "")
    store, _ = _open_store(args, args.slug, readonly=not log)
    with store:
        if log:
            store.log_lookup(args.slug, "note-list", "all" if args.all else "active", args.reason)
        sys.stdout.write(format_notes_list(store, args.slug, all_notes=args.all, as_json=args.json))
    return 0


# ---------------- chains & coverage ----------------
def _cmd_chain_add(args: argparse.Namespace) -> int:
    store, _ = _open_store(args, args.slug, readonly=False)
    steps = [s.strip() for s in args.steps.split(",") if s.strip()]
    with store:
        cid = store.add_chain(
            args.slug,
            steps,
            cid=args.cid,
            title=args.title or "",
            goal=args.goal or "",
            impact=args.impact or "",
            precondition_check=args.precondition_check or "",
            confidence=args.confidence or "",
            status=args.status,
            trust=args.trust,
        )
    print(cid)
    return 0


def _cmd_chain_close(args: argparse.Namespace) -> int:
    store, _ = _open_store(args, args.slug, readonly=False)
    with store:
        store.close_chain(args.slug, args.cid, status=args.status, reason=args.reason)
    print(f"closed {args.cid} ({args.status})")
    return 0


def _cmd_chain_list(args: argparse.Namespace) -> int:
    log = _maybe_log_lookup(args, args.slug, "chain-list", "")
    store, _ = _open_store(args, args.slug, readonly=not log)
    with store:
        if log:
            store.log_lookup(args.slug, "chain-list", "", args.reason)
        sys.stdout.write(format_chains_list(store, args.slug, as_json=args.json))
    return 0


def _cmd_coverage(args: argparse.Namespace) -> int:
    if args.set:
        if not args.component or not args.status:
            raise GateError("--set requires --component and --status")
        store, _ = _open_store(args, args.slug, readonly=False)
        with store:
            store.upsert_coverage(
                args.slug,
                component=args.component,
                entry_point=args.entry_point or "",
                surface=args.surface or "",
                harness=args.harness or "",
                model=args.model or "",
                status=args.status,
                finding_fids=args.finding_fids or "",
                notes=args.notes or "",
            )
            sys.stdout.write(format_coverage_list(store, args.slug, as_json=args.json))
        return 0
    log = _maybe_log_lookup(args, args.slug, "coverage", "")
    store, _ = _open_store(args, args.slug, readonly=not log)
    with store:
        if log:
            store.log_lookup(args.slug, "coverage", "", args.reason)
        sys.stdout.write(format_coverage_list(store, args.slug, as_json=args.json))
    return 0


# ---------------- bounded lookups ----------------
def _cmd_find(args: argparse.Namespace) -> int:
    query = " ".join(args.words)
    log = _maybe_log_lookup(args, args.slug, "find", query)
    store, _ = _open_store(args, args.slug, readonly=not log)
    with store:
        if log:
            store.log_lookup(args.slug, "find", query, args.reason)
        sys.stdout.write(find_records(store, args.slug, query, limit=args.limit, width=args.width))
    return 0


def _cmd_show(args: argparse.Namespace) -> int:
    log = _maybe_log_lookup(args, args.slug, "show", args.id)
    store, _ = _open_store(args, args.slug, readonly=not log)
    with store:
        if log:
            store.log_lookup(args.slug, "show", args.id, args.reason)
        _print_json(show_item(store, args.slug, args.id))
    return 0


def _cmd_list(args: argparse.Namespace) -> int:
    log = _maybe_log_lookup(args, args.slug, "list", args.status or "")
    store, _ = _open_store(args, args.slug, readonly=not log)
    with store:
        if log:
            store.log_lookup(args.slug, "list", args.status or "", args.reason)
        sys.stdout.write(format_findings_list(store, args.slug, status=args.status, as_json=args.json))
    return 0


def _cmd_lookups(args: argparse.Namespace) -> int:
    store, _ = _open_store(args, args.slug, readonly=True)
    with store:
        rows = store.lookups(args.slug)
    if args.json:
        _print_json(rows)
        return 0
    if not rows:
        print("no logged lookups")
        return 0
    for r in rows:
        print(f"{r['id']:>3} {r['at']} {r['command']:<10} query={r['query']!r} reason={r['reason']!r}")
    return 0


def _add_finding_args(parser: argparse.ArgumentParser) -> None:
    for opt in _FINDING_OPTS:
        parser.add_argument("--" + opt.replace("_", "-"))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="srsmem",
        description="State-grounded current-state briefs, gated record store, and bounded lookups.",
    )
    p.add_argument("--root", default=_default_root(), help="records root directory (default: ./records or $SRSMEM_ROOT)")
    p.add_argument("--db", help="explicit SQLite database path (overrides --root/<slug>/store.sqlite)")
    sub = p.add_subparsers(dest="command", required=True)

    brief = sub.add_parser("brief", help="project a JSON record or store slug to a current-state brief")
    brief.add_argument("record", help="path to a record JSON file or store slug")
    brief.add_argument("--out", help="write brief to this path instead of stdout")
    brief.add_argument("--max-chars", type=int, default=DEFAULT_MAX_CHARS,
                       help=f"overflow notice target (default {DEFAULT_MAX_CHARS})")
    brief.add_argument("--sha256", action="store_true", help="print the brief SHA-256 after output")
    brief.set_defaults(func=_cmd_brief)

    h = sub.add_parser("hash", help="print canonical record and file SHA-256 values")
    h.add_argument("record", help="path to a record JSON file or store slug")
    h.add_argument("--brief", help="also hash this brief file")
    h.set_defaults(func=_cmd_hash)

    res = sub.add_parser("results", help="render evaluation Markdown from the summary JSON")
    res.add_argument("summary", help="path to results summary JSON")
    res.add_argument("--out", help="write generated Markdown to this path")
    res.add_argument("--check", help="exit nonzero if this Markdown file is out of date")
    res.set_defaults(func=_cmd_results)

    init = sub.add_parser("init", help="initialize a gated SQLite record store")
    init.add_argument("slug")
    init.add_argument("--domain", default="security", choices=DOMAINS)
    init.add_argument("--title")
    init.add_argument("--target")
    init.add_argument("--repo")
    init.add_argument("--version")
    init.add_argument("--commit")
    init.add_argument("--min-trials", type=int, default=DEFAULT_MIN_TRIALS)
    init.add_argument("--local-only", action="store_true")
    init.add_argument("--notes")
    init.set_defaults(func=_cmd_init)

    imp = sub.add_parser("import-record", help="hydrate a SQLite store from a srsmem-record/v1 JSON file")
    imp.add_argument("record")
    imp.set_defaults(func=_cmd_import_record)

    exp = sub.add_parser("export", help="export a store slug to validated srsmem-record/v1 JSON")
    exp.add_argument("slug")
    exp.add_argument("--out")
    exp.set_defaults(func=_cmd_export)

    for name in ("add-finding", "add-claim"):
        af = sub.add_parser(name, help="add a claim/finding at its initial unverified status")
        af.add_argument("slug")
        af.add_argument("--fid")
        af.add_argument("--prefix")
        _add_finding_args(af)
        af.set_defaults(func=_cmd_add_finding)

    for name in ("update-finding", "update-claim"):
        uf = sub.add_parser(name, help="update metadata/evidence fields on a claim/finding (status edits forbidden)")
        uf.add_argument("slug")
        uf.add_argument("fid")
        uf.add_argument("--status", help="forbidden; use promote/reject/reopen")
        _add_finding_args(uf)
        uf.set_defaults(func=_cmd_update_finding)

    tr = sub.add_parser("add-trial", help="record a verification/test/benchmark trial")
    tr.add_argument("slug")
    tr.add_argument("fid")
    tr.add_argument("--group", default="default")
    tr.add_argument("--trial", type=int, required=True)
    tr.add_argument("--result", required=True)
    tr.add_argument("--method")
    tr.add_argument("--evidence-path")
    tr.add_argument("--evidence-text")
    tr.set_defaults(func=_cmd_add_trial)

    ck = sub.add_parser("check-record", help="record an independent checker/reviewer verdict")
    ck.add_argument("slug")
    ck.add_argument("fid")
    ck.add_argument("--verdict", required=True, choices=CHECK_VERDICTS)
    ck.add_argument("--checker", default="independent")
    ck.add_argument("--notes")
    ck.set_defaults(func=_cmd_check_record)

    val = sub.add_parser("validate", help="evaluate deterministic promotion gates for a claim/finding")
    val.add_argument("slug")
    val.add_argument("fid")
    val.add_argument("--target")
    val.set_defaults(func=_cmd_validate)

    pr = sub.add_parser("promote", help="advance a claim/finding through deterministic gates")
    pr.add_argument("slug")
    pr.add_argument("fid")
    pr.add_argument("to")
    pr.set_defaults(func=_cmd_promote)

    rj = sub.add_parser("reject", help="reject a claim/finding and record a linked dead_end note")
    rj.add_argument("slug")
    rj.add_argument("fid")
    rj.add_argument("--reason", required=True)
    rj.add_argument("--evidence", required=True)
    rj.add_argument("--commit")
    rj.set_defaults(func=_cmd_reject)

    ro = sub.add_parser("reopen", help="reopen a rejected claim/finding and close its dead_end notes")
    ro.add_argument("slug")
    ro.add_argument("fid")
    ro.add_argument("--reason", required=True)
    ro.set_defaults(func=_cmd_reopen)

    note = sub.add_parser("note", help="manage durable notes (decisions, constraints, corrections, overview, dead ends)")
    nsub = note.add_subparsers(dest="note_cmd", required=True)
    na = nsub.add_parser("add", help="add a note")
    na.add_argument("slug")
    na.add_argument("--kind", required=True)
    na.add_argument("--text", required=True)
    na.add_argument("--source")
    na.add_argument("--evidence")
    na.add_argument("--commit")
    na.add_argument("--fid")
    na.add_argument("--trust", default="trusted")
    na.set_defaults(func=_cmd_note_add)

    nr = nsub.add_parser("replace", help="supersede an active note while preserving audit history")
    nr.add_argument("slug")
    nr.add_argument("id", type=int)
    nr.add_argument("--text", required=True)
    nr.add_argument("--source")
    nr.add_argument("--evidence")
    nr.add_argument("--commit")
    nr.add_argument("--trust", default="trusted")
    nr.set_defaults(func=_cmd_note_replace)

    nc = nsub.add_parser("close", help="close an active note with a reason")
    nc.add_argument("slug")
    nc.add_argument("id", type=int)
    nc.add_argument("--reason", required=True)
    nc.set_defaults(func=_cmd_note_close)

    nl = nsub.add_parser("list", help="list notes")
    nl.add_argument("slug")
    nl.add_argument("--all", action="store_true")
    nl.add_argument("--json", action="store_true")
    nl.add_argument("--reason", help="log why this lookup was performed")
    nl.set_defaults(func=_cmd_note_list)

    chain = sub.add_parser("chain", help="manage dependency/composition chains")
    csub = chain.add_subparsers(dest="chain_cmd", required=True)
    ca = csub.add_parser("add", help="add a chain")
    ca.add_argument("slug")
    ca.add_argument("--cid")
    ca.add_argument("--steps", required=True, help="comma-separated steps")
    ca.add_argument("--title")
    ca.add_argument("--goal")
    ca.add_argument("--impact")
    ca.add_argument("--precondition-check")
    ca.add_argument("--confidence", default="")
    ca.add_argument("--status", default="proposed")
    ca.add_argument("--trust", default="trusted")
    ca.set_defaults(func=_cmd_chain_add)

    cc = csub.add_parser("close", help="close/refute/reject a chain with a reason")
    cc.add_argument("slug")
    cc.add_argument("cid")
    cc.add_argument("--status", default="closed")
    cc.add_argument("--reason", required=True)
    cc.set_defaults(func=_cmd_chain_close)

    cl = csub.add_parser("list", help="list chains")
    cl.add_argument("slug")
    cl.add_argument("--json", action="store_true")
    cl.add_argument("--reason")
    cl.set_defaults(func=_cmd_chain_list)

    cl_top = sub.add_parser("chain-list", help="list chains (bounded lookup alias)")
    cl_top.add_argument("slug")
    cl_top.add_argument("--json", action="store_true")
    cl_top.add_argument("--reason")
    cl_top.set_defaults(func=_cmd_chain_list)

    cov = sub.add_parser("coverage", help="show or update coverage matrix cells")
    cov.add_argument("slug")
    cov.add_argument("--set", action="store_true")
    cov.add_argument("--component")
    cov.add_argument("--entry-point")
    cov.add_argument("--surface")
    cov.add_argument("--harness")
    cov.add_argument("--model")
    cov.add_argument("--status")
    cov.add_argument("--finding-fids")
    cov.add_argument("--notes")
    cov.add_argument("--json", action="store_true")
    cov.add_argument("--reason")
    cov.set_defaults(func=_cmd_coverage)

    fd = sub.add_parser("find", help="bounded read-only word search over one record store")
    fd.add_argument("slug")
    fd.add_argument("words", nargs="+")
    fd.add_argument("--limit", type=int, default=6)
    fd.add_argument("--width", type=int, default=220)
    fd.add_argument("--reason", help="log why this lookup was performed")
    fd.set_defaults(func=_cmd_find)

    sh = sub.add_parser("show", help="show one finding, chain, or note as JSON")
    sh.add_argument("slug")
    sh.add_argument("id")
    sh.add_argument("--reason", help="log why this lookup was performed")
    sh.set_defaults(func=_cmd_show)

    ls = sub.add_parser("list", help="list claims/findings in one store")
    ls.add_argument("slug")
    ls.add_argument("--status")
    ls.add_argument("--json", action="store_true")
    ls.add_argument("--reason", help="log why this lookup was performed")
    ls.set_defaults(func=_cmd_list)

    lu = sub.add_parser("lookups", help="inspect logged lookup reasons")
    lu.add_argument("slug")
    lu.add_argument("--json", action="store_true")
    lu.set_defaults(func=_cmd_lookups)

    return p


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (RecordError, ValueError, OSError) as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 2


if __name__ == "__main__":
    sys.exit(main())
