"""도면 마감 알림 — 사람마다 하루 한 줄로 모은 글과 사람이 쓰지 않는 계정 빼기(설계서 2026-11-22 §9-3 · §9-4 · §9-6).

때 · 기록은 ``test_drawing_deadline_alert.py``, 폰 글 · 링크는 ``…_kind.py``. 이름은 모두 지어낸 값이다.
날(2026-11): 월 11/23 이 마감인 시공은 수 11/25, 11/24 · 11/23 시공은 이미 마감이 지났다.
"""
from __future__ import annotations

import pytest

from db import db_session
from foms.services.erp_permissions import ADMIN_EXTRA_MINE_MANAGER_NAME
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from foms.services.integrations.naver_commerce.constants import OWNER_USERNAME
from foms.services.notifications import drawing_deadline_alert as alert
from foms.services.notifications.drawing_notice_target import drawing_notice_target, notice_target_user_ids
from models import Order, SystemSetting
from tests.support.drawing_deadline_seed import (
    at,
    change_order,
    enable,
    make_order,
    make_user,
    rows,
    run,
    seed_world,
    state,
    texts,
)

MON = at("2026-11-23", 8, 2)
NAVER = "미배정 (네이버 수집)"


@pytest.fixture
def world(app, monkeypatch):
    enable(monkeypatch)
    return seed_world()


def _mine(world, customer, day="2026-11-25", **kw):
    """장가짜가 그리고 이가짜가 판 주문."""
    return make_order(customer, day, assignees=((world["draw"], "장가짜"),), **kw)


def _got(world) -> dict[str, int]:
    """받은 사람 이름표 → 받은 알림 수."""
    names = {v: k for k, v in world.items()}
    out: dict[str, int] = {}
    for note in rows():
        out[names[note.target_user_id]] = out.get(names[note.target_user_id], 0) + 1
    return out


def test_여러_건이면_사람마다_한_줄로_모은다(world):
    today1, late1, today2 = (_mine(world, "가가짜"), _mine(world, "나가짜", "2026-11-24"),
                             _mine(world, "다가짜", manager="영가짜"))
    got = run(MON)
    assert _got(world) == {"draw": 1, "sales": 1, "sales2": 1}
    assert (got["sent"], got["notifications"]) == (3, 3)
    now = "지금: 도면 수정 중 · 도면 장가짜 · 영업"
    assert texts(world["draw"]) == [("도면이 안 내려온 주문 3건", "\n".join([
        "오늘 마감 2건 · 마감 지난 것 1건이에요.",
        f"#{late1} 나가짜 — 11/24 (화) 시공, 마감 1일 넘김. {now} 이가짜",
        f"#{today1} 가가짜 — 11/25 (수) 시공, 오늘까지. {now} 이가짜",
        f"#{today2} 다가짜 — 11/25 (수) 시공, 오늘까지. {now} 영가짜",
    ]))]
    assert texts(world["sales"])[0][0] == "도면이 안 내려온 주문 2건"
    title, body = texts(world["sales2"])[0]  # 하나뿐인 사람은 주문 하나짜리 글 그대로
    assert title == "오늘 도면 마감이에요" and body.startswith(f"#{today2} 다가짜 · 붙박이장 — 11/25 (수) 시공이라 오늘(11/23 월)까지")
    assert {n.target_user_id: n.order_id for n in rows()} == {
        world["draw"]: None, world["sales"]: None, world["sales2"]: today2}


def test_기록은_모아_보내도_주문마다_남는다(world):
    one, two = _mine(world, "가가짜"), _mine(world, "나가짜", "2026-11-24", manager="영가짜")
    run(MON)
    assert {key: value["to"] for key, value in state().items()} == {
        f"{one}:2026-11-23:am": ["장가짜", "이가짜"], f"{two}:2026-11-23:late": ["장가짜", "영가짜"]}


@pytest.mark.parametrize("days,head", [
    (("2026-11-25", "2026-11-25"), "오늘 마감 2건이에요."),
    (("2026-11-24", "2026-11-23"), "마감 지난 것 2건이에요."),
])
def test_없는_쪽_건수는_적지_않는다(world, days, head):
    for day in days:
        _mine(world, "가가짜", day)
    run(MON)
    assert texts(world["draw"])[0][1].split("\n")[0] == head


@pytest.mark.parametrize("count,tail", [(5, None), (6, "그 밖에 1건이 더 있어요."), (8, "그 밖에 3건이 더 있어요.")])
def test_다섯_건까지만_적고_나머지는_수로_적는다(world, count, tail):
    ids = [_mine(world, "가가짜") for _ in range(count)]
    run(MON)
    title, body = texts(world["draw"])[0]
    lines = body.split("\n")
    assert title == f"도면이 안 내려온 주문 {count}건" and lines[0] == f"오늘 마감 {count}건이에요."
    assert [line.split(" ")[0] for line in lines[1:6]] == [f"#{oid}" for oid in ids[:5]]
    assert lines[6:] == ([tail] if tail else [])


def test_허용_목록은_모으기_전에_거르고_건너뛴_사람은_한_번만_센다(world, monkeypatch):
    enable(monkeypatch, only=str(world["sales"]))
    ids = [_mine(world, "가가짜"), _mine(world, "나가짜")]
    got = run(MON)
    assert _got(world) == {"sales": 1} and got["skipped"] == 1
    assert [state()[f"{oid}:2026-11-23:am"] for oid in ids] == [
        {"at": "2026-11-23T08:02+09:00", "to": ["이가짜"], "skipped": 1}] * 2


def test_고른_뒤_잠금을_기다리는_사이_내려온_주문은_묶음에서_빠진다(world, monkeypatch):
    kept, gone = _mine(world, "가가짜"), _mine(world, "나가짜")
    lock = alert._lock_state_row

    def slow_lock(db):
        change_order(gone, stage="PRODUCTION")
        return lock(db)

    monkeypatch.setattr(alert, "_lock_state_row", slow_lock)
    assert run(MON)["sent"] == 1
    assert list(state()) == [f"{kept}:2026-11-23:am"] and {n.order_id for n in rows()} == {kept}


def _outsource(order_id):
    """그 주문의 시공을 외주에 맡긴 것으로 바꾼다."""
    order = db_session.get(Order, order_id)
    order.structured_data = {**order.structured_data, "shipment": {"construction_workers": ["가짜행거외주"]}}
    db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, version=1, setting_value={
        "separate_installers": [{"name": "가짜행거외주", "kind": "outsource"}]}))
    db_session.commit()


def test_외주_시공_주문은_묶음에_넣지_않는다(world):
    ours, outsourced = _mine(world, "가가짜"), _mine(world, "나가짜")
    _outsource(outsourced)
    assert run(MON)["due"] == 1
    assert list(state()) == [f"{ours}:2026-11-23:am"] and {n.order_id for n in rows()} == {ours}


def test_걸린_주문이_외주_시공뿐이면_아무에게도_안_보낸다(world):
    _outsource(_mine(world, "가가짜"))
    got = run(MON)
    assert (got["due"], got["sent"], got["notifications"]) == (0, 0, 0)
    assert rows() == [] and not state()


# --------------------------------------------------------------------------- #
# 사람이 쓰지 않는 계정
# --------------------------------------------------------------------------- #
@pytest.fixture
def with_accounts(world):
    """네이버 미배정 보류함 · 양산지사 계정이 영업팀에, 빠르기 재는 봇이 관리자에 함께 있다."""
    world["naver"] = make_user(NAVER, "SALES", username=OWNER_USERNAME)
    world["branch"] = make_user(ADMIN_EXTRA_MINE_MANAGER_NAME, "SALES")
    world["bot"] = make_user("재는봇", None, role="ADMIN", username="perfgate_ci")
    return world


@pytest.mark.parametrize("manager", ["", "없는사람", NAVER])
def test_영업팀_모두에게_갈_때_사람이_쓰지_않는_계정은_뺀다(with_accounts, manager):
    """담당이 네이버 보류함뿐인 주문은 담당이 빈 주문과 똑같이 영업팀이 받는다."""
    _mine(with_accounts, "가가짜", manager=manager)
    run(MON)
    assert _got(with_accounts) == {"draw": 1, "sales": 1, "sales2": 1}


def test_양산_주문은_관리자가_받고_양산지사_계정은_빠진다(with_accounts):
    _mine(with_accounts, "가가짜", manager=ADMIN_EXTRA_MINE_MANAGER_NAME)
    run(MON)
    assert _got(with_accounts) == {"admin": 1, "draw": 1}


def test_도면_담당이_없어_관리자가_받을_때도_사람이_쓰지_않는_계정은_뺀다(with_accounts):
    make_order("가가짜", "2026-11-25", assignees=())
    run(MON)
    got = _got(with_accounts)
    assert got["admin"] == 1 and got["draw"] == 1
    assert not {"naver", "branch", "bot"} & set(got)


def test_다른_도면_알림이_받는_사람은_그대로다(with_accounts):
    """빼는 것은 이 알림뿐 — 도면 전달 · 수정 · 취소가 쓰는 규칙은 그 계정들에도 간다."""
    oid = _mine(with_accounts, "가가짜", manager="")
    ids = notice_target_user_ids(db_session, drawing_notice_target(db_session, "", partner=False, order_id=oid), oid)
    assert {with_accounts["naver"], with_accounts["branch"]} <= ids
