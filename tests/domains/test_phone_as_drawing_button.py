"""폰 시공 탭 AS 방문 카드의 도면 단추 · 현장 상세 도면 탭의 AS 도면(사장님 2026-12-21
"고동일 > AS 도면이 있어 > 시공 탭에도 AS 도면 있으면 표기 해 줘 > 지금은 도면 없음으로 표기 돼").

- AS 방문 카드에 AS 도면이 있으면 단추가 'AS 도면 1'이고 '도면 없음'이 없다.
- 대조군: AS 도면이 없으면 '도면 없음' 그대로 · AS 방문이 아닌 카드는 AS 도면이 있어도 손대지 않는다.
- 규칙은 기사님 폰 AS 탭(as_installer_detail)과 같다: 사무실이 올린 AS 도면(동영상 빼고) + 그만두지 않은 도면팀 차수.
- 첨부는 AS 방문 집만 모아 쿼리 한 번 · AS 방문 집이 없으면 쿼리 0번.
- 현장 상세 도면 탭은 AS 도면이 맨 앞이다. 이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

from sqlalchemy import event

from db import db_session
from foms.services.construction.as_visit_drawings import OFFICE_TITLE, as_drawing_items, attach_as_drawings
from foms.services.orders import as_drawing
from models import OrderAttachment
from tests.domains.test_as_cancel import _order
from tests.domains.test_as_done_phone_screen import _as_site, _site

TEMPLATE = "construction/partials/mobile_site_card.html"
AS_CARD = {"id": 2208, "customer": "가짜고객", "day": "2026-12-23", "drawing_missing": True, "phase": "wait",
           "phase_label": "AS 방문", "as_visit": True, "address": "가짜시 가짜로 1", "map_query": "가짜시 가짜로 1"}


def _card(app, card: dict) -> str:
    with app.test_request_context():
        mod = app.jinja_env.get_template(TEMPLATE).make_module({"flag_remake": True})
        return str(mod.site_card(card, can=True, compact=False))


def _att(order_id: int, *, kind: str | None = "drawing", category: str = "as", file_type: str = "image",
         key: str = "as/dw1.png") -> None:
    db_session.add(OrderAttachment(order_id=order_id, filename="dw.png", file_type=file_type, category=category,
                                   storage_key=key, as_kind=kind, file_size=10))
    db_session.commit()


class _Row:
    def __init__(self, oid: int, sd: dict | None = None) -> None:
        self.id, self.structured_data = oid, sd or {}


def _count_queries(fn) -> int:
    seen: list[str] = []
    engine = db_session.get_bind()

    def _hook(conn, cursor, statement, *a) -> None:
        if "order_attachments" in statement:
            seen.append(statement)

    event.listen(engine, "before_cursor_execute", _hook)
    try:
        fn()
    finally:
        event.remove(engine, "before_cursor_execute", _hook)
    return len(seen)


def test_as_card_with_as_drawing_shows_as_drawing_button(app) -> None:
    html = _card(app, {**AS_CARD, "as_drawing_count": 1})
    assert "AS 도면 1" in html and "도면 없음" not in html and "data-fld-as-drawing" in html
    assert "tab=drawing" in html  # 누르면 현장 상세 도면 탭(AS 도면이 맨 앞)


def test_as_card_without_as_drawing_keeps_missing(app) -> None:
    html = _card(app, {**AS_CARD, "as_drawing_count": 0})
    assert "도면 없음" in html and "AS 도면" not in html  # 대조군
    assert "도면 없음" in _card(app, AS_CARD)  # 값이 아예 없어도 예전 그대로


def test_non_as_card_is_not_touched(app) -> None:
    html = _card(app, {**AS_CARD, "as_visit": False, "phase_label": "시공대기", "as_drawing_count": 2})
    assert "도면 없음" in html and "AS 도면" not in html


def test_items_follow_as_installer_rule() -> None:
    class _A:
        storage_key, thumbnail_key = "as/office.png", None

    sd = {"as_drawing": {"rounds": [
        {"round_id": "r1", "status": as_drawing.STATUS_CANCELLED, "files": [{"key": "dw/cancelled.png"}]},
        {"round_id": "r2", "status": as_drawing.STATUS_TRANSFERRED, "files": [{"key": "dw/r2.png"}, {"key": ""}]},
    ]}}
    items = as_drawing_items(sd, [_A()])
    assert [i["url"] for i in items] == ["/api/files/view/as/office.png", "/api/files/view/dw/r2.png"]
    assert items[0]["title"] == OFFICE_TITLE and items[1]["title"].endswith("차 AS 도면")
    assert as_drawing_items({}, []) == []


def test_attach_reads_attachments_once_only_for_as_visit(app) -> None:
    as_a, as_b, plain = _order(), _order(), _order()
    _att(as_a)
    _att(as_a, file_type="video", key="as/movie.mp4")  # 동영상은 도면으로 세지 않는다
    _att(as_b, kind=None, key="as/photo.png")  # AS 사진은 도면이 아니다(대조군)
    _att(plain, key="as/plain.png")  # AS 방문 카드가 아니면 보지 않는다
    cards = [{"id": as_a, "as_visit": True}, {"id": as_b, "as_visit": True}, {"id": plain, "as_visit": False}]
    rows = [_Row(as_a), _Row(as_b), _Row(plain)]
    assert _count_queries(lambda: attach_as_drawings(db_session, cards, rows)) == 1
    assert [c["as_drawing_count"] for c in cards] == [1, 0, 0]
    assert cards[0]["as_drawings"][0]["title"] == OFFICE_TITLE

    only_plain = [{"id": plain, "as_visit": False}]
    assert _count_queries(lambda: attach_as_drawings(db_session, only_plain, [_Row(plain)])) == 0
    assert only_plain[0]["as_drawing_count"] == 0


def test_site_detail_drawing_tab_puts_as_drawing_first(client, monkeypatch) -> None:
    oid = _as_site(client, monkeypatch)
    _att(oid, key="as/office-dw.png")
    html = _site(client, oid)
    panel = html.split('data-fld-panel="drawing"', 1)[1]
    assert "/api/files/view/as/office-dw.png" in panel.split("data-fld-index", 2)[1]  # 첫 장이 AS 도면
    assert f'alt="{OFFICE_TITLE}"' in panel


def test_pdf_as_drawing_is_not_drawn_as_broken_image(client, monkeypatch) -> None:
    """도면팀이 올린 PDF — 그림 칸에는 'PDF' 글자 그림, 크게 보기 창에는 넣지 않고 링크로 연다."""
    from foms.services.channel_draft_push import _infer_mime
    from foms.services.construction.as_installer_detail import _as_drawings

    sd = {"as_drawing": {"rounds": [{"round_id": "r1", "status": as_drawing.STATUS_TRANSFERRED,
                                     "files": [{"key": "dw/side.pdf"}, {"key": "dw/r1.png"}]}]}}
    pdf, png = as_drawing_items(sd, [])
    assert pdf["is_pdf"] and pdf["thumb"].startswith("data:image/svg+xml") and pdf["url"].endswith("/dw/side.pdf")
    assert not png["is_pdf"] and not png["thumb"].startswith("data:")
    assert [i["src"].startswith("data:") for i in _as_drawings(sd)["items"]] == [True, False]
    assert _infer_mime("AS-1.pdf", "image") == "application/pdf"

    oid = _as_site(client, monkeypatch)
    _att(oid, key="as/office-dw.pdf", file_type="file")
    _att(oid, key="as/office-dw2.png")
    panel = _site(client, oid).split('data-fld-panel="drawing"', 1)[1].split('data-fld-panel="info"', 1)[0]
    assert 'src="/api/files/view/as/office-dw.pdf"' not in panel.replace("data-fld-src", "data-x")
    assert 'href="/api/files/view/as/office-dw.pdf"' in panel
    assert 'data-foms-erp-attachment-view-url="/api/files/view/as/office-dw.pdf"' not in panel
    assert 'data-foms-erp-attachment-view-url="/api/files/view/as/office-dw2.png"' in panel
