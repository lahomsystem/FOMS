"""기사님 폰 '내 시공비' — 시공 건마다 고객 이름과 그날 시공한 도면이 보인다.

- 고객 이름은 줄마다, 도면은 주문마다 그날 마지막 시공 줄에 한 번만 붙는다. 주소 · 전화는 없다.
- 같은 주문이라도 다른 사람 품목의 도면은 빼고, 어느 품목 것인지 모르는 도면은 둔다.
- 도면은 저장된 주소가 아니라 파일 열쇠로 연다. 줄이 늘어도 읽는 횟수는 늘지 않는다.

저장소가 공개라 단가 · 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import copy
import re
import uuid

from sqlalchemy import event
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from models import Order, OrderAttachment
from tests.domains.test_installer_pay_api import _as_order
from tests.domains.test_installer_pay_closing import MONTH, _order, fakes  # noqa: F401 — fakes 는 픽스처
from tests.domains.test_installer_pay_day_close import _force, _phone_html, ctx, _fresh  # noqa: F401
from tests.domains.test_installer_pay_inquiry_guard import live_cache
from tests.domains.test_installer_pay_phone_view import _lines, _setup, _view


def _change(order_id: int, **sd) -> None:
    order = db_session.get(Order, order_id)
    order.structured_data = {**copy.deepcopy(order.structured_data), **sd}
    flag_modified(order, "structured_data")
    db_session.commit()


def _file(name: str, **more) -> dict:
    return {"key": f"orders/1/drawing/{name}.png", "filename": f"{name}.png", "view_url": "https://old.example/x", **more}


def _titles(line) -> list[str]:
    return [x["title"] for x in line["drawings"]]


def test_고객_이름은_줄마다_도면은_주문마다_한_번(app, fakes):  # noqa: F811
    client, _ = _setup(app)
    order_id = _order("한가람", workers=("가가",))
    _change(order_id, items=[{"product_name": "붙박이장", "spec_width": "3000"}, {"product_name": "신발장", "spec_width": "1200"}],
            drawing_current_files=[_file("앞면"), _file("옆면")])
    lines = [ln for ln in _lines(_view(app, client)) if ln["kind"] == "item"]
    assert [ln["customer"] for ln in lines] == ["한가람", "한가람"]
    assert [_titles(ln) for ln in lines] == [[], ["앞면.png", "옆면.png"]]
    assert all("/orders/1/drawing/" in x["url"] and "old.example" not in x["url"] for x in lines[1]["drawings"])


def test_다른_사람_품목의_도면은_보이지_않는다(app, fakes):  # noqa: F811
    client, _ = _setup(app)
    order_id = _order("한가람", workers=("가가", "나나"))
    mine, other = str(uuid.uuid4()), str(uuid.uuid4())
    _change(order_id, items=[{"uid": mine, "product_name": "붙박이장", "spec_width": "3000"},
                             {"uid": other, "product_name": "신발장", "spec_width": "1200"}],
            shipment={"construction_workers": ["가가", "나나"], "item_workers": {mine: ["가가"], other: ["나나"]}},
            drawing_current_files=[_file("내것", item_uids=[mine]), _file("남의것", item_uids=[other]), _file("모름")])
    shown = [title for ln in _lines(_view(app, client)) for title in _titles(ln)]
    assert shown == ["내것.png", "모름.png"]


def test_AS_방문이면_AS_도면이_앞에_온다(app, fakes):  # noqa: F811
    client, _ = _setup(app)
    order = _as_order("에이에스", workers=("가가",))
    db_session.flush()
    db_session.add(OrderAttachment(order_id=order.id, filename="as.pdf", file_type="file", category="as", as_kind="drawing",
                                   storage_key=f"orders/{order.id}/as/as.pdf"))
    order.structured_data = {**order.structured_data, "drawing_current_files": [_file("원래")]}
    db_session.commit()
    [line] = [ln for ln in _lines(_view(app, client)) if ln["kind"] == "as"]
    assert line["customer"] == "에이에스"
    assert [x["is_pdf"] for x in line["drawings"]] == [True, False] and _titles(line)[1] == "원래.png"


def test_일_마감한_날도_이름과_도면이_보이고_주소는_없다(ctx) -> None:  # noqa: F811
    _change(ctx.orders[0], drawing_current_files=[_file("앞면")])
    assert _force(ctx.desk).status_code == 201
    html = _phone_html(ctx)
    assert "손님하나 고객님" in html and "도면 1장" in html and "data-ip-draw" in html
    assert re.search(r'data-what1="3/5\([월화수목금토일]\) · 손님하나 고객님 · 붙박이장', html)
    assert "서울 어딘가" not in html and "010-0000-0000" not in html
    assert "손님둘" not in html   # 마감하지 않은 날


def test_주문이_늘어도_읽는_횟수가_같다(app, fakes):  # noqa: F811
    client, _ = _setup(app)

    def reads() -> int:
        live_cache.drop()
        count = [0]

        def seen(_conn, _cur, sql, *_rest):
            count[0] += 1 if "order_attachments" in sql or "FROM orders" in sql else 0

        engine = db_session.get_bind()
        event.listen(engine, "before_cursor_execute", seen)
        try:
            assert client.get(f"/erp/my-installer-pay?month={MONTH}").status_code == 200
        finally:
            event.remove(engine, "before_cursor_execute", seen)
        return count[0]

    for n in range(2):
        _change(_order(f"손님{n}", workers=("가가",)), drawing_current_files=[_file(f"f{n}")])
    reads()   # 처음 한 번만 읽는 설정을 미리 읽어 둔다
    few = reads()
    for n in range(2, 9):
        order_id = _order(f"손님{n}", workers=("가가",), day=f"{MONTH}-1{n}")
        db_session.add(OrderAttachment(order_id=order_id, filename=f"g{n}.png", file_type="image", category="drawing",
                                       storage_key=f"orders/{order_id}/drawing/g{n}.png"))
        db_session.commit()
    assert reads() == few
