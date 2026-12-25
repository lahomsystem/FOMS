"""기록 보기 세 화면을 누가 열 수 있고, 무엇을 가리고, 날짜를 어디서 자르는지 본다."""
from __future__ import annotations

import datetime
import re

import pytest

from db import db_session
from models import AccessLog, OrderEvent, OrderFieldChange, SecurityLog
from tests.support.client_helpers import client_for_user_id_or_anon
from tests.support.users import create_user

SECURITY = "/security_logs"
FILES = "/admin/file-access-logs"
CHANGES = "/change-logs"
ADMIN_ONLY = [SECURITY, FILES]


def _security(message, moment="2026-12-15T03:00:00", **values):
    """moment 는 DB 에 적히는 시각(UTC)이다."""
    db_session.add(SecurityLog(message=message, timestamp=datetime.datetime.fromisoformat(moment), **values))
    db_session.commit()


def _opened(name, moment="2026-12-15T03:00:00", action="FILE_VIEW", **values):
    detail = {"storage_key": name, "order_id": 12}
    db_session.add(AccessLog(action=action, timestamp=datetime.datetime.fromisoformat(moment),
                             **{"detail": detail, "additional_data": f'{{"storage_key": "{name}"}}', **values}))
    db_session.commit()


def _table(html: str) -> str:
    """거르는 칸 말고 표 안의 글만."""
    return html.split("<tbody>", 1)[1].split("</tbody>", 1)[0]


@pytest.fixture
def admin(app):
    with app.app_context():
        client = client_for_user_id_or_anon(app, create_user("rec-admin", "시험관리자", role="ADMIN", returns="id"))
        yield lambda url: client.get(url).get_data(as_text=True)


@pytest.mark.parametrize("url", ADMIN_ONLY)
@pytest.mark.parametrize("role", ["MANAGER", "STAFF", "VIEWER", None])
def test_only_admins_open_the_audit_screens(app, url, role):
    with app.app_context():
        _security("남의 기록 하나", user_id=None)
        user_id = create_user(f"rec-{role}", role=role, returns="id") if role else None
        response = client_for_user_id_or_anon(app, user_id).get(url)
        assert response.status_code in (302, 403)
        assert "남의 기록 하나" not in response.get_data(as_text=True)


@pytest.mark.parametrize("url", ADMIN_ONLY)
def test_admin_opens_the_audit_screens(app, url):
    with app.app_context():
        client = client_for_user_id_or_anon(app, create_user("rec-boss", role="ADMIN", returns="id"))
        assert client.get(url).status_code == 200


@pytest.mark.parametrize("role", ["ADMIN", "MANAGER", "STAFF"])
def test_anyone_logged_in_opens_the_change_log(app, role):
    with app.app_context():
        client = client_for_user_id_or_anon(app, create_user("rec-who", "시험직원", role=role, returns="id"))
        response = client.get(CHANGES)
        html = response.get_data(as_text=True)
        assert response.status_code == 200
        assert "<strong>시험직원</strong>님이 수정한 내역" in html
        assert ("관리자는 모든 변경 로그를 조회할 수 있습니다." in html) is (role == "ADMIN")


def test_change_log_needs_login(app):
    response = client_for_user_id_or_anon(app, None).get(CHANGES)
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_change_log_list_holds_only_my_own_changes(app):
    """화면이 부르는 목록에 남이 바꾼 것은 섞이지 않는다. 관리자도 마찬가지다."""
    with app.app_context():
        mine = create_user("rec-mine", returns="id")
        boss = create_user("rec-boss2", role="ADMIN", returns="id")
        for user_id, reason in ((mine, "내가 적은 까닭"), (boss, "관리자가 적은 까닭")):
            db_session.add(OrderEvent(order_id=1, event_type="STAGE_CHANGED", payload={"reason": reason}, created_by_user_id=user_id,
                                      created_at=datetime.datetime(2026, 12, 15)))
        db_session.commit()
        for user_id in (mine, boss):
            answer = client_for_user_id_or_anon(app, user_id).get("/api/me/change-events?limit=200").get_json()
            assert answer["total"] == 1


# 우리 시각 12월 16일은 DB 에 적힌 시각으로 15일 15:00 부터 16일 15:00 바로 앞까지다.
AROUND_MIDNIGHT = (
    ("앞날끝", "2026-12-15T14:59:59.999999"), ("그날처음", "2026-12-15T15:00:00"),
    ("그날끝", "2026-12-16T14:59:59.999999"), ("다음날처음", "2026-12-16T15:00:00"),
)
PERIODS = [
    ("date_from=2026-12-16&date_to=2026-12-16", ["그날처음", "그날끝"]),
    ("date_from=2026-12-16", ["그날처음", "그날끝", "다음날처음"]),
    ("date_to=2026-12-16", ["앞날끝", "그날처음", "그날끝"]),
    ("date_from=2026-12-17&date_to=2026-12-15", []),
    ("date_from=2026-02-30&date_to=어제", ["앞날끝", "그날처음", "그날끝", "다음날처음"]),
]


@pytest.mark.parametrize(("period", "shown"), PERIODS)
@pytest.mark.parametrize(("url", "add"), [(SECURITY, _security), (FILES, _opened)])
def test_period_is_cut_at_our_midnight(admin, url, add, period, shown):
    for name, moment in AROUND_MIDNIGHT:
        add(name, moment)
    table = _table(admin(f"{url}?{period}"))
    assert [name for name, _ in AROUND_MIDNIGHT if name in table] == shown


def test_period_stays_in_the_boxes(admin):
    html = admin(f"{SECURITY}?date_from=2026-12-16&date_to=2026-12-17")
    assert re.search(r'name="date_from"[^>]*value="2026-12-16"', html)
    assert re.search(r'name="date_to"[^>]*value="2026-12-17"', html)


def test_account_switch_is_shown_with_who_did_it(admin):
    """관리자가 다른 계정으로 들어간 기록은 누가 누구로 들어갔는지까지 보인다."""
    boss = create_user("rec-switcher", "시험전환", role="ADMIN", returns="id")
    _security("관리자가 계정 전환: rec-switcher → rec-target", user_id=boss, action="IMPERSONATE", target_type="user", target_id=77,
              detail={"impersonator_id": boss, "target_username": "rec-target"})
    for url in (SECURITY, f"{SECURITY}?action=IMPERSONATE"):
        table = _table(admin(url))
        assert '<span class="badge bg-secondary" title="IMPERSONATE">계정 전환(대리 로그인)</span>' in table
        assert "user #77" in table
        assert "rec-switcher (시험전환)" in table
        assert "impersonator_id" in table


def test_blocked_attempts_are_left_out_until_asked(admin):
    _security("보통 기록", action="LOGIN_OK")
    _security("막힌 요청", action="ACCESS_DENIED")
    _security("깨진 요청", action="CSRF_BLOCKED")
    _security("권한 없는 접근 시도: /trash")
    _security("행위 없는 옛 기록")
    names = ("보통 기록", "막힌 요청", "깨진 요청", "권한 없는 접근 시도", "행위 없는 옛 기록")

    def seen(query):
        table = _table(admin(SECURITY + query))
        return [name for name in names if name in table]

    assert seen("") == ["보통 기록", "행위 없는 옛 기록"]
    assert seen("?include_denied=1") == list(names)
    assert seen("?action=ACCESS_DENIED") == ["막힌 요청"]


def test_old_free_text_records_with_personal_data_are_left_out_until_asked(admin):
    """파일을 연 기록이 아닌 예전 기록에는 고객 이름과 연락처가 글로 남아 있다."""
    _opened("시험도면.pdf")
    _opened("없음", action="주문 #12 수정 - 고객명: 시험손님가", detail=None, additional_data='{"전화": "010-0000-0000"}')
    plain = admin(FILES)
    assert "시험도면.pdf" in plain
    assert "시험손님가" not in plain
    assert "010-0000-0000" not in plain
    asked = admin(f"{FILES}?include_legacy=1")
    assert "010-0000-0000" in asked
    assert "시험도면.pdf" in asked


def test_files_are_found_by_exact_order_number(admin):
    _opened("열두번.pdf")
    _opened("백이십삼번.pdf", detail={"storage_key": "백이십삼번.pdf", "order_id": 123})
    table = _table(admin(f"{FILES}?order_id=12"))
    assert "열두번.pdf" in table
    assert "백이십삼번.pdf" not in table
    assert ">#12</a>" in table


def test_who_opened_the_file(admin):
    user_id = create_user("rec-opener", "시험열람", returns="id")
    _opened("가.pdf", user_id=user_id)
    _opened("나.pdf")
    _opened("다.pdf", user_id=user_id + 900)
    table = _table(admin(FILES))
    assert "rec-opener (시험열람)" in table
    assert "비로그인" in table
    assert f"#{user_id + 900}" in table


def test_pages_hold_fifty_and_keep_the_conditions(admin):
    for number in range(51):
        _security(f"기록{number:02d}번", action="LOGIN_OK", target_type="user", target_id=3)
    first = admin(f"{SECURITY}?action=LOGIN_OK&target_id=3&include_denied=1&date_from=2026-12-01")
    assert _table(first).count("<tr>") == 50
    assert "기록50번" in first
    assert "기록00번" not in first
    assert "1 / 2" in first
    link = re.search(r'href="([^"]+)">다음</a>', first)[1].replace("&amp;", "&")
    for kept in ("page=2", "action=LOGIN_OK", "target_id=3", "include_denied=1", "date_from=2026-12-01"):
        assert kept in link
    assert "기록00번" in _table(admin(link))
    # 숫자가 아니거나 0 보다 작은 쪽은 첫 쪽이다.
    assert "기록50번" in admin(f"{SECURITY}?page=-3")
    assert "1 / 2" in admin(f"{SECURITY}?page=둘")


def test_pager_is_hidden_on_a_single_page(admin):
    for number in range(50):
        _security(f"기록{number}번")
    assert "보안 로그 페이지" not in admin(SECURITY)


def test_logs_are_found_by_what_changed(admin):
    for change_set, path, before, after in (("묶음가", "schedule.measurement.date", "2026-12-18", "2026-12-20"),
                                            ("묶음나", "items[].width", "2400", "2700")):
        db_session.add(OrderFieldChange(change_set_id=change_set, order_id=12, path=path, path_template=path, op="set",
                                        before_value=before, after_value=after, created_at=datetime.datetime(2026, 12, 15)))
        _security(f"저장 {change_set}", action="ORDER_STRUCTURED_SAVED", detail={"change_set": change_set})

    def seen(query):
        table = _table(admin(f"{SECURITY}?{query}"))
        return [name for name in ("저장 묶음가", "저장 묶음나") if name in table]

    assert seen("changed_field=items[].width") == ["저장 묶음나"]
    assert seen("changed_value=12-18") == ["저장 묶음가"]
    assert seen("changed_value=12-20") == ["저장 묶음가"]
    assert seen("changed_field=items[].width&changed_value=12-20") == []
    assert '<option value="items[].width">' in admin(SECURITY)


def test_newest_record_comes_first_even_in_the_same_second(admin):
    _security("먼저 남긴 기록")
    _security("나중에 남긴 기록")
    table = _table(admin(SECURITY))
    assert table.index("나중에 남긴 기록") < table.index("먼저 남긴 기록")


@pytest.mark.parametrize("url", [SECURITY, FILES])
def test_tags_in_records_are_shown_as_text(admin, url):
    bad = "<script>alert(1)</script>"
    _security(f"주문 #12 {bad}", action="USER_UPDATE", detail={"값": bad, "changes": [{"path": bad, "before": bad, "after": "나", "item": bad}]})
    _opened(bad, user_agent=bad, ip_address="203.0.113.1", detail={"storage_key": bad, "덧붙임": 1}, additional_data=bad)
    html = admin(url)
    assert "&lt;script&gt;alert(1)" in html
    assert bad not in html


def test_change_reason_screen_stays_with_the_old_code(admin):
    """변경 사유 집계는 새 코드로 옮기지 않는다. 이 구역을 새 코드로 켜도 옛 화면이 그대로 열린다."""
    html = admin("/admin/change-reasons")
    assert "js/orders/change-reason-stats.js" in html
    assert "dist/records.js" not in html
