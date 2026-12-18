"""시공완료 칩 목록은 시공일 최근순이다(2026-12-18 사장님 "시공 완료 후 AS 접수 건들이 완료 내역에 안 떠").

운영: 60일 안 완료 906건을 접수 최신순으로 줄 세워, 오래전에 접수해 12-16 에 끝낸 도농역 · 허진(AS 접수) ·
유강희가 2 · 4쪽, 300건 밖으로 밀려 완료 내역에서 안 보였다.
"""
from __future__ import annotations

import datetime

from db import db_session
from foms.services.construction_read_model import list_sort_for_stage
from models import Order
from tests.domains.test_construction_dashboard_mobile import _login_plain_admin


def _done(name: str, created: datetime.datetime, cons_date: str, status: str = "COMPLETED") -> Order:
    order = Order(
        received_date=created.date().isoformat(), customer_name=name, phone="010-0000-0000", address="Seoul",
        product="붙박이장", status=status, manager_name="Bob", is_erp_order=True, erp_stage_code="COMPLETED",
        erp_construction_date=cons_date, created_at=created,
        structured_data={"workflow": {"stage": "COMPLETED"}, "schedule": {"construction": {"date": cons_date}}},
    )
    db_session.add(order)
    return order


def test_done_chip_lists_recently_finished_old_order_on_first_page(client, monkeypatch) -> None:
    _login_plain_admin(client)
    today = datetime.date.today()
    base = datetime.datetime.combine(today - datetime.timedelta(days=50), datetime.time(9))
    # 오래전에 접수해 어제 끝냈고 AS 가 들어온 집(운영 허진 · 도농역 꼴)
    late = _done("늦게 끝낸 AS 집", base, (today - datetime.timedelta(days=1)).isoformat(), status="AS_RECEIVED")
    # 나중에 접수했지만 더 일찍 끝낸 집 55채 — 접수 최신순이면 1쪽(50)을 채운다
    for i in range(55):
        _done(f"먼저 끝낸 집 {i}", base + datetime.timedelta(days=1, minutes=i),
              (today - datetime.timedelta(days=10)).isoformat())
    db_session.commit()

    body = client.get("/erp/construction/dashboard?stage=시공완료").get_data(as_text=True)

    assert f'data-order-id="{late.id}"' in body, "어제 끝낸 집이 완료 목록 1쪽에 없음(접수 최신순 회귀)"


def test_list_sort_keeps_chosen_sort_and_other_chips() -> None:
    assert list_sort_for_stage("시공완료") == {"sort": "construction_date", "sort_dir": "desc"}
    assert list_sort_for_stage("시공완료", "measure_date", "asc") == {"sort": "measure_date", "sort_dir": "asc"}
    assert list_sort_for_stage("시공대기") == {"sort": "", "sort_dir": "asc"}
    assert list_sort_for_stage("") == {"sort": "", "sort_dir": "asc"}
