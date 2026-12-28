"""보안 로그와 파일 열람 기록이 화면에 넘기는 값이 옛 코드와 같은지 본다.

같은 DB 와 같은 주소로 옛 view 와 새 view 를 차례로 부르고, 템플릿에 넘긴 값을 통째로 견준다.
"""
from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from flask import g, session

from db import db_session
from foms.areas.records.routes import file_access as new_files
from foms.areas.records.routes import security as new_security
from foms.areas.records.service.file_access import access_log_row, summarize_user_agent
from foms.areas.records.service.security_log import security_log_row
from foms.web.admin import audit as old
from models import AccessLog, SecurityLog
from tests.support.users import create_user
from tools.qa.fixtures import records

SECURITY = "/security_logs"
FILES = "/admin/file-access-logs"

PERIODS = [
    "?date_from=2026-12-16",
    "?date_to=2026-12-15",
    "?date_from=2026-12-16&date_to=2026-12-16",
    "?date_from=2026-12-31&date_to=2026-12-31",
    "?date_from=2027-01-01",
    "?date_from=2026-12-17&date_to=2026-12-15",
    "?date_from=2026-02-30&date_to=어제",
    "?date_from=%20%20",
]
PAGES = ["", "?page=2", "?page=3", "?page=99", "?page=0", "?page=-4", "?page=둘"]
SECURITY_URLS = [
    *PAGES, *PERIODS,
    "?include_denied=1", "?include_denied=", "?include_denied=1&search=권한",
    "?action=ACCESS_DENIED", "?action=CSRF_BLOCKED", "?action=IMPERSONATE", "?action=%20LOGIN_OK%20&page=2", "?action=없는행위",
    "?target_type=order", "?target_type=order&target_id=1", "?target_id=2", "?target_id=0", "?target_id=글",
    "?user_id=1", "?user_id=5", "?user_id=990001", "?user_id=글",
    "?search=시험영업", "?search=LOGIN", "?search=qa_", "?search=%25", "?search=전화&target_id=1", "?search=없는말",
    "?changed_field=schedule.measurement.date", "?changed_field=items[].width", "?changed_field=없는.칸",
    "?changed_value=2026-12-20", "?changed_value=2700&changed_field=items[].width", "?changed_value=2700&changed_field=없는.경로",
    "?changed_value=010-0000-1111", "?changed_field=parties.customer.phone", "?changed_value=%20",
    "?changed_field=schedule.measurement.date&date_from=2026-12-16&search=저장&target_type=order",
]
FILE_URLS = [
    *PAGES, *PERIODS,
    "?include_legacy=1", "?include_legacy=1&page=2", "?include_legacy=",
    "?action=FILE_VIEW", "?action=FILE_PRESIGNED", "?action=FILE_DOWNLOAD", "?action=주문 목록 조회", "?action=주문 목록 조회&include_legacy=1",
    "?user_id=1", "?user_id=5", "?user_id=글", "?order_id=1", "?order_id=19", "?order_id=0", "?order_id=글",
    "?storage_key=사진1", "?storage_key=시험도면", "?storage_key=%25", "?storage_key=orders/1&order_id=1&user_id=5&action=FILE_VIEW",
]


@pytest.fixture
def seeded(app):
    """견주기 도구가 쓰는 준비물과 같은 기록을 심고 관리자를 돌려준다."""
    with app.app_context():
        admin = create_user("rec-admin", "시험관리자", role="ADMIN")
        users = {key: create_user(who["username"], who["name"], role=who["role"], team=who["team"])
                 for key, who in records.LOGINS.items()}
        ctx = SimpleNamespace(db_session=db_session, user=admin, users=users)
        orders = [records.make_order(ctx, name) for name in ("시험손님가", "시험손님나", "<b>시험손님다</b>")]
        records.add_security_logs(ctx, orders)
        records.add_changes(ctx, orders)
        records.add_file_logs(ctx, orders)
        db_session.commit()
        yield admin


def _passed_to_screen(app, monkeypatch, module, view_name: str, url: str, user: Any) -> dict[str, Any]:
    passed: list[dict[str, Any]] = []

    def catch(_template: str, **values: Any) -> str:
        passed.append(values)
        return "그림"

    monkeypatch.setattr(module, "render_template", catch)
    with app.test_request_context(url):
        session["user_id"] = user.id
        g.current_user = user
        assert getattr(module, view_name)() == "그림"
    return passed[0]


@pytest.mark.parametrize("query", SECURITY_URLS)
def test_security_log_screen_gets_the_same_values(app, seeded, monkeypatch, query):
    before = _passed_to_screen(app, monkeypatch, old, "security_logs", SECURITY + query, seeded)
    after = _passed_to_screen(app, monkeypatch, new_security, "security_logs", SECURITY + query, seeded)
    assert after == before


@pytest.mark.parametrize("query", FILE_URLS)
def test_file_access_screen_gets_the_same_values(app, seeded, monkeypatch, query):
    before = _passed_to_screen(app, monkeypatch, old, "file_access_logs", FILES + query, seeded)
    after = _passed_to_screen(app, monkeypatch, new_files, "file_access_logs", FILES + query, seeded)
    logs = after.pop("logs")
    assert after == before
    assert [row["log"] for row in after["rows"]] == logs


def test_comparison_is_not_about_empty_lists(app, seeded, monkeypatch):
    """견줄 기록이 실제로 심겼는지 확인한다. 비어 있으면 위 시험이 모두 거저 통과한다."""
    security = _passed_to_screen(app, monkeypatch, new_security, "security_logs", SECURITY, seeded)
    files = _passed_to_screen(app, monkeypatch, new_files, "file_access_logs", FILES, seeded)
    assert (security["total_pages"], len(security["rows"])) == (3, 50)
    assert (files["total_pages"], len(files["rows"])) == (2, 50)
    assert security["changed_field_options"] and security["action_options"]


DETAILS: list[Any] = [
    None, {}, [], ["글"], "글", 3,
    {"field": "status", "after": "MEASURE"}, {"field": "status", "before": "RECEIVED"}, {"field": "status"},
    {"field": "", "after": "가"}, {"field": "status", "after": "MEASURE", "changes": []},
    {"field": "address", "before": None, "after": None}, {"field": 7, "after": 1},
    {"field": "address", "after": "가", "customer_name": "적힌이름"}, {"field": "address", "after": "가", "order_type": "AS"},
    {"changes": [{"path": "a.b", "before": 1, "after": 2}, "글", None, {}, {"path": None, "item": "장"}]},
    {"changes": [{"path": "a"}], "change_count": 9, "truncated": "8"}, {"changes": {}, "change_count": 0, "truncated": None},
    {"한글": "값", "묶음": {"가", }}, {1: "숫자 열쇠", "가": 2},
]


@pytest.mark.parametrize("detail", DETAILS)
@pytest.mark.parametrize("target", [("order", 1), ("order", 2), ("order", None), ("order", 0), ("user", 1), (None, None)])
def test_security_row_matches_for_every_kind_of_detail(app, detail, target):
    kind, number = target
    for message in ("주문 #1 수정", "주문 #2 상태 변경: RECEIVED → MEASURE", "", None):
        entry = SecurityLog(message=message, action="ORDER_FIELD_UPDATED", target_type=kind, target_id=number, detail=detail)
        assert security_log_row(entry, {1: "시험손님가"}) == old._security_log_row(entry, {1: "시험손님가"})


@pytest.mark.parametrize("detail", [None, {}, [], "글", {"storage_key": "가"}, {"order_id": 3}, {"order_id": "3"}, {"order_id": True},
                                    {"suppressed": 0}, {"storage_key": "가", "덧붙임": 1}])
@pytest.mark.parametrize("raw", [None, "", "{깨진", "[1]", "null", "3", '{"storage_key": "나", "order_id": 4}', '{"다른": 1}'])
def test_file_access_row_matches_for_every_kind_of_detail(detail, raw):
    entry = AccessLog(action="FILE_VIEW", detail=detail, additional_data=raw, user_agent=records.CHROME)
    assert access_log_row(entry) == old._access_log_row(entry)


@pytest.mark.parametrize("agent", [
    *records.AGENTS, "", "   ", " Chrome/ ", "Chrome/abc", "Chrome/12a.3", "Version/17", "Edg/ Chrome/3 Windows NT", "Windows NT",
    "Linux Android", "iPad Mac OS X", "chrome/12", "가" * 60, "Firefox/140Chrome/150",
])
def test_browser_summary_matches(agent):
    assert summarize_user_agent(agent) == old.summarize_user_agent(agent)
