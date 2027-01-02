"""Stdlib-safe OpenInference / OpenTelemetry telemetry adapter for srsmem.

The module deliberately imports only the Python standard library and local
``srsmem`` modules at import time.  Phoenix/OpenTelemetry are loaded lazily by
``configure_phoenix_tracer`` so ``srsmem`` keeps zero required third-party
runtime dependencies.
"""
from __future__ import annotations

import contextlib
import contextvars
import math
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .brief import DEFAULT_MAX_CHARS, render_brief
from .lookup import find_records
from .store import Store

__all__ = [
    "InMemorySpanRecorder",
    "RecordedSpan",
    "TracedStore",
    "configure_phoenix_tracer",
]

_SPAN_KIND_ATTR = "openinference.span.kind"


def _scrub_surrogates(text: str) -> str:
    """Replace lone UTF-16 surrogates with U+FFFD so UTF-8 encoding is safe."""
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return "".join(
            "\ufffd" if 0xD800 <= ord(ch) <= 0xDFFF else ch for ch in text
        )
    return text


def _sanitize_attr_value(value: Any, *, max_chars: int = 4096) -> Any:
    """Coerce an attribute value to a strict-JSON/OTel-safe scalar.

    Booleans, integers, and finite floats are preserved.  Non-finite floats
    and all other objects are converted to strings, lone UTF-16 surrogates are
    scrubbed, and strings are clamped to ``max(64, int(max_chars))`` chars.
    """
    limit = max(64, int(max_chars))
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if math.isfinite(value):
            return value
        value = str(value)
    elif isinstance(value, str):
        pass
    else:
        value = str(value)
    value = _scrub_surrogates(value)
    if len(value) > limit:
        value = value[:limit]
    return value


def _coerce_status(status: Any, description: Any = None) -> tuple[str, str]:
    """Map strings, OpenTelemetry Status, and StatusCode objects to a code."""
    message = "" if description is None else str(description)
    if status is None:
        return "UNSET", message
    if isinstance(status, str):
        code = status.strip().upper()
        if code not in ("OK", "ERROR", "UNSET"):
            code = "ERROR" if "ERR" in code else code
        return code, message
    if isinstance(status, int):
        if status == 2:
            return "ERROR", message
        if status == 1:
            return "OK", message
        return "UNSET", message
    inner = getattr(status, "status_code", None)
    if inner is not None and inner is not status:
        if description is None:
            message = str(getattr(status, "description", "") or "")
        return _coerce_status(inner, message or None)
    if description is None:
        desc = getattr(status, "description", None)
        if desc:
            message = str(desc)
    name = getattr(status, "name", None)
    if isinstance(name, str):
        return _coerce_status(name, message or None)
    value = getattr(status, "value", None)
    if isinstance(value, int):
        if value == 2:
            return "ERROR", message
        if value == 1:
            return "OK", message
        return "UNSET", message
    return _coerce_status(str(status), message or None)


@dataclass
class RecordedSpan:
    """In-memory representation of an OpenInference-compatible span."""

    name: str
    span_id: str = field(default_factory=lambda: uuid.uuid4().hex[:16])
    parent_span_id: str | None = None
    attributes: dict[str, Any] = field(default_factory=dict)
    status_code: str = "OK"
    status_message: str = ""
    exceptions: list[Any] = field(default_factory=list)
    start_ns: int = field(default_factory=time.time_ns)
    end_ns: int = field(default_factory=time.time_ns)

    def set_attribute(self, key: str, value: Any) -> "RecordedSpan":
        self.attributes[str(key)] = value
        return self

    def record_exception(self, exception: Any, *args: Any, **kwargs: Any) -> "RecordedSpan":
        if isinstance(exception, BaseException):
            self.exceptions.append(
                {
                    "type": type(exception).__name__,
                    "message": str(exception),
                    "exception.type": f"{type(exception).__module__}.{type(exception).__name__}",
                    "exception.message": str(exception),
                }
            )
        else:
            self.exceptions.append({"message": str(exception)})
        return self

    def set_status(self, status: Any, description: Any = None) -> "RecordedSpan":
        code, message = _coerce_status(status, description)
        self.status_code = code
        if message:
            self.status_message = message
        elif description is not None:
            self.status_message = ""
        return self


class InMemorySpanRecorder:
    """Tracer-like recorder with ContextVar nesting and deterministic spans."""

    def __init__(self) -> None:
        self.spans: list[RecordedSpan] = []
        self._current_span: contextvars.ContextVar[RecordedSpan | None] = (
            contextvars.ContextVar(
                f"srsmem_current_span_{id(self)}", default=None
            )
        )

    def get_current_span(self) -> RecordedSpan | None:
        return self._current_span.get()

    @contextlib.contextmanager
    def start_as_current_span(self, name: str, *, attributes: dict[str, Any] | None = None, **_kwargs: Any):
        parent = self._current_span.get()
        span = RecordedSpan(
            name=str(name),
            parent_span_id=parent.span_id if parent is not None else None,
        )
        if attributes:
            for key, value in attributes.items():
                span.set_attribute(key, value)
        self.spans.append(span)
        token = self._current_span.set(span)
        try:
            yield span
        finally:
            span.end_ns = time.time_ns()
            self._current_span.reset(token)

    def to_openinference_dicts(self) -> list[dict[str, Any]]:
        return [
            {
                "name": span.name,
                "span_id": span.span_id,
                "parent_span_id": span.parent_span_id,
                "attributes": dict(span.attributes),
                "status_code": span.status_code,
                "status_message": span.status_message,
                "exceptions": list(span.exceptions),
                "start_ns": span.start_ns,
                "end_ns": span.end_ns,
            }
            for span in self.spans
        ]


def configure_phoenix_tracer(
    *,
    project_name: str = "srsmem-agent-demo",
    endpoint: str | None = None,
    tracer_provider: Any = None,
) -> Any:
    """Return an OpenTelemetry tracer, lazily configuring Phoenix if present."""
    if tracer_provider is not None:
        return tracer_provider.get_tracer("srsmem")
    register = None
    try:
        from phoenix.otel import register as _register  # type: ignore[import-not-found]

        register = _register
    except ImportError:
        register = None
    if register is not None:
        kwargs: dict[str, Any] = {"project_name": project_name}
        if endpoint is not None:
            kwargs["endpoint"] = endpoint
        provider = register(**kwargs)
        return provider.get_tracer("srsmem")
    try:
        from opentelemetry import trace  # type: ignore[import-not-found]
    except ImportError:
        trace = None
    if trace is not None:
        return trace.get_tracer("srsmem")
    raise RuntimeError(
        "OpenInference/Phoenix telemetry requires optional dependencies; "
        "install with: pip install 'srsmem[phoenix]'"
    )


def _set_span_attribute(span: Any, key: str, value: Any) -> None:
    setter = getattr(span, "set_attribute", None)
    if callable(setter):
        try:
            setter(key, value)
            return
        except (AttributeError, TypeError):
            pass
    attributes = getattr(span, "attributes", None)
    if isinstance(attributes, dict):
        attributes[key] = value


def _set_span_status(span: Any, code: str, message: str = "") -> None:
    setter = getattr(span, "set_status", None)
    if not callable(setter):
        return
    if isinstance(span, RecordedSpan):
        setter(code, message)
        return
    try:
        from opentelemetry.trace import Status, StatusCode  # type: ignore[import-not-found]
    except ImportError:
        Status = None  # type: ignore[assignment]
        StatusCode = None  # type: ignore[assignment]
    if Status is not None and StatusCode is not None:
        sc = StatusCode.ERROR if code == "ERROR" else StatusCode.OK
        try:
            setter(Status(sc, message))
            return
        except TypeError:
            pass
    try:
        setter(code, message)
    except TypeError:
        try:
            setter(code)
        except Exception:
            pass
    except Exception:
        pass


def _record_span_exception(span: Any, exc: BaseException) -> None:
    recorder = getattr(span, "record_exception", None)
    if callable(recorder):
        try:
            recorder(exc)
            return
        except Exception:
            pass
    exceptions = getattr(span, "exceptions", None)
    if isinstance(exceptions, list):
        exceptions.append(
            {"type": type(exc).__name__, "message": str(exc)}
        )


class TracedStore:
    """Wrap a Store with OpenInference CHAIN/TOOL/RETRIEVER spans."""

    def __init__(self, store: Store, *, tracer: Any, max_attr_chars: int = 4096) -> None:
        self.store = store
        self.tracer = tracer
        self.max_attr_chars = max_attr_chars

    def __getattr__(self, name: str) -> Any:
        return getattr(self.store, name)

    # ---------- attribute / status helpers ----------
    def _attr(self, span: Any, key: str, value: Any) -> None:
        _set_span_attribute(
            span,
            key,
            _sanitize_attr_value(value, max_chars=self.max_attr_chars),
        )

    def _fail(self, span: Any, exc: BaseException) -> None:
        self._attr(span, "srsmem.gate_passed", False)
        self._attr(span, "srsmem.gate_error", str(exc))
        _record_span_exception(span, exc)
        _set_span_status(span, "ERROR", str(exc))

    # ---------- CHAIN step spans ----------
    @contextlib.contextmanager
    def step_span(
        self,
        name: str,
        *,
        session_id: str = "",
        input_value: str = "",
    ):
        with self.tracer.start_as_current_span(name) as span:
            self._attr(span, _SPAN_KIND_ATTR, "CHAIN")
            if session_id:
                self._attr(span, "session.id", session_id)
            if input_value:
                self._attr(span, "input.value", input_value)
            try:
                yield span
            except BaseException as exc:
                _record_span_exception(span, exc)
                _set_span_status(span, "ERROR", str(exc))
                raise

    def set_span_output(self, span: Any, output_value: Any) -> None:
        self._attr(span, "output.value", output_value)

    # ---------- generic TOOL wrapper ----------
    @contextlib.contextmanager
    def _tool_span(self, tool_name: str, attributes: dict[str, Any]):
        with self.tracer.start_as_current_span(tool_name) as span:
            self._attr(span, _SPAN_KIND_ATTR, "TOOL")
            self._attr(span, "tool.name", tool_name)
            for key, value in attributes.items():
                if value is not None:
                    self._attr(span, key, value)
            try:
                yield span
            except BaseException as exc:
                self._fail(span, exc)
                raise

    # ---------- TOOL wrappers ----------
    def init_engagement(self, slug: str, **kwargs: Any) -> Any:
        attrs: dict[str, Any] = {"srsmem.slug": slug}
        if kwargs.get("domain"):
            attrs["srsmem.domain"] = kwargs["domain"]
        with self._tool_span("srsmem.init_engagement", attrs) as span:
            result = self.store.init_engagement(slug, **kwargs)
            domain = (
                result.get("domain")
                if isinstance(result, dict)
                else kwargs.get("domain", "security")
            )
            self._attr(span, "srsmem.domain", domain or kwargs.get("domain", "security"))
            return result

    def add_finding(self, slug: str, **fields: Any) -> str:
        attrs: dict[str, Any] = {"srsmem.slug": slug}
        if fields.get("fid"):
            attrs["srsmem.fid"] = fields["fid"]
        with self._tool_span("srsmem.add_finding", attrs) as span:
            fid = self.store.add_finding(slug, **fields)
            self._attr(span, "srsmem.fid", fid)
            self._attr(span, "output.value", fid)
            return fid

    def add_trial(
        self,
        slug: str,
        fid: str,
        *,
        group_name: str,
        trial: int,
        result: str,
        **kwargs: Any,
    ) -> bool:
        attrs = {"srsmem.slug": slug, "srsmem.fid": fid}
        with self._tool_span("srsmem.add_trial", attrs) as span:
            added = self.store.add_trial(
                slug,
                fid,
                group_name=group_name,
                trial=trial,
                result=result,
                **kwargs,
            )
            self._attr(span, "srsmem.trial_added", bool(added))
            return added

    def add_note(self, slug: str, kind: str, text: str, **kwargs: Any) -> int:
        attrs = {"srsmem.slug": slug, "srsmem.note_kind": kind}
        with self._tool_span("srsmem.add_note", attrs) as span:
            note_id = self.store.add_note(slug, kind, text, **kwargs)
            self._attr(span, "srsmem.note_id", note_id)
            return note_id

    def supersede_note(self, slug: str, nid: int, text: str, **kwargs: Any) -> int:
        attrs = {"srsmem.slug": slug, "srsmem.old_note_id": nid}
        with self._tool_span("srsmem.supersede_note", attrs) as span:
            note_id = self.store.supersede_note(slug, nid, text, **kwargs)
            self._attr(span, "srsmem.note_id", note_id)
            return note_id

    def promote(self, slug: str, fid: str, to: str, **kwargs: Any) -> Any:
        attrs = {
            "srsmem.slug": slug,
            "srsmem.fid": fid,
            "srsmem.target_status": to,
        }
        with self._tool_span("srsmem.promote", attrs) as span:
            result = self.store.promote(slug, fid, to, **kwargs)
            self._attr(span, "srsmem.gate_passed", True)
            return result

    # ---------- RETRIEVER wrappers ----------
    def project_brief(
        self,
        slug: str,
        *,
        eng_dir: Path | str | None = None,
        max_chars: int = DEFAULT_MAX_CHARS,
    ) -> str:
        with self.tracer.start_as_current_span("srsmem.project_brief") as span:
            self._attr(span, _SPAN_KIND_ATTR, "RETRIEVER")
            self._attr(span, "srsmem.slug", slug)
            self._attr(span, "srsmem.max_chars", max_chars)
            self._attr(span, "input.value", slug)
            try:
                record = self.store.export_record(slug, eng_dir=eng_dir)
                brief = render_brief(record, max_chars=max_chars)
                self._attr(span, "srsmem.brief_chars", len(brief))
                self._attr(span, "output.value", brief)
                return brief
            except BaseException as exc:
                self._fail(span, exc)
                raise

    def readonly_find(
        self,
        slug: str,
        query: str,
        *,
        limit: int = 6,
        width: int = 220,
    ) -> str:
        with self.tracer.start_as_current_span("srsmem.readonly_find") as span:
            self._attr(span, _SPAN_KIND_ATTR, "RETRIEVER")
            self._attr(span, "srsmem.slug", slug)
            self._attr(span, "srsmem.readonly", True)
            self._attr(span, "input.value", query)
            try:
                with Store(self.store.path, readonly=True) as ro_store:
                    result = find_records(
                        ro_store,
                        slug,
                        query,
                        limit=limit,
                        width=width,
                    )
                self._attr(span, "output.value", result)
                return result
            except BaseException as exc:
                self._fail(span, exc)
                raise
