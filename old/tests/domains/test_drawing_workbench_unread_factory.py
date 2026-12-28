"""도면 작업실 "미확인 요청 N건" 이 공장 수정 요청(미완료)도 센다 — 영업 요청만 세던 0건 결함 회귀 시험."""
from __future__ import annotations

import datetime
import re

import pytest

from foms.services.datetime_kst import now_utc_naive
from tests.support.drawing_fix_workbench_seed import day, factory_request, login, make_order, make_user, patch, sd_of
from tests.support.rendered_contexts import captured


def _ago(hours: int) -> str:
    return (now_utc_naive() - datetime.timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")


@pytest.fixture(autouse=True)
def _login(client):
    login(client, make_user("김도면", team="DRAWING"))


def _header(client, oid: int) -> int:
    html = client.get(f"/erp/drawing-workbench/{oid}").get_data(as_text=True)
    return int(re.search(r"미확인 요청 (\d+)건", html).group(1))


def _list_unread(client, app, oid: int) -> int:
    with captured(app) as recorded:
        assert client.get("/erp/drawing-workbench?status=PRODUCTION").status_code == 200
    rows = [r for ctx in recorded for r in (ctx.get("rows") or []) if isinstance(r, dict) and r.get("id") == oid]
    assert rows, "목록에 주문이 없다"
    return rows[0]["unread_count"]


def test_factory_open_requests_are_counted_in_detail_header_and_list(client, app):
    oid = make_order(3, cdate=day(5), extra={"drawing_fix": {"requests": [
        factory_request(_ago(3), ["sheet:s0"], [1]),
        factory_request(_ago(2), ["sheet:s1"], [2]),
        factory_request(_ago(1), ["sheet:s2"], [3], state="rejected")]}})        # 반려는 세지 않는다
    assert _header(client, oid) == 2
    assert _list_unread(client, app, oid) == 2


def test_header_count_drops_when_factory_request_is_checked_or_rejected(client, app):
    oid = make_order(3, cdate=day(5), extra={"drawing_fix": {"requests": [
        factory_request(_ago(3), ["sheet:s0"], [1]), factory_request(_ago(2), ["sheet:s1"], [2])]}})
    assert _header(client, oid) == 2
    requests = sd_of(oid)["drawing_fix"]["requests"]
    requests[0]["checked"] = True                                              # [반영 완료]
    requests[1]["state"] = "rejected"                                          # [요청 반려]
    patch(oid, drawing_fix={"requests": requests})
    assert _header(client, oid) == 0
    assert _list_unread(client, app, oid) == 0
