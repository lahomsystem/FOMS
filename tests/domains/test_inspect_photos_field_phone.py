"""최종 검수 사진 — 시공기사님 폰의 출고 탭 · 시공 탭(설계서 docs/specs/2026-12-23-production-inspect-photos_SPEC.md §7).

- 출고: 목록 줄 둘째 줄 끝에 장수, 세부 창에 '공장 검수 사진' 칸(없으면 안내 글).
- 시공: 카드에 [공장 검수 사진 n](없으면 단추 없음), 현장 상세에 도면마다 한 칸.
- 보기만 한다 — 올리기 · 지우기 단추가 없다. 남이 맡은 도면은 시공팀에게 사진도 장수도 안 보인다.
이름 · 주소는 지어낸 값.
"""
from __future__ import annotations

import copy
import html
import json
import re
from types import SimpleNamespace

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.construction import my_drawings
from foms.services.orders.drawing_fix import fix_ident
from foms.services.production.inspect_photo_field import field_view
from models import Order, ProductionInspectPhoto
from tests.domains import test_construction_my_drawings as mine
from tests.domains import test_item_construction_screens as cons
from tests.domains import test_shipment_phone_schedule as ship
from tests.support.dashboard_cache_reset import reset_dashboard_cache as _reset_cache  # noqa: F401 — autouse fixture

_NEW_TABLE = "FROM production_inspect_photos"


def _drawings(oid: int, n: int) -> list[dict]:
    """주문에 확정 도면 n 장을 붙인다."""
    row = db_session.get(Order, oid)
    sd = copy.deepcopy(row.structured_data)
    sd["drawing_current_files"] = [{"key": f"orders/{oid}/drawings/d{i}.png", "filename": f"도면{i}.png", "sheet_id": f"sh{oid}_{i}"}
                                   for i in range(n)]
    row.structured_data = sd
    flag_modified(row, "structured_data")
    db_session.commit()
    return sd["drawing_current_files"]


def _photo(oid: int, entry: dict, name: str, *, by: str = "가짜검수", gone: bool = False) -> None:
    from foms.services.datetime_kst import now_utc_naive

    db_session.add(ProductionInspectPhoto(
        order_id=oid, drawing_ident=fix_ident(entry), drawing_key=entry["key"], factory=1, file_size=10,
        storage_key=f"orders/{oid}/inspect/{name}.jpg", filename=f"{name}.jpg", created_by_name=by,
        deleted_at=now_utc_naive() if gone else None))
    db_session.commit()


def _viewer(body: str) -> list[dict]:
    """화면에 실린 크게 보기 사진들(첫 칸)."""
    return json.loads(html.unescape(re.search(r'data-insp-photos="([^"]*)"', body).group(1)))


def _counts(body: str) -> list[str]:
    return re.findall(r'aria-label="검수 사진 (\d+)장"', body)


# --------------------------------------------------------------------------- #
# 출고 탭
# --------------------------------------------------------------------------- #

def test_출고_줄은_있는_주문만_장수를_적고_쿼리는_주문_수와_상관없다(app, client, monkeypatch):
    ids = ship._seed()
    ship._login(client, monkeypatch, on=True)
    url = f"{ship.URL}?date={ship._d(0)}"
    assert _counts(ship._get(client, url)) == []
    zero = [s for s in ship._statements(client, url) if _NEW_TABLE in s]
    for name in ("ready", "go", "make"):
        first, second = _drawings(ids[name], 2)
        _photo(ids[name], first, f"{name}1")
        _photo(ids[name], second, f"{name}2")
        _photo(ids[name], second, f"{name}x", gone=True)
    body = ship._get(client, url)
    assert _counts(body) == ["2", "2", "2"]  # 지운 사진은 세지 않는다
    seen = ship._statements(client, url)
    assert len(zero) == len([s for s in seen if _NEW_TABLE in s]) == 1
    assert "inspect-photo-viewer.js" in body and "inspect-photo-open.js" in body and "foms-inspect-viewer.css" in body


def test_출고_세부_창은_도면마다_보이고_없으면_안내_글(app, client, monkeypatch):
    ids = ship._seed()
    ship._login(client, monkeypatch, on=True)
    body = ship._sheet(client, ids["ready"], ship._d(0))
    assert "아직 올라온 사진이 없습니다." in body and _viewer(body) == []
    first, second = _drawings(ids["ready"], 2)
    _photo(ids["ready"], second, "b1", by="가짜둘째")
    _photo(ids["ready"], first, "a1")
    _photo(ids["ready"], first, "a2")
    body = ship._sheet(client, ids["ready"], ship._d(0))
    assert "공장 검수 사진 3장" in body and "아직 올라온 사진이 없습니다." not in body
    assert body.index("도면 1/2 · 검수 가짜검수") < body.index("도면 2/2 · 검수 가짜둘째")
    assert re.findall(r'data-insp-at="(\d)"', body) == ["0", "1", "2"]
    shown = _viewer(body)
    assert [re.search(r"/(\w\d)\.jpg", p["url"]).group(1) for p in shown] == ["a1", "a2", "b1"]  # 단추 차례 = 크게 보기 차례
    assert shown[0]["title"] == f"가짜준비 #{ids['ready']}" and shown[2]["sub"].startswith("도면 2/2 · ")
    assert "사진 지우기" not in body and "카메라로 찍기" not in body


# --------------------------------------------------------------------------- #
# 시공 탭
# --------------------------------------------------------------------------- #

@pytest.fixture
def phone(client, monkeypatch):
    user = cons._login(client)
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id))
    cons._cookies(client, cons._PHONE)
    return lambda query="": client.get(cons.URL + query, headers=cons._PHONE_UA).get_data(as_text=True)


def _site() -> int:
    """오늘 시공하는 집."""
    sd = cons._plain_sd(stage="CONSTRUCTION")
    sd["schedule"]["construction"]["date"] = cons._d(0)
    return cons._order(sd, "CONSTRUCTION", [cons._d(0)])


def _card(body: str, oid: int) -> str:
    start = re.search(rf'<article class="fld-card[^"]*" data-order-id="{oid}"', body).start()
    return body[start:body.index("</article>", start)]


def test_시공_카드는_사진이_있을_때만_단추가_있다(phone):
    with_photo, without = _site(), _site()
    entry = _drawings(with_photo, 1)[0]
    _photo(with_photo, entry, "a1")
    _photo(with_photo, entry, "a2")
    body = phone()
    card = _card(body, with_photo)
    assert "공장 검수 사진 2</button>" in card and len(_viewer(card)) == 2
    assert "data-insp-photos" not in _card(body, without)
    assert "inspect-photo-viewer.js" in body and "inspect-photo-open.js" in body and "foms-inspect-viewer.css" in body


def test_시공_상세는_도면마다_한_칸이고_없으면_안내_글(phone):
    oid = _site()
    query = f"?focus_order={oid}&date={cons._d(0)}"
    first, second = _drawings(oid, 2)
    assert "공장 검수 사진이 아직 없습니다." in phone(query)
    _photo(oid, first, "a1")
    _photo(oid, second, "b1")
    body = phone(query)
    assert "공장 검수 사진 1장 · 도면 1/2 · 가짜검수" in body and "공장 검수 사진 1장 · 도면 2/2 · 가짜검수" in body
    assert "공장 검수 사진이 아직 없습니다." not in body
    assert re.findall(r'data-insp-at="(\d)"', body) == ["0", "1"] and len(_viewer(body)) == 2


def test_도면_없이_만든_주문은_도면_번호_대신_도면_없음이라고_적는다(app, client, monkeypatch, phone):
    from foms.services.production.order_card import order_entry

    ids = ship._seed()
    ship._login(client, monkeypatch, on=True)
    _photo(ids["ready"], order_entry(), "o1")
    body = ship._sheet(client, ids["ready"], ship._d(0))
    assert "도면 없음 · 검수 가짜검수" in body and "도면 1/1" not in body
    assert _viewer(body)[0]["sub"].startswith("도면 없음 · ")
    oid = _site()
    _photo(oid, order_entry(), "o2")
    assert "공장 검수 사진 1장 · 도면 없음 · 가짜검수" in phone(f"?focus_order={oid}&date={cons._d(0)}")


# --------------------------------------------------------------------------- #
# 남이 맡은 도면
# --------------------------------------------------------------------------- #

def test_시공팀에게는_남이_맡은_도면의_사진도_장수도_안_보인다(monkeypatch):
    monkeypatch.setattr(my_drawings, "current_separate_map", lambda: {})
    order = mine._order()
    order.id, order.customer_name = 7, "가짜나눔"
    rows = [SimpleNamespace(id=i, order_id=7, drawing_ident=fix_ident(e), storage_key=f"orders/7/inspect/{e['sheet_id']}.jpg",
                            created_by_name="가짜검수", created_at=None)
            for i, e in enumerate(order.structured_data["drawing_current_files"])]

    def _seen(team: str, role: str = "STAFF", day: str = "2026-12-14") -> list[str]:
        user = SimpleNamespace(name="병기사", username="병기사", team=team, role=role)
        view = field_view(order, rows, user=user, day=day)
        assert view["count"] == len(view["viewer"]) == sum(len(g["photos"]) for g in view["groups"])
        return [re.search(r"(s\d)\.jpg", p["url"]).group(1) for p in view["viewer"]]

    every = ["s0", "s1", "s3", "s4", "s5", "s6"]
    assert _seen("CONSTRUCTION") == ["s3", "s4", "s5"]  # 도면 목록이 보여 주는 장과 같다
    assert _seen("CS") == _seen("CONSTRUCTION", role="ADMIN") == _seen("CONSTRUCTION", day="") == every
