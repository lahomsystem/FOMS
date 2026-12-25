"""작업대의 새 템플릿이 옛 템플릿과 같은 HTML 을 그리는지, 같은 값으로 나란히 그려 견준다."""

from __future__ import annotations

import re
from collections import Counter
from inspect import unwrap
from typing import Any

import pytest
from flask import g, render_template

from db import db_session
from foms.areas.naver.service.repay_marks import set_repay_expected, set_repay_settled
from foms.areas.naver_desk.routes import lookups, page, workbench
from models import ExternalOrderLink, User
from tests.areas.naver import shop
from tests.areas.naver.samples import link, order

#: 스크립트와 스타일은 파일을 옮겨서 싣는 줄이 다르다. 화면 시험(tests/frontend/naver_desk)이 따로 견준다.
LOADS = re.compile(r"<script\b(?![^>]*json).*?</script>|<link\b[^>]*>|<!--.*?-->", re.S)
#: 줄 번호를 물음표 뒤에 붙이는 주소.
PANES = {"pane": workbench.naver_ingest_triage_pane, "detail": page.naver_ingest_triage_detail}
QUERIES = ("", "?s=due", "?f=claim", "?f=new", "?tab=all", "?tab=all&status=FAILED", "?tab=all&q=홍길동", "?tab=all&place=PENDING")


def _plain(html: str) -> str:
    """싣는 줄과 설명글을 빼고 태그 둘레의 빈칸을 맞춘다."""
    return re.sub(r"\s*([<>])\s*", r"\1", re.sub(r"\s+", " ", LOADS.sub("", html)))


@pytest.fixture
def drawn(app, monkeypatch) -> Counter[str]:
    """새 코드가 화면을 그릴 때마다 옛 템플릿도 그려 견준다. 그린 수를 돌려준다."""
    count: Counter[str] = Counter()

    def both(name: str, **values: Any) -> str:
        new = render_template(name, **values)
        assert _plain(new) == _plain(render_template(shop.PAGES[name], **values))
        count[name] += 1
        return new

    for module in (page, workbench, lookups):
        monkeypatch.setattr(module, "render_template", both)
    return count


def _viewer(role: str) -> User:
    user = User(username="viewer", password="x", name="홍길동", role=role, team="SALES", is_active=True)
    db_session.add(user)
    db_session.flush()
    return user


def _fill(seed: int, count: int) -> list[int]:
    """집과 주문을 심고 볼 연결 줄의 번호를 준다. 깨진 처리 기록은 옛 화면도 그리지 못하므로 비운다."""
    links = shop.fill(seed, count)[1]
    for one in db_session.query(ExternalOrderLink):
        if isinstance((one.triage_state or {}).get("fulfillment"), str):
            one.triage_state = {}
    db_session.commit()
    return [one.id for one in links]


def _open(app: Any, user: User, url: str, view: Any, *args: Any) -> str:
    with app.test_request_context(url) as context:
        context.session["user_id"] = user.id
        g.current_user = user
        answer = view(*args)
        return answer if isinstance(answer, str) else answer.get_data(as_text=True)


@pytest.mark.parametrize("role", ["ADMIN", "STAFF"])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_작업대_화면이_옛_화면과_같다(app, drawn, monkeypatch, role, seed):
    monkeypatch.setenv("FOMS_NAVER_BULK_DISPATCH_ENABLED", "1" if role == "ADMIN" else "0")
    user = _viewer(role)
    _fill(seed, 30)
    pages = [_open(app, user, f"/admin/naver-ingest/triage{query}", workbench.render_workbench, db_session) for query in QUERIES]
    assert drawn["naver_desk/workbench.html"] == len(QUERIES)
    assert len(set(pages)) >= 4 and "dist/naver-desk.js" in pages[0]


@pytest.mark.parametrize("on", ["1", "0"])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_집마다_옆_창과_자세히_보기가_옛_화면과_같다(app, drawn, monkeypatch, seed, on):
    for name in ("RETURN_REJECT", "CANCEL_APPROVE", "RETURN_APPROVE", "PARTIAL_CLAIM"):
        monkeypatch.setenv(f"FOMS_NAVER_{name}_ENABLED", on)
    user = _viewer("ADMIN")
    ids = _fill(seed, 25)
    for one in ids:
        for name, view in PANES.items():
            _open(app, user, f"/admin/naver-ingest/triage/{name}?link_id={one}", unwrap(view))
        for words in ("김", "없는 주문"):
            _open(app, user, f"/admin/naver-ingest/{one}/order-search?q={words}", unwrap(lookups.naver_ingest_order_search), one)
    assert drawn == {name: len(ids) * (1 + name.endswith("seek.html")) for name in list(shop.PAGES)[1:]}


@pytest.mark.parametrize(("settled", "button"), [(False, 'data-settled="1">받음 처리<'), (True, 'data-settled="0">되돌리기<')])
def test_재결제를_기다리는_주문과_받은_주문의_옆_창이_옛_화면과_같다(app, drawn, settled, button):
    user = _viewer("ADMIN")
    waiting = order("MEASURE")
    house = link(waiting, "N-1", 1, "CANCEL_DONE")
    set_repay_expected(waiting, actor_user_id=user.id, note="계좌로 받기로 함")
    if settled:
        set_repay_settled(waiting, actor_user_id=user.id, actor_name="홍길동", note="계좌로 받음")
    db_session.commit()
    shown = _open(app, user, f"/admin/naver-ingest/triage/pane?link_id={house.id}", unwrap(PANES["pane"]))
    assert button in _plain(shown)
    assert sum(drawn.values()) == 1
