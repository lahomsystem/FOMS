"""준비 주문에는 잘 나오지 않는 자리(지난 AS 도면, PDF, 동영상, 뺀 도면 …)를 채운 값으로 옛 조각과 새 조각을 그려 견준다."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from flask import Flask, render_template, render_template_string

from tests.areas.drawing_detail.moved_html import without_moved

ORDER = SimpleNamespace(id=7, structured_updated_at=None)
OLD, NEW = "drawing/partials", "drawing_detail"
PDF = {"view_url": "/api/files/view/a.pdf", "name": "가.pdf", "is_pdf": True, "thumb_url": ""}
PICTURE = {"view_url": "/api/files/view/b.png", "name": "나.png", "is_pdf": False, "thumb_url": "/thumb/b.png"}


def _as_card(**changed: Any) -> dict[str, Any]:
    """AS 도면 카드의 값. 지금 차수의 파일 · 사진과 동영상 · 지난 차수가 모두 있다."""
    clip = {"is_video": True, "view_url": "/v/1.mp4", "filename": "흔들림.mp4"}
    photo = {"is_video": False, "viewer_index": 0, "view_url": "/v/2.jpg", "download_url": "/d/2.jpg", "filename": "문.jpg", "key": "k2",
             "thumb_url": "/t/2.jpg"}
    past = [{"no": 1, "status_label": "확인함", "memo": "문 높이", "files": [PDF, PICTURE]}, {"no": 2, "status_label": "취소", "files": []}]
    card = {
        "current": {"no": 3, "status": "TRANSFERRED", "card_status_label": "보냄", "opened_by_name": "홍길동", "opened_at": "12-01 10:00",
                    "memo": "선반", "files": [PDF, PICTURE], "registered_as": True},
        "can_send": True, "can_upload": True, "can_review": True, "pending_count": 2, "past": past,
        "media": {"total": 2, "groups": [{"label": "부탁할 때", "items": [clip, photo]}]},
    }
    return {"as_drawing": {**card, **changed}}


def _confirm(**changed: Any) -> dict[str, Any]:
    shown = {"show": True, "cancelled": [{"name": "붙박이장", "label": "취소"}], "estimate_needs_update": True,
             "excluded": [{"view_url": "/v/3", "filename": "다.png", "reason": "제품 취소"}], "active": [{"name": "신발장", "uid": "u1"}]}
    return {"confirm_result": {**shown, **changed}, "can_cancel_items": True}


def _remake(**changed: Any) -> dict[str, Any]:
    card = {"no": 1, "customer": "김철수", "product": "책장", "opened": "12-02", "installer": "이영희", "items_text": "1장", "reason_text": "치수",
            "rest_text": "2장", "note": "급함", "photos": [{"url": "/v/4.jpg", "name": "라.jpg"}], "received": True, "can_decide": True,
            "fix_reason": "remake"}
    return {"remake": {**card, **changed}}


def _send(**changed: Any) -> dict[str, Any]:
    card = {"bar": [{"key": "send", "slot": "main", "tone": "primary", "label": "보내기"}], "round": 2, "round_text": "2차", "has_phone": True,
            "phone_masked": "010-****-0000", "can_change_phone": False, "consult_template": True, "failed_text": "못 보냈어요"}
    return {"customer_send": {**card, **changed}, "customer_name": "홍길동"}


def _thread(**changed: Any) -> dict[str, Any]:
    refs = [{"is_image": False, "view_url": "/v/5.pdf", "filename": "마.pdf"},
            {"is_image": True, "view_url": "/v/6.png", "download_url": "/d/6.png", "filename": "바.png", "key": "k6", "thumb_url": ""}]
    event = {"kind": "revision", "title": "수정 요청", "by": "김철수", "at": "12-03", "note": "문 색", "ref_files": refs, "files": refs, "ref_hidden_count": 1}
    return {"mobile_handoff_thread": [{**event, **changed}], "mobile_handoff_turn": {"tone": "wait", "label": "기다림"}, "items": []}


def _lines(page: str) -> list[str]:
    """들여쓰기와 빈 줄을 지운 글. 서버도 내보낼 때 들여쓰기를 지운다."""
    kept = "\n".join(line.strip() for line in page.splitlines() if line.strip())
    return [line for line in without_moved(kept).splitlines() if line.strip()]


PARTS = {
    "AS 카드": ("workbench_as_card.html", _as_card()),
    "AS 카드 · 보낼 수 없음": ("workbench_as_card.html", _as_card(can_send=False)),
    "AS 카드 · 볼 것만": ("workbench_as_card.html", _as_card(can_send=False, can_upload=False, can_review=False, media=None)),
    "확정 뒤": ("workbench_confirm_result.html", _confirm()),
    "확정 뒤 · 뺀 도면 없음": ("workbench_confirm_result.html", _confirm(excluded=[], estimate_needs_update=False)),
    "재시공": ("workbench_remake_card.html", _remake()),
    "재시공 · 이미 정함": ("workbench_remake_card.html", _remake(received=False, photos=[], note="")),
    "보내기 창": ("workbench_customer_send_modals.html", _send()),
    "보내기 창 · 번호 바꿀 수 있음": ("workbench_customer_send_modals.html", _send(can_change_phone=True, consult_template=False)),
    "휴대폰 기록": ("workbench_mobile_handoff.html", _thread()),
    "휴대폰 기록 · 자료 없음": ("workbench_mobile_handoff.html", _thread(ref_files=[], files=[])),
}
#: 조각마다 견준 글 안에 꼭 있어야 하는 것. 값이 비어 아무것도 그리지 않은 채 같다고 하지 않으려고 본다.
SHOWN = {
    "AS 카드": ("dw-as-past", "dw-as-media__tile--video", "AS 도면 보내기", "dw-as-files__pdf"),
    "확정 뒤": ("제외된 도면 1장 보기", "제외 · 제품 취소"), "재시공": ("rmk-photo",),
    "보내기 창": ("dw-send-kind-estimate", "번호가 틀리면 주문 화면에서 고쳐요"), "휴대폰 기록": ("foms-drawing-thread__ref--file",),
}


@pytest.fixture
def draw(app: Flask) -> Any:
    """조각 하나를 요청 안에서 그린다."""
    def one(name: str, values: dict[str, Any]) -> str:
        with app.test_request_context("/erp/drawing-workbench/7"):
            return render_template(name, order=ORDER, **values)
    return one


@pytest.mark.parametrize("name", PARTS)
def test_rare_parts_draw_the_same(draw: Any, name: str) -> None:
    part, values = PARTS[name]
    new_home = "drawing_base" if "customer_send" in part else NEW
    old, new = (_lines(draw(f"{home}/{part}", values)) for home in (OLD, new_home))
    for text in SHOWN.get(name, ()):
        assert text in "\n".join(old)
    assert new == old


@pytest.mark.parametrize("glyph", [True, False])
def test_the_download_mark_is_the_same(app: Flask, glyph: bool) -> None:
    """공장 요청 카드만 내려받기를 글자(⤓)로 그린다."""
    source = app.jinja_env.loader.get_source(app.jinja_env, f"{OLD}/workbench_detail_body.html")[0]  # type: ignore[union-attr]
    start = source.index("{% macro render_gateway_file_gallery")
    end = source.index("endmacro", start)
    old_macro = "{% from 'drawing_base/item_pick.html' import item_tag %}" + source[start:source.index("%}", end) + 2]
    call = "{{ render_gateway_file_gallery(files, 'g', dl_glyph=glyph) }}"
    ready = "{% from 'drawing_detail/file_macros.html' import render_gateway_file_gallery with context %}"
    files = [{"key": "a/1.png", "filename": "가.png"}, {"key": "a/2.pdf", "filename": "나.pdf"}, {"filename": "주소 없음.png"}]
    with app.test_request_context("/erp/drawing-workbench/7"):
        drawn = [_lines(render_template_string(text, order=ORDER, files=files, glyph=glyph)) for text in (old_macro + call, ready + call)]
    assert ("dfr-dl" in "\n".join(drawn[0])) is glyph
    assert drawn[1] == drawn[0]
