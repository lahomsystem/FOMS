"""기사님 폰 '내 시공비' — 회계팀이 고친 금액과 까닭이 기사님께 보인다.

- 운임 · 품목 · 채움을 고치면 '원래 금액 → 고친 금액'과 까닭이 그 줄에 붙는다. 고친 직원 이름은 넣지 않는다.
- 까닭을 굳히지 않던 때 마감한 날도 보인다. 0원으로 고친 운임도 줄을 남긴다. 취소한 고침은 보이지 않는다.

저장소가 공개라 단가 · 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import copy
import re

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from models import SystemSetting, User
from tests.domains.test_installer_pay_closing import DAY, RATE, URL, fakes  # noqa: F401 — fakes 는 픽스처
from tests.domains.test_installer_pay_day_close import _force, _phone_html, _view, ctx, _fresh  # noqa: F401
from tests.domains.test_installer_pay_inquiry_guard import _day_lines, live_cache

WHY = "실운행거리가 더 길었음"
_NEW_KEYS = ("fill_auto", "freight_overridden", "freight_auto", "override_entry_id", "auto_amount")


def _fix(ctx, target, amount, day=DAY, reason=WHY, **more):  # noqa: F811
    resp = ctx.desk.post(f"{URL}/entries", json={"kind": "OVERRIDE", "override_target": target, "work_date": day,
                                                 "worker_name": "가가", "amount": amount, "reason": reason, **more})
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["data"]["entry"]["id"]


def _fix_item(ctx, amount, day=DAY, **more):  # noqa: F811
    line = _view(ctx.desk, day)["people"][0]["days"][0]["lines"][0]
    return _fix(ctx, "ITEM", amount, day, order_id=line["order_id"], item_ref=line["item_ref"], auto_amount=line["amount"],
                snapshot={"item_name": line["item_name"], "units": line["units"], "item_units": line["item_units"],
                          "amount": line["amount"]}, **more)


def _notes(html: str) -> list[str]:
    """고친 내역 글만 — 태그와 줄바꿈을 걷어 낸다."""
    found = re.findall(r'<div class="foms-ip__edit">(.*?)</div>', html, re.S)
    return [" ".join(re.sub(r"<[^>]+>", " ", text).split()) for text in found]


def _forget_new_keys(node):
    """까닭을 굳히지 않던 때 마감한 날처럼, 새로 굳히는 칸을 지운다."""
    if isinstance(node, dict):
        return {k: _forget_new_keys(v) for k, v in node.items() if k not in _NEW_KEYS}
    return [_forget_new_keys(v) for v in node] if isinstance(node, list) else node


def test_고친_운임과_품목은_원래_금액과_까닭이_함께_보인다(ctx) -> None:  # noqa: F811
    _fix(ctx, "FREIGHT", 60_000, auto_amount=0)
    _fix_item(ctx, 77_000, reason="현장에서 더 맞춤")
    assert _force(ctx.desk).status_code == 201
    html = _phone_html(ctx)
    notes = _notes(html)
    assert len(notes) == 2, notes
    assert any(f"{RATE * 10:,}원 → 77,000원" in n and "까닭: 현장에서 더 맞춤" in n for n in notes), notes
    assert any("→ 60,000원" in n and f"까닭: {WHY}" in n for n in notes), notes
    assert db_session.get(User, ctx.user.id).name not in html


def test_까닭을_굳히지_않던_때_마감한_날도_보인다(ctx) -> None:  # noqa: F811
    _fix(ctx, "FREIGHT", 60_000, auto_amount=0)
    _fix_item(ctx, 77_000)
    assert _force(ctx.desk).status_code == 201
    fresh = _notes(_phone_html(ctx))
    row = db_session.query(SystemSetting).filter(SystemSetting.setting_key.like(f"installer_pay%rows%{DAY}")).one()
    row.setting_value = _forget_new_keys(copy.deepcopy(row.setting_value))
    flag_modified(row, "setting_value")
    db_session.commit()
    live_cache.drop()
    assert _notes(_phone_html(ctx)) == fresh and len(fresh) == 2


def test_0원으로_고친_운임도_까닭을_볼_수_있다() -> None:
    day = {"day": DAY, "lines": [], "freight": 0, "freight_edit": {"before": 50_000, "after": 0, "reason": "회사 차로 감"}}
    [line] = _day_lines(day, True)
    assert (line["name"], line["won"]) == ("운임", "0원")
    assert line["edit"] == {"change": "50,000원 → 0원", "reason": "회사 차로 감"}


def test_취소한_고침은_보이지_않는다(ctx) -> None:  # noqa: F811
    entry_id = _fix(ctx, "FREIGHT", 60_000, auto_amount=0)
    assert ctx.desk.post(f"{URL}/entries/{entry_id}/void", json={"reason": "잘못 넣음"}).status_code == 200
    assert _force(ctx.desk).status_code == 201
    assert _notes(_phone_html(ctx)) == []


def test_고친_것이_없으면_아무것도_붙지_않는다(ctx) -> None:  # noqa: F811
    assert _force(ctx.desk).status_code == 201
    assert _notes(_phone_html(ctx)) == []
