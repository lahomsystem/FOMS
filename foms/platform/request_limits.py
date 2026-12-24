"""REQUEST-LIMIT-01: pre-parse request body caps (P1-31).

The default global cap was 500 MiB with no per-route or per-form limits, so any
public control-plane endpoint (login, telemetry, JSON APIs) could force the
worker to buffer a huge body into memory or spill oversized multipart parts to
temp files *before* a single line of handler code ran. That is a memory /
tempfile denial-of-service.

This module closes that gap with three cooperating layers, all enforced *before*
the view runs and without trusting the default parser to cap file size:

1. ``FomsRequest`` — a Flask ``Request`` subclass that pins the form-parsing
   limits Werkzeug already understands (``max_form_memory_size`` = 1 MiB,
   ``max_form_parts`` = 1000) and, on any parse failure, closes/unlinks every
   partial temp file the multipart parser created so aborted uploads never leak
   spilled files on disk.

2. A 4-field route body-cap manifest (``route_pattern``, ``max_body_bytes``,
   ``max_files``, ``category``) declaring the ceiling for each public surface:
   telemetry 2 KiB, login 16 KiB, legacy multipart upload 50 MiB + 256 KiB,
   drawing-wizard image upload 10 MiB + 256 KiB, and
   a 1 MiB ``normal`` default for everything else. Presigned / direct-upload endpoints are excluded (their file
   bytes never transit the app — the browser PUTs straight to R2/S3).

3. A pre-handler ``before_request`` guard that rejects an oversized *declared*
   ``Content-Length`` with 413 and an unsupported ``Transfer-Encoding`` with 415,
   then wraps ``wsgi.input`` so the *streamed* byte count is the final authority:
   a chunked / mislabelled body that exceeds the cap trips 413 while it is being
   read, not after it has been fully buffered.

The global config cap (``MAX_CONTENT_LENGTH`` = 50 MiB + 256 KiB) is the
outermost ceiling; Werkzeug enforces it both preemptively against
``Content-Length`` and on the stream via its own ``LimitedStream``.

413 / 415 responses use the API-ERROR-01 JSON envelope — never an HTML error
page — so programmatic callers get a structured domain error.
"""

from __future__ import annotations

import io
import re
import uuid
from typing import Any, NamedTuple

from flask import Flask, Request, g, jsonify, request
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.wsgi import LimitedStream

_KIB = 1024
_MIB = 1024 * 1024

# --- Category caps -----------------------------------------------------------
# Body caps are the *whole request body* ceiling for the category (file bytes +
# multipart/field overhead), per the REQUEST-LIMIT-01 manifest.
_TELEMETRY_CAP = 2 * _KIB
_LOGIN_CAP = 16 * _KIB
_NORMAL_CAP = 1 * _MIB

# Legacy multipart upload: file/total <= 50 MiB + 256 KiB body overhead.
_LEGACY_CAP = 50 * _MIB + 256 * _KIB
_LEGACY_MAX_FILES = 20

# Image/media upload surfaces whose handlers enforce their own per-file ceiling.
# The platform cap must sit just above that ceiling (file bytes + 256 KiB
# multipart overhead); otherwise the route falls back to the 1 MiB ``normal``
# default and every real photo / exported PNG is rejected with 413 before the
# handler (and its own, friendlier size message) ever runs.
#   - drawing wizard asset / sheet-png : ``wizard.py`` ``_MAX_ASSET_BYTES`` 10 MiB
#   - channel push-estimate            : ``channel_integration.py`` 15 MiB
_WIZARD_IMAGE_CAP = 10 * _MIB + 256 * _KIB
_WIZARD_MAX_FILES = 1
_ESTIMATE_IMAGE_CAP = 15 * _MIB + 256 * _KIB
#   - cs-agent edit photo         : ``edit_photos.py`` ``MAX_BYTES`` 5 MiB
_CS_EDIT_PHOTO_CAP = 5 * _MIB + 256 * _KIB
#   - notice photo (admin)        : ``notices/images.py`` ``MAX_BYTES`` 15 MiB
_NOTICE_IMAGE_CAP = 15 * _MIB + 256 * _KIB
#   - production pen note         : ``drawing_note_write.py`` ``MAX_INK_BYTES`` 10 MiB 펜 기록 PNG + 기록 원본 파일 칸(1,200만 자)
_PEN_NOTE_CAP = 23 * _MIB + 256 * _KIB
#   - production pen log          : ``pen_log.py`` 펜 진단 로그 — 획 20개 묶음
_PEN_LOG_CAP = 32 * _KIB
#   - production pen rec          : ``pen_rec.py`` 펜 점 단위 녹화 조각(gzip + base64)
_PEN_REC_CAP = 160 * _KIB

#   - orderer logo (출고 설정)    : ``orderer_logos.py`` ``MAX_LOGO_BYTES`` 2 MiB
_ORDERER_LOGO_CAP = 2 * _MIB + 256 * _KIB

#   - image handoff (태블릿 기존 앱) : ``image_handoff.py`` ``MAX_BYTES`` 10 MiB
_IMAGE_HANDOFF_CAP = 10 * _MIB + 256 * _KIB

# Global outermost ceiling (replaces the old 500 MiB). Also the MAX_CONTENT_LENGTH.
GLOBAL_BODY_CAP = 50 * _MIB + 256 * _KIB

# Form-parsing limits pinned on the Request class (enforced by Werkzeug).
_FORM_MEMORY_CAP = 1 * _MIB
_MAX_FORM_PARTS = 1000
_URLENCODED_MIMETYPE = "application/x-www-form-urlencoded"

_BODY_METHODS = frozenset({"POST", "PUT", "PATCH"})

_MSG_413 = "요청 본문이 허용된 크기를 초과했습니다."
_MSG_415 = "지원하지 않는 전송 인코딩입니다."
_CODE_413 = "REQUEST_BODY_TOO_LARGE"
_CODE_415 = "UNSUPPORTED_TRANSFER_ENCODING"


class BodyCap(NamedTuple):
    """One route body-cap manifest entry.

    Attributes:
        route_pattern: Anchored regex matched against ``request.path``.
        max_body_bytes: Ceiling for the whole request body in bytes.
        max_files: Advisory max number of file parts for the category (0 = none).
        category: Human label used in logs / tests.
    """

    route_pattern: str
    max_body_bytes: int
    max_files: int
    category: str


# Ordered manifest; first pattern that matches wins.
_MANIFEST: tuple[BodyCap, ...] = (
    BodyCap(r"^/api/foms/rum$", _TELEMETRY_CAP, 0, "telemetry"),
    BodyCap(r"^/channel/wam/api/telemetry$", _TELEMETRY_CAP, 0, "telemetry"),
    BodyCap(r"^/login$", _LOGIN_CAP, 0, "login"),
    BodyCap(r"^/api/orders/\d+/attachments$", _LEGACY_CAP, _LEGACY_MAX_FILES, "legacy"),
    BodyCap(
        r"^/api/orders/\d+/drawing-wizard/(asset|sheet-png)$",
        _WIZARD_IMAGE_CAP,
        _WIZARD_MAX_FILES,
        "wizard_image",
    ),
    BodyCap(r"^/api/channel/push-estimate$", _ESTIMATE_IMAGE_CAP, 1, "estimate_image"),
    # 출고 설정 '발주사 로고' 추가·그림 바꾸기(핸들러 상한 2 MiB). 빠지면 1 MiB 기본 캡에 걸려 2 MiB 안 그림도 413 이다.
    BodyCap(r"^/api/erp/orderer-logos(/[A-Za-z0-9_-]+)?$", _ORDERER_LOGO_CAP, 1, "orderer_logo"),
    # 신규주문 마법사 첨부(폰 사진·동영상)와 도면창구 업로드 폴백은 레거시 첨부와 같은
    # 성격의 multipart 업로드다(핸들러 자체 상한 20 MiB 이미지 / 동영상).
    BodyCap(r"^/api/orders/\d+/drawing/as/files$", _LEGACY_CAP, _LEGACY_MAX_FILES, "legacy"),  # AS 도면 파일(as_drawing_files.py)
    BodyCap(r"^/api/erp/order-draft/attachments$", _LEGACY_CAP, _LEGACY_MAX_FILES, "legacy"),
    # 공장 [도면 수정 요청] 사진(설계서 2026-11-25 N3 — 영업 창구 업로드와 같은 저장 자리 · 같은 상한). 빠지면 1 MiB 기본 캡에
    # 걸려 휴대폰 사진이 413 이다(위 10-29 협력사 사고와 같은 꼴).
    BodyCap(r"^/api/orders/\d+/(drawing-gateway-upload|production/drawing-request/photo)$", _LEGACY_CAP, _LEGACY_MAX_FILES, "legacy"),
    # 협력사 화면 사진 · 동영상 · 초안 도면(핸들러 상한 20 MiB 이미지 / 동영상)과 수정 요청 · AS 사진.
    # 빠져 있으면 1 MiB 기본 캡에 걸려 휴대폰 사진이 전부 413 이다(2026-10-29 운영 사고).
    # AS 고치기 · AS 파일 1개(2026-11-13 — 동영상 한 개 50MB 까지, 설계서 2026-11-13-partner-as-intake-edit-push D8).
    BodyCap(r"^/api/partner/orders/\d+/(files|revision|as|as/edit|as/files)$", _LEGACY_CAP, _LEGACY_MAX_FILES, "legacy"),
    # AI 상담 [수정하기] 자세한 이유 사진(설계서 17.6.1 — 화면이 긴 변 2,048px 로 줄여 한 장씩, 핸들러 상한 5MB).
    # 빠지면 1 MiB 기본 캡에 걸려 휴대폰 사진이 413 이다(위 10-29 협력사 사고와 같은 꼴).
    BodyCap(r"^/api/cs-agent/turns/\d+/edit-photos$", _CS_EDIT_PHOTO_CAP, 1, "cs_edit_photo"),
    # 공지 사진(설계서 2026-11-02-foms-notices §8 — 관리자가 한 장씩, 핸들러 상한 15MB). 빠지면 1 MiB 기본 캡에 걸려 413 이다.
    BodyCap(r"^/api/admin/notices/images$", _NOTICE_IMAGE_CAP, 1, "notice_image"),
    # 생산 도면 펜 기록 저장(설계서 2026-11-28 §8 — 펜 기록 투명 PNG 한 장 + 기록 원본 글). 빠지면 1 MiB 기본 캡에 걸려 큰 도면의
    # 기록이 핸들러의 413 NOTE_TOO_LARGE 대신 본문 잘린 413 이다.
    BodyCap(r"^/api/production/drawing-notes$", _PEN_NOTE_CAP, 2, "pen_note"),
    BodyCap(r"^/api/production/pen-log$", _PEN_LOG_CAP, 0, "pen_log"),
    # 도면팀 펜 최종 저장(설계서 2026-12-19 태블릿 펜 §5 — 펜 기록 투명 PNG 한 장 + 작은 글). 생산 펜 기록과 같은 캡.
    BodyCap(r"^/api/orders/\d+/final-pen$", _PEN_NOTE_CAP, 2, "final_pen"),
    BodyCap(r"^/api/production/inspect-photos$", _LEGACY_CAP, _LEGACY_MAX_FILES, "legacy"),
    BodyCap(r"^/api/production/pen-rec$", _PEN_REC_CAP, 0, "pen_rec"),
    # 태블릿 기존 앱 [이미지 저장](설계서 2026-12-23) — PNG 한 장을 10분 맡는다. 빠지면 1 MiB 기본 캡에 걸려 큰 표가 413 이다.
    BodyCap(r"^/api/files/image-handoff$", _IMAGE_HANDOFF_CAP, 1, "image_handoff"),
)

# Presigned / direct-upload surfaces: the file bytes go browser -> R2/S3, only a
# tiny JSON handshake transits the app, so route body caps do not apply (the
# global MAX_CONTENT_LENGTH ceiling still does).
_EXCLUDED_PATTERNS: tuple[str, ...] = (
    r"^/api/upload/session",
    r"^/api/orders/\d+/attachments/complete$",
    r"^/api/files/presigned-urls/",
)

_NORMAL_CAP_ENTRY = BodyCap(r".*", _NORMAL_CAP, 0, "normal")

_COMPILED_MANIFEST = tuple((re.compile(c.route_pattern), c) for c in _MANIFEST)
_COMPILED_EXCLUDED = tuple(re.compile(p) for p in _EXCLUDED_PATTERNS)


def resolve_body_cap(path: str) -> BodyCap | None:
    """Resolve the body cap for a request path.

    Args:
        path: The request path (``request.path``).

    Returns:
        The matching :class:`BodyCap`, the ``normal`` default when nothing
        matches, or ``None`` when the path is an excluded presigned /
        direct-upload surface (no route cap applies).
    """
    for excluded in _COMPILED_EXCLUDED:
        if excluded.match(path):
            return None
    for pattern, cap in _COMPILED_MANIFEST:
        if pattern.match(path):
            return cap
    return _NORMAL_CAP_ENTRY


def is_upload_surface(path: str) -> bool:
    """파일을 받는 칸인지 — 매니페스트에서 파일 수를 1 이상으로 적어 둔 길만 참이다.

    ``normal`` · ``login`` · ``telemetry`` 와 파일 0 인 작은 JSON 칸(펜 로그 · 펜 녹화), 그리고
    브라우저가 R2 로 바로 올리는 길(제외 목록)은 거짓이다. 본문이 큰 업로드만 골라 낼 때 쓴다.
    """
    cap = resolve_body_cap(path)
    return cap is not None and cap.max_files > 0


def _read_urlencoded_within_cap(stream: Any, content_length: int | None, cap: int) -> io.BytesIO:
    """Read a urlencoded form body into memory, refusing anything over ``cap`` bytes.

    Werkzeug 2.3 rejected an oversized urlencoded body against
    ``max_form_memory_size``; Werkzeug 3 dropped that check. This restores it for
    both a declared ``Content-Length`` and a chunked body (read at most
    ``cap + 1`` bytes, then stop).

    Args:
        stream: The parsing stream Werkzeug hands to ``FormDataParser.parse``.
        content_length: Declared body length, or ``None`` for a chunked body.
        cap: Byte ceiling for the whole urlencoded body.

    Returns:
        An in-memory stream holding the (at most ``cap``-byte) body.

    Raises:
        RequestEntityTooLarge: The body is larger than ``cap``.
    """
    if content_length is not None and content_length > cap:
        raise RequestEntityTooLarge()
    buf = bytearray()
    while len(buf) <= cap:
        chunk = stream.read(cap + 1 - len(buf))
        if not chunk:
            break
        buf += chunk
    if len(buf) > cap:
        raise RequestEntityTooLarge()
    return io.BytesIO(bytes(buf))


class FomsRequest(Request):
    """Flask request with pinned form limits and leak-free temp-file cleanup.

    ``max_form_memory_size`` bounds in-memory form fields to 1 MiB and
    ``max_form_parts`` bounds multipart parts to 1000 (both enforced by
    Werkzeug's parser for ``multipart/form-data``). Werkzeug 3 no longer applies
    ``max_form_memory_size`` to ``application/x-www-form-urlencoded`` bodies (it
    reads the whole stream at once and relies on ``max_content_length`` only), so
    :meth:`make_form_data_parser` re-imposes the 1 MiB ceiling on urlencoded
    bodies itself. It additionally guarantees that if parsing aborts partway
    (e.g. the part limit trips after some files already spilled to disk), every
    partial temp file is closed and unlinked instead of lingering.
    """

    max_form_memory_size: int | None = _FORM_MEMORY_CAP
    max_form_parts: int | None = _MAX_FORM_PARTS

    def make_form_data_parser(self) -> Any:
        """Build the standard parser, then wrap it to clean up on parse failure.

        Returns:
            A Werkzeug ``FormDataParser`` whose ``stream_factory`` records every
            file container it creates and whose ``parse`` closes/unlinks those
            containers if the parse raises.
        """
        parser = super().make_form_data_parser()
        created: list[Any] = []
        inner_factory = parser.stream_factory

        def _tracking_factory(*args: Any, **kwargs: Any) -> Any:
            container = inner_factory(*args, **kwargs)
            created.append(container)
            return container

        parser.stream_factory = _tracking_factory
        _orig_parse = parser.parse

        form_memory_cap = self.max_form_memory_size

        def _guarded_parse(
            stream: Any, mimetype: str, content_length: int | None, options: Any = None
        ) -> Any:
            if mimetype == _URLENCODED_MIMETYPE and form_memory_cap is not None:
                stream = _read_urlencoded_within_cap(stream, content_length, form_memory_cap)
            try:
                return _orig_parse(stream, mimetype, content_length, options)
            except BaseException:
                # Any partial part already spilled to a SpooledTemporaryFile /
                # TemporaryFile is closed here; .close() unlinks the on-disk file.
                for container in created:
                    try:
                        container.close()
                    except Exception:
                        pass  # failopen: intentional: 임시파일 close 정리 best-effort
                raise

        parser.parse = _guarded_parse  # type: ignore[method-assign]
        return parser


def _body_limit_error(status: int, code: str, message: str) -> Any:
    """Build an API-ERROR-01-compatible JSON error response (never HTML).

    Args:
        status: HTTP status (413 or 415).
        code: Domain error code.
        message: User-facing message.

    Returns:
        A Flask JSON ``Response`` carrying the ``{success, message, error}``
        envelope with a request id.
    """
    rid = getattr(g, "request_id", None) or uuid.uuid4().hex
    response = jsonify(
        {
            "success": False,
            "message": message,
            "error": {"code": code, "message": message, "request_id": rid},
        }
    )
    response.status_code = status
    return response


def _wrap_input_stream(environ: dict[str, Any], max_body_bytes: int) -> None:
    """Cap ``wsgi.input`` so the streamed byte count is the final authority.

    ``LimitedStream(is_max=True)`` raises ``RequestEntityTooLarge`` once reads
    pass the limit, so a chunked or mislabelled body that exceeds the cap trips
    413 while it is read — after at most ``max_body_bytes`` are buffered, not the
    whole payload. The ``+ 1`` lets a body exactly at the cap through; only a
    strictly larger body trips.
    """
    stream = environ.get("wsgi.input")
    if stream is None:
        return
    environ["wsgi.input"] = LimitedStream(stream, max_body_bytes + 1, is_max=True)


def _enforce_request_body_limit() -> Any | None:
    """``before_request`` guard: reject oversized/mis-encoded bodies pre-handler.

    Returns:
        A 413 / 415 JSON response to short-circuit the request, or ``None`` to
        let it proceed (with ``wsgi.input`` capped for streamed enforcement).
    """
    if request.method not in _BODY_METHODS:
        return None
    path = request.path or ""
    if path.startswith("/static/"):
        return None

    cap = resolve_body_cap(path)
    if cap is None:
        return None  # presigned / direct-upload excluded

    # Reject an unsupported Transfer-Encoding before touching the body (415).
    transfer_encoding = (request.headers.get("Transfer-Encoding") or "").strip().lower()
    if transfer_encoding and transfer_encoding not in ("chunked", "identity"):
        return _body_limit_error(415, _CODE_415, _MSG_415)

    # Reject an oversized *declared* Content-Length before the body is read (413).
    declared = request.content_length
    if declared is not None and declared > cap.max_body_bytes:
        return _body_limit_error(413, _CODE_413, _MSG_413)

    # Streamed bytes are authoritative: cap the raw stream so a chunked / lying
    # body that exceeds the cap trips 413 during the read.
    _wrap_input_stream(request.environ, cap.max_body_bytes)
    return None


def register_request_limits(app: Flask) -> None:
    """Wire the pre-parse body-limit guard and 413/415 JSON handlers onto ``app``.

    Registers the ``before_request`` guard first (so oversized bodies are
    rejected at the earliest hook) and error handlers that convert any
    ``RequestEntityTooLarge`` / ``UnsupportedMediaType`` — including ones raised
    while the body is streamed or the global ``MAX_CONTENT_LENGTH`` is exceeded —
    into the API-ERROR-01 JSON envelope.

    Args:
        app: The Flask app to configure. The caller is responsible for setting
            ``app.request_class = FomsRequest`` and ``MAX_CONTENT_LENGTH``.
    """
    app.before_request(_enforce_request_body_limit)

    @app.errorhandler(413)
    def _handle_413(error: Any) -> Any:  # noqa: ANN401
        return _body_limit_error(413, _CODE_413, _MSG_413)

    @app.errorhandler(415)
    def _handle_415(error: Any) -> Any:  # noqa: ANN401
        return _body_limit_error(415, _CODE_415, _MSG_415)


__all__ = [
    "BodyCap",
    "FomsRequest",
    "GLOBAL_BODY_CAP",
    "register_request_limits",
    "resolve_body_cap",
]
