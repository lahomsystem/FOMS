"""생산 작업 시트의 AS 도면 장(사장님 2026-12-07 "AS 도면 먼저, 처음 도면은 뒤에 · AS 도면은 보기만").

(가) AS 도면 있는 AS 주문 = 맨 앞이 AS 장 (나) 도면 없이 내용만 = 목록은 처음 도면만 (다) 둘 다 없음
(라) 일반 주문 대조군 = 처음 도면 항목이 그대로 (마) 장 수(공정 분모)는 처음 도면 수.
"""

from __future__ import annotations

import copy

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.production.lang import EN
from foms.services.production_sheet_view import build_production_sheet_view
from models import OrderAttachment
from tests.domains.test_production_sheet_page import _make_user, _seed_order

_AS_FILES = [
    {"key": "orders/1/as/a.png", "filename": "a.png", "sheet_id": "s1"},
    {"key": "orders/1/as/b.pdf", "filename": "b.pdf", "sheet_id": "s2"},
]
_FIRST_KEYS = ["drawings/a.png", "drawings/b.jpg", "drawings/c.pdf"]


def _make_as(order, *, files=None, content: str = "") -> None:
    sd = copy.deepcopy(order.structured_data)
    if files is not None:
        sd["as_drawing"] = {"rounds": [{"round_id": "asd_1", "status": "TRANSFERRED", "files": files}]}
    if content:
        sd["shipment"] = {**(sd.get("shipment") or {}), "as_content": content}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    order.status = "AS_RECEIVED"
    db_session.commit()


def _view(client, order, user, **kw):
    return build_production_sheet_view(db_session, order, user, full=True, **kw)


def test_AS_도면이_맨_앞_처음_도면은_그대로_뒤(client) -> None:
    user = _make_user(client, "as_sheet_a", "PRODUCTION")
    order = _seed_order()
    base = _view(client, order, user)["drawing_files"]
    _make_as(order, files=_AS_FILES, content="문짝 틀어짐")
    sheet = _view(client, order, user, notes=True)
    files = sheet["drawing_files"]
    assert sheet["is_as"] is True and sheet["as_drawing_count"] == 2 and sheet["as_content"] == "문짝 틀어짐"
    assert [f["key"] for f in files[:2]] == ["orders/1/as/a.png", "orders/1/as/b.pdf"]
    assert [(f["as_no"], f["cap"], f["view_only"]) for f in files[:2]] == [(1, "AS 1", True), (2, "AS 2", True)]
    assert files[0]["kind"] == "image" and files[1]["kind"] == "file"
    assert files[0]["view"] == "/api/files/view/orders/1/as/a.png" and files[0]["note"] is None
    assert [f["key"] for f in files[2:]] == _FIRST_KEYS
    assert all("as_no" not in f and "view_only" not in f for f in files[2:])
    assert [{k: v for k, v in f.items() if k != "note"} for f in files[2:]] == base


def _office(order, name: str, kind: str | None = "drawing", file_type: str = "image") -> None:
    db_session.add(OrderAttachment(order_id=order.id, filename=name, file_type=file_type, file_size=1, category="as",
                                   as_kind=kind, storage_key=f"orders/office/{name}", thumbnail_key=None))
    db_session.commit()


def test_사무실이_올린_AS_도면도_시트에_나온다(client) -> None:
    """12-22 사장님 "정인숙은 as도면이 있는데 왜 표시가안돼" — 도면팀 차수 없이 첨부로만 있는 AS 도면."""
    user = _make_user(client, "as_sheet_office", "PRODUCTION")
    order = _seed_order()
    _make_as(order)
    _office(order, "office.png")
    _office(order, "photo.png", kind=None)  # AS 사진 · 동영상은 도면이 아니다
    _office(order, "clip.mp4", file_type="video")
    files = _view(client, order, user, notes=True)["drawing_files"]
    assert [f["key"] for f in files] == ["orders/office/office.png", *_FIRST_KEYS]
    assert (files[0]["kind"], files[0]["cap"], files[0]["view_only"], files[0]["note"]) == ("image", "AS 1", True, None)
    for url in (f"/erp/production/sheet/{order.id}", f"/erp/production/print/{order.id}"):
        html = client.get(url).get_data(as_text=True)
        assert "orders/office/office.png" in html and "photo.png" not in html, url
        assert "AS 도면도 AS 내용도 아직 없어요" not in html, url
    _make_as(order, files=_AS_FILES)
    sheet = _view(client, order, user)
    assert [f["key"] for f in sheet["drawing_files"][:3]] == ["orders/office/office.png", "orders/1/as/a.png", "orders/1/as/b.pdf"]
    assert [f["as_no"] for f in sheet["drawing_files"][:3]] == [1, 2, 3] and sheet["as_drawing_count"] == 3


def test_일반_주문은_AS_첨부가_있어도_시트에_안_나온다(client) -> None:
    user = _make_user(client, "as_sheet_plain", "PRODUCTION")
    order = _seed_order()
    _office(order, "office.png")
    assert [f["key"] for f in _view(client, order, user)["drawing_files"]] == _FIRST_KEYS


def test_AS_내용만_있으면_목록은_처음_도면만(client) -> None:
    user = _make_user(client, "as_sheet_b", "PRODUCTION")
    order = _seed_order()
    base = _view(client, order, user)["drawing_files"]
    _make_as(order, content="문짝 틀어짐")
    sheet = _view(client, order, user)
    assert sheet["is_as"] is True and sheet["as_content"] == "문짝 틀어짐" and sheet["as_drawing_count"] == 0
    assert sheet["drawing_files"] == base


def test_AS_도면도_내용도_없으면_빈_칸(client) -> None:
    user = _make_user(client, "as_sheet_c", "PRODUCTION")
    order = _seed_order()
    _make_as(order)
    sheet = _view(client, order, user)
    assert (sheet["is_as"], sheet["as_content"], sheet["as_drawing_count"]) == (True, "", 0)
    assert [f["key"] for f in sheet["drawing_files"]] == _FIRST_KEYS


def test_일반_주문은_AS_칸_빈_값_처음_도면_그대로(client) -> None:
    user = _make_user(client, "as_sheet_d", "PRODUCTION")
    order = _seed_order()
    sheet = _view(client, order, user)
    assert (sheet["is_as"], sheet["as_content"], sheet["as_drawing_count"]) == (False, "", 0)
    assert [f["key"] for f in sheet["drawing_files"]] == _FIRST_KEYS
    assert [f["no"] for f in sheet["drawing_files"]] == [1, 2, 3]
    assert all(set(f) == {"no", "key", "kind", "view", "thumb", "download", "label", "title"} for f in sheet["drawing_files"])


def test_장_수는_처음_도면_수_영어_보기도_안_깨진다(client) -> None:
    user = _make_user(client, "as_sheet_e", "PRODUCTION")
    order = _seed_order()
    before = _view(client, order, user)
    _make_as(order, files=_AS_FILES, content="문짝 틀어짐")
    for lang in ("ko", EN):
        sheet = _view(client, order, user, lang=lang)
        assert sheet["final_sheet_count"] == before["final_sheet_count"] == 3
        assert len(sheet["drawing_files"]) == 5
        assert sheet["drawing_files"][0]["cap"] == "AS 1" and sheet["as_content"] == "문짝 틀어짐"
        assert sheet["step_lines"].keys() == before["step_lines"].keys()
