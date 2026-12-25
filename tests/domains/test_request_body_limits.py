"""REQUEST-LIMIT-01: pre-parse request body cap enforcement (P1-31).

Covers, all through the API-ERROR-01 JSON envelope (never HTML):

* per-category declared-``Content-Length`` caps (telemetry / login / normal /
  Excel / legacy) rejected pre-handler with 413, normal traffic untouched;
* the removed 500 MiB global cap (now 50 MiB + 256 KiB) and the active
  ``FomsRequest``;
* form ``max_form_memory_size`` (1 MiB) and ``max_form_parts`` (1000) with zero
  leftover temp files when a multipart parse aborts;
* unsupported ``Transfer-Encoding`` rejected with 415;
* presigned / direct-upload surfaces excluded from route caps (global still
  applies);
* streamed byte count as the final authority for a chunked body with no
  trustworthy declared length.
"""

import io
import tempfile

import pytest
from flask import request
from werkzeug.routing import Map, Rule
from werkzeug.test import EnvironBuilder

from foms.platform.request_limits import GLOBAL_BODY_CAP, FomsRequest

_KIB = 1024
_MIB = 1024 * 1024

# category, path, whole-body cap in bytes (mirrors the REQUEST-LIMIT-01 manifest)
_CATEGORIES = [
    ("telemetry", "/api/foms/rum", 2 * _KIB),
    ("login", "/login", 16 * _KIB),
    ("legacy", "/api/orders/1/attachments", 50 * _MIB + 256 * _KIB),
    # 이미지 업로드 표면: 핸들러 자체 상한(10 MiB / 15 MiB)보다 커야 한다.
    ("wizard_image", "/api/orders/1/drawing-wizard/asset", 10 * _MIB + 256 * _KIB),
    ("wizard_image", "/api/orders/1/drawing-wizard/sheet-png", 10 * _MIB + 256 * _KIB),
    ("estimate_image", "/api/channel/push-estimate", 15 * _MIB + 256 * _KIB),
    ("legacy", "/api/erp/order-draft/attachments", 50 * _MIB + 256 * _KIB),
    ("legacy", "/api/orders/1/drawing-gateway-upload", 50 * _MIB + 256 * _KIB),
    ("legacy", "/api/orders/1/production/drawing-request/photo", 50 * _MIB + 256 * _KIB),  # 공장 요청 사진(2026-11-25 D4)
    # 협력사 화면 사진 · 동영상 · 초안 도면, 수정 요청 · AS 사진(2026-10-29 사고: 1 MiB 기본 캡에 걸려 전부 실패)
    ("legacy", "/api/partner/orders/1/files", 50 * _MIB + 256 * _KIB),
    ("legacy", "/api/partner/orders/1/revision", 50 * _MIB + 256 * _KIB),
    ("legacy", "/api/partner/orders/1/as", 50 * _MIB + 256 * _KIB),
    # AS 고치기 · AS 파일 1개(2026-11-13 — 동영상 한 개 50MB 까지)
    ("legacy", "/api/partner/orders/1/as/edit", 50 * _MIB + 256 * _KIB),
    ("legacy", "/api/partner/orders/1/as/files", 50 * _MIB + 256 * _KIB),
    ("pen_note", "/api/production/drawing-notes", 23 * _MIB + 256 * _KIB),  # 생산 도면 펜 기록(PNG 10 MiB + 기록 원본 파일 칸 1,200만 자 — 12-17 "무한대로 저장")
]

#: 핸들러가 스스로 걸러야 하는 파일 크기 — 플랫폼 캡이 그보다 낮으면 핸들러의 친절한
#: 안내(400 "최대 10MB") 대신 본문 잘린 413 이 나가고, 브라우저는 응답을 못 읽는다.
#: (2026-09-08 사고: 도면 마법사 이미지 첨부가 1 MiB 기본 캡에 걸려 전부 실패)
_HANDLER_FILE_CEILINGS = [
    ("/api/orders/1/drawing-wizard/asset", 10 * _MIB),
    ("/api/orders/1/drawing-wizard/sheet-png", 10 * _MIB),
    ("/api/channel/push-estimate", 15 * _MIB),
    ("/api/partner/orders/1/files", 20 * _MIB),
    ("/api/partner/orders/1/revision", 20 * _MIB),
    ("/api/partner/orders/1/as", 20 * _MIB),
    ("/api/partner/orders/1/as/files", 20 * _MIB),
    ("/api/production/drawing-notes", 10 * _MIB + 1 * _MIB),  # 펜 기록 PNG 10 MiB + 기록 원본 폼 칸(1 MiB)
]


def _read_body() -> str:
    request.get_data()
    return "ok"


def _read_form() -> str:
    # 파일(파서)과 폼(스트림)을 모두 읽어야 상한이 걸린다.
    _ = request.files
    _ = request.form
    return "ok"


@pytest.fixture
def probes(app, monkeypatch) -> None:
    """본문을 읽는 시험용 주소를 이 시험 동안에만 단다. 함께 쓰는 앱에 남으면 뒤에 도는 주소 세기 시험이 틀린다."""
    added = [
        # 기본 상한(1 MiB)을 받는 주소
        Rule("/api/__limit_read", endpoint="limit_read_body", methods=["POST"]),
        # 곧바로 올리는 주소(^/api/upload/session): 주소별 상한은 없고 전체 상한과 폼 상한만 받는다.
        Rule("/api/upload/session-test", endpoint="limit_read_form", methods=["POST"]),
    ]
    old = app.url_map
    rules = [*(rule.empty() for rule in old.iter_rules()), *added]
    monkeypatch.setattr(app, "url_map", Map(rules, converters=old.converters))
    views = {**app.view_functions, "limit_read_body": _read_body, "limit_read_form": _read_form}
    monkeypatch.setattr(app, "view_functions", views)


def _error(resp):
    """Assert a JSON (never HTML) body-limit envelope and return the error dict."""
    assert resp.mimetype == "application/json", "413/415 must be JSON, not HTML"
    data = resp.get_json()
    assert data["success"] is False
    return data["error"]


def _spoof_cl(client, path, content_length, data=b"x"):
    """POST a tiny body but a spoofed declared ``Content-Length`` header.

    Exercises the pre-handler declared check without transmitting the bytes.
    """
    return client.post(
        path, data=data, environ_overrides={"CONTENT_LENGTH": str(content_length)}
    )


# --------------------------------------------------------------------------
# Config / activation
# --------------------------------------------------------------------------


def test_global_500mib_cap_removed_and_fomsrequest_active(app):
    """The 500 MiB cap is gone (now 50 MiB + 256 KiB) and FomsRequest is wired."""
    assert app.config["MAX_CONTENT_LENGTH"] == GLOBAL_BODY_CAP
    assert app.config["MAX_CONTENT_LENGTH"] == 50 * _MIB + 256 * _KIB
    assert app.config["MAX_CONTENT_LENGTH"] != 500 * _MIB
    assert app.request_class is FomsRequest
    assert app.request_class.max_form_memory_size == 1 * _MIB
    assert app.request_class.max_form_parts == 1000


# --------------------------------------------------------------------------
# Per-category declared caps
# --------------------------------------------------------------------------


@pytest.mark.parametrize("category,path,cap", _CATEGORIES)
def test_declared_over_cap_returns_413_json(client, category, path, cap):
    """A declared body over the category cap is rejected 413 (JSON) pre-handler."""
    resp = _spoof_cl(client, path, cap + 1)
    assert resp.status_code == 413, f"{category} over cap should be 413"
    err = _error(resp)
    assert err["code"] == "REQUEST_BODY_TOO_LARGE"
    assert err["request_id"]


@pytest.mark.parametrize("category,path,cap", _CATEGORIES)
def test_normal_small_body_not_413(client, category, path, cap):
    """Normal-sized traffic to each category is not blocked."""
    resp = client.post(path, data=b"{}", content_type="application/json")
    assert resp.status_code != 413, f"{category} normal body must not be 413"


def test_boundary_exactly_at_cap_allowed(client):
    """A body exactly at the cap passes (declared check is strictly greater)."""
    resp = client.post("/api/foms/rum", data=b"x" * (2 * _KIB))
    assert resp.status_code != 413


# --------------------------------------------------------------------------
# Transfer-Encoding
# --------------------------------------------------------------------------


def test_bad_transfer_encoding_returns_415_json(client):
    """An unsupported Transfer-Encoding is rejected 415 (JSON)."""
    resp = client.post(
        "/api/foms/rum", data=b"{}", headers={"Transfer-Encoding": "gzip"}
    )
    assert resp.status_code == 415
    err = _error(resp)
    assert err["code"] == "UNSUPPORTED_TRANSFER_ENCODING"


# --------------------------------------------------------------------------
# Global ceiling + presigned/direct-upload exclusion
# --------------------------------------------------------------------------


@pytest.mark.usefixtures("probes")
def test_global_cap_over_50mib_returns_413(client):
    """Even an excluded surface is bounded by the 50 MiB + 256 KiB global cap."""
    resp = _spoof_cl(client, "/api/upload/session-test", GLOBAL_BODY_CAP + 1)
    assert resp.status_code == 413
    assert resp.mimetype == "application/json"


@pytest.mark.usefixtures("probes")
def test_presigned_route_excluded_from_route_cap(client):
    """A presigned/direct-upload surface skips route caps (2 MiB > NORMAL 1 MiB)."""
    resp = client.post(
        "/api/upload/session-test",
        data=b"x" * (2 * _MIB),
        content_type="application/octet-stream",
    )
    assert resp.status_code != 413, "excluded route must not apply the 1 MiB route cap"


# --------------------------------------------------------------------------
# Form parser limits + temp-file leak
# --------------------------------------------------------------------------


@pytest.mark.usefixtures("probes")
def test_form_memory_over_1mib_rejected(client):
    """A urlencoded form field over the 1 MiB memory limit is rejected 413."""
    body = b"a=" + b"x" * (1 * _MIB + 100)
    resp = client.post(
        "/api/upload/session-test",
        data=body,
        content_type="application/x-www-form-urlencoded",
    )
    assert resp.status_code == 413
    assert _error(resp)["code"] == "REQUEST_BODY_TOO_LARGE"


@pytest.mark.usefixtures("probes")
def test_form_parts_over_1000_rejected_without_tempfile_leak(
    client, tmp_path, monkeypatch
):
    """>1000 multipart parts is rejected 413 and leaves zero partial temp files.

    Two parts are large enough (>512000 bytes) to spill to disk before the part
    limit trips; the FomsRequest parser must close/unlink them.
    """
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))

    boundary = "----fomslimit"
    parts = []
    for i in range(2):  # spilled-to-disk file parts
        parts.append(f"--{boundary}".encode())
        parts.append(
            f'Content-Disposition: form-data; name="f{i}"; filename="f{i}.bin"'.encode()
        )
        parts.append(b"Content-Type: application/octet-stream")
        parts.append(b"")
        parts.append(b"y" * (600 * _KIB))
    for i in range(1001):  # tiny parts to exceed max_form_parts=1000
        parts.append(f"--{boundary}".encode())
        parts.append(
            f'Content-Disposition: form-data; name="t{i}"; filename="t{i}.txt"'.encode()
        )
        parts.append(b"")
        parts.append(b"z")
    parts.append(f"--{boundary}--".encode())
    body = b"\r\n".join(parts) + b"\r\n"

    resp = client.post(
        "/api/upload/session-test",
        data=body,
        content_type=f"multipart/form-data; boundary={boundary}",
    )
    assert resp.status_code == 413
    leftover = list(tmp_path.iterdir())
    assert leftover == [], f"partial temp files leaked: {leftover}"


# --------------------------------------------------------------------------
# Streamed bytes authoritative
# --------------------------------------------------------------------------


def _drive_chunked(app, path, body):
    """Drive the raw WSGI app with a chunked (input-terminated) body.

    The Werkzeug test client strips ``wsgi.input_terminated``, so a genuine
    chunked stream (no declared length) must be driven directly.
    """
    builder = EnvironBuilder(
        method="POST", path=path, content_type="application/octet-stream"
    )
    environ = builder.get_environ()
    environ.pop("CONTENT_LENGTH", None)
    environ["wsgi.input"] = io.BytesIO(body)
    environ["wsgi.input_terminated"] = True
    environ["HTTP_TRANSFER_ENCODING"] = "chunked"

    captured = {}

    def start_response(status, headers, exc_info=None):
        captured["status"] = status

    payload = b"".join(app.wsgi_app(environ, start_response))
    return int(captured["status"].split(" ", 1)[0]), payload


@pytest.mark.usefixtures("probes")
def test_streamed_bytes_authoritative_over_cap(app):
    """A chunked body with no declared length is capped by its streamed bytes."""
    status, payload = _drive_chunked(app, "/api/__limit_read", b"x" * (1 * _MIB + 5000))
    assert status == 413
    assert b"REQUEST_BODY_TOO_LARGE" in payload


@pytest.mark.usefixtures("probes")
def test_streamed_under_cap_passes(app):
    """A chunked body under the cap streams through normally."""
    status, payload = _drive_chunked(app, "/api/__limit_read", b"x" * (500 * _KIB))
    assert status == 200
    assert payload == b"ok"


@pytest.mark.parametrize("path,file_ceiling", _HANDLER_FILE_CEILINGS)
def test_platform_cap_above_handler_file_ceiling(path, file_ceiling):
    """플랫폼 본문 캡은 그 라우트 핸들러의 파일 상한보다 반드시 크다.

    작으면 사용자는 핸들러의 400 안내 대신 413(응답 본문이 브라우저에 도달하지도
    않는 조기 차단)을 맞는다 — 2026-09-08 도면 마법사 이미지 첨부 사고의 근본 원인.
    """
    from foms.platform.request_limits import resolve_body_cap

    cap = resolve_body_cap(path)
    assert cap is not None, f"{path} 가 캡 해석에서 제외됐다"
    assert cap.max_body_bytes > file_ceiling, (
        f"{path}: 플랫폼 캡 {cap.max_body_bytes} <= 핸들러 상한 {file_ceiling} — "
        "정상 업로드가 413 으로 막힌다"
    )


def test_urlencoded_cap_also_holds_for_chunked_body() -> None:
    """Werkzeug 3 는 urlencoded 본문에 max_form_memory_size 를 걸지 않는다 — FOMS 가 직접 건다.

    Content-Length 가 없는(chunked) 본문도 1 MiB 를 넘으면 413 이고, 딱 1 MiB 는 통과한다.
    """
    from werkzeug.exceptions import RequestEntityTooLarge

    from foms.platform.request_limits import _FORM_MEMORY_CAP, _read_urlencoded_within_cap

    over = io.BytesIO(b"a=" + b"x" * _FORM_MEMORY_CAP)
    with pytest.raises(RequestEntityTooLarge):
        _read_urlencoded_within_cap(over, None, _FORM_MEMORY_CAP)
    exact = b"x" * _FORM_MEMORY_CAP
    assert _read_urlencoded_within_cap(io.BytesIO(exact), None, _FORM_MEMORY_CAP).read() == exact
    with pytest.raises(RequestEntityTooLarge):
        _read_urlencoded_within_cap(io.BytesIO(b""), _FORM_MEMORY_CAP + 1, _FORM_MEMORY_CAP)


def test_the_shared_app_keeps_no_probe_address(app) -> None:
    """시험용 주소는 그 시험이 끝나면 함께 쓰는 앱에서 사라진다."""
    assert not [rule.rule for rule in app.url_map.iter_rules() if rule.endpoint.startswith("limit_read")]
    assert not [endpoint for endpoint in app.view_functions if endpoint.startswith("limit_read")]
