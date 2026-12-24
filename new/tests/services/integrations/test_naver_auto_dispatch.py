"""NAVER-AUTODISPATCH-01: 발송처리 자동 실행 계약 테스트 (SQLite 레인).

되돌릴 수 없는 조작을 무인으로 돌리는 자리라, 고정하는 것이 전부 "안 나가는 조건"이다:

* 스위치가 꺼져 있으면 **큐 호출 0회**(force 로도 못 넘는다).
* 주말·공휴일에는 대상을 세지도 않는다.
* 같은 날 두 번 불러도 한 번만 나간다.
* 보낼 집이 0이면 조용히 지나간다 — 알림도 감사도 만들지 않는다(사람이 이미 보낸 날).
* 막힌 집은 안 나가고, 그 수를 알림이 말한다.
* 큐가 죽으면 오늘을 닫지 않는다(다음 창에서 다시 시도해야 한다).
"""

from __future__ import annotations

from datetime import datetime, timezone, timedelta

import pytest

from db import db_session
from foms.services.integrations.naver_commerce import auto_dispatch as auto
from models import ExternalOrderLink, Notification, Order, OrderScheduleDate, SecurityLog

KST = timezone(timedelta(hours=9))

#: 2026-09-02 는 수요일(영업일), 2026-09-05 는 토요일.
WEEKDAY = datetime(2026, 9, 2, 16, 50, tzinfo=KST)
SATURDAY = datetime(2026, 9, 5, 16, 50, tzinfo=KST)

_SEQ = [0]


def _uid() -> str:
    _SEQ[0] += 1
    return str(_SEQ[0])


@pytest.fixture(autouse=True)
def _flags_on(monkeypatch):
    """기본은 켜진 상태로 잰다(꺼짐 계약은 개별 테스트가 따로 끈다)."""
    monkeypatch.setenv("FOMS_NAVER_BULK_DISPATCH_ENABLED", "1")
    monkeypatch.setenv("FOMS_NAVER_AUTO_DISPATCH_ENABLED", "1")


@pytest.fixture()
def queue_calls(monkeypatch):
    """큐 호출을 가로채 인자를 모은다(네이버로 나가지 않는다)."""
    calls: list[tuple] = []
    monkeypatch.setattr(
        "foms.services.jobs.queue.enqueue_naver_fulfillment",
        lambda link_id, action, actor=None: calls.append((link_id, action, actor)) or True,
    )
    return calls


def _detail(external_id: str, *, order_no: str) -> dict:
    return {
        "order": {"orderId": order_no, "ordererName": "김주문",
                  "ordererTel": "010-1111-2222"},
        "productOrder": {
            "productOrderId": external_id,
            "productOrderStatus": "PAYED",
            "placeOrderStatus": "OK",
            "productName": "붙박이장",
            "totalPaymentAmount": 1000000,
            "shippingAddress": {"name": "이수취", "tel1": "010-3333-4444",
                                "baseAddress": "서울 강남구 1", "detailedAddress": "101호"},
        },
    }


def _sendable_house(day: str, *, place_ok: bool = True) -> Order:
    """그날 실측 일정이 잡힌 주문 + 붙은 네이버 링크 1행."""
    order = Order(received_date=day, customer_name=f"자동{_uid()}", phone="010-5555-6666",
                  address="서울 강남구 테헤란로 1", product="붙박이장", status="MEASURE",
                  is_erp_order=True, measurement_date=day, erp_measurement_date=day,
                  structured_data={"schedule": {"measurement": {"date": day}}})
    db_session.add(order)
    db_session.commit()
    db_session.add(OrderScheduleDate(order_id=int(order.id), kind="measurement",
                                     date=day, source="beta_schedule"))
    external_id = f"PO-AUTO-{_uid()}"
    order_no = f"N-AUTO-{_uid()}"
    detail = _detail(external_id, order_no=order_no)
    if not place_ok:
        detail["productOrder"]["placeOrderStatus"] = "NOT_YET"
    db_session.add(ExternalOrderLink(
        channel="NAVER", external_id=external_id, order_id=int(order.id),
        external_order_no=order_no, sync_status="LINKED", raw_snapshot=detail,
        place_order_status=detail["productOrder"]["placeOrderStatus"],
        group_key=order_no,
    ))
    db_session.commit()
    return order


def _run(now: datetime = WEEKDAY, **kwargs):
    return auto.run_auto_dispatch(db_session, now=now, **kwargs)


# --------------------------------------------------------------------------- #
# 안 나가는 조건
# --------------------------------------------------------------------------- #

def test_disabled_switch_makes_no_call(app, queue_calls, monkeypatch):
    """자동 스위치가 꺼져 있으면 큐를 부르지 않는다."""
    monkeypatch.setenv("FOMS_NAVER_AUTO_DISPATCH_ENABLED", "0")
    _sendable_house("2026-09-02")
    assert _run()["outcome"] == "disabled"
    assert queue_calls == []


def test_feature_kill_switch_also_stops_auto(app, queue_calls, monkeypatch):
    """기능 킬스위치가 꺼져 있으면 자동만 켜도 안 나간다(손잡이가 갈리면 안 된다)."""
    monkeypatch.setenv("FOMS_NAVER_BULK_DISPATCH_ENABLED", "0")
    _sendable_house("2026-09-02")
    assert _run()["outcome"] == "disabled"
    assert queue_calls == []


def test_force_cannot_override_the_switch(app, queue_calls, monkeypatch):
    """force 는 영업일·하루1회만 넘는다 — 기능 스위치는 못 넘는다."""
    monkeypatch.setenv("FOMS_NAVER_AUTO_DISPATCH_ENABLED", "0")
    _sendable_house("2026-09-02")
    assert _run(force=True)["outcome"] == "disabled"
    assert queue_calls == []


def test_weekend_is_skipped_without_counting(app, queue_calls):
    """주말에는 대상을 세지도 않는다."""
    _sendable_house("2026-09-05")
    result = _run(SATURDAY)
    assert result["outcome"] == "holiday"
    assert result["total"] == 0
    assert queue_calls == []


def test_korean_holiday_is_skipped(app, queue_calls):
    """공휴일에도 안 보낸다(달력은 business_calendar 를 그대로 쓴다)."""
    from foms.services.common.business_calendar import get_holidays_kr

    holidays = sorted(get_holidays_kr(2026))
    assert holidays, "2026 공휴일 목록이 비어 있으면 이 계약을 잴 수 없다"
    holiday = holidays[0]
    _sendable_house(holiday)
    stamp = datetime.fromisoformat(holiday + "T16:50:00+09:00")
    assert _run(stamp)["outcome"] == "holiday"
    assert queue_calls == []


def test_second_run_on_the_same_day_does_nothing(app, queue_calls):
    """같은 날 두 번 불러도 한 번만 나간다(워커 재시작·replica 방어)."""
    _sendable_house("2026-09-02")
    first = _run()
    second = _run()
    assert first["outcome"] == "sent" and first["queued"] == 1
    assert second["outcome"] == "already_ran"
    assert len(queue_calls) == 1


def test_no_target_day_is_quiet(app, queue_calls):
    """보낼 집이 0이면 조용히 지나간다 — 알림도 감사도 만들지 않는다."""
    notifications = db_session.query(Notification).count()
    logs = db_session.query(SecurityLog).count()
    result = _run()
    assert result["outcome"] == "no_target"
    assert queue_calls == []
    assert db_session.query(Notification).count() == notifications
    assert db_session.query(SecurityLog).count() == logs


def test_blocked_house_is_not_sent_but_counted(app, queue_calls):
    """발주확인 전인 집은 안 보내고, 그 수를 결과가 말한다."""
    _sendable_house("2026-09-02", place_ok=False)
    result = _run()
    assert queue_calls == []
    assert result["outcome"] == "no_target"
    assert result["blocked"] == 1


# --------------------------------------------------------------------------- #
# 나가는 경로
# --------------------------------------------------------------------------- #

def test_sends_todays_houses_with_audit_and_notification(app, queue_calls):
    """보낼 집이 있으면 큐에 넣고, 감사 원장과 관리자 알림을 남긴다."""
    _sendable_house("2026-09-02")
    _sendable_house("2026-09-02")
    result = _run()
    assert result["outcome"] == "sent"
    assert result["queued"] == 2
    assert [call[1] for call in queue_calls] == ["dispatch", "dispatch"]

    logs = [row for row in db_session.query(SecurityLog).all()
            if row.action == auto.AUDIT_ACTION]
    assert len(logs) == 1
    # 사람이 아니라 스케줄이 한 일이다 — 행위자를 지어내지 않는다.
    assert logs[0].user_id is None
    assert logs[0].detail["date"] == "2026-09-02"

    rows = [row for row in db_session.query(Notification).all()
            if row.notification_type == auto.NOTIFICATION_TYPE]
    assert len(rows) == 1, "관리자 수만큼 복제하지 않는다(ROLE 알림 1건)"
    assert rows[0].target_type == "ROLE" and rows[0].target_role == "ADMIN"
    assert "2집" in rows[0].title
    # 누르면 네이버 주문 처리 화면의 '오늘 실측한 네이버 건' 띠를 펼친다(link_target).
    assert rows[0].facts == {"kind": "naver_auto_dispatch", "date": "2026-09-02"}


def test_state_records_the_run(app, queue_calls):
    """실행 기록이 남아야 하루 1회 계약이 성립한다."""
    _sendable_house("2026-09-02")
    _run()
    state = auto.read_state(db_session)
    assert state["last_run_date"] == "2026-09-02"
    assert state["last_outcome"] == "sent"
    assert state["last_summary"]["queued"] == 1


def test_queue_failure_keeps_the_day_open(app, monkeypatch):
    """큐가 죽으면 오늘을 닫지 않는다 — 살아난 뒤 다시 시도해야 한다."""
    monkeypatch.setattr("foms.services.jobs.queue.enqueue_naver_fulfillment",
                        lambda *a, **kw: False)
    _sendable_house("2026-09-02")
    result = _run()
    assert result["outcome"] == "queue_failed"
    assert "last_run_date" not in auto.read_state(db_session)


def test_force_runs_outside_business_day(app, queue_calls):
    """운영자가 직접 부르면(force) 주말에도 돈다 — 사람이 지금 그러기로 한 것이다."""
    _sendable_house("2026-09-05")
    result = _run(SATURDAY, force=True)
    assert result["outcome"] == "sent"
    assert len(queue_calls) == 1


# --------------------------------------------------------------------------- #
# 러너 — 시각 창 판정만 여기서 잰다(실행은 서비스 계약이 지킨다)
# --------------------------------------------------------------------------- #

def _runner():
    """러너 모듈을 파일 경로로 읽어 온다(scripts/ 는 패키지가 아니다)."""
    import importlib.util
    import pathlib

    path = (pathlib.Path(__file__).resolve().parents[3]
            / "scripts" / "maintenance" / "run_naver_auto_dispatch.py")
    spec = importlib.util.spec_from_file_location("run_naver_auto_dispatch", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_window_opens_at_the_hour_and_closes_after(app):
    """정각부터 창 길이만큼만 연다 — 그 앞뒤로는 안 돈다."""
    runner = _runner()
    at = runner.parse_at("16:50")
    assert runner.in_window(datetime(2026, 9, 2, 16, 50, tzinfo=KST), at, 10)
    assert runner.in_window(datetime(2026, 9, 2, 16, 59, tzinfo=KST), at, 10)
    assert not runner.in_window(datetime(2026, 9, 2, 16, 49, tzinfo=KST), at, 10)
    assert not runner.in_window(datetime(2026, 9, 2, 17, 0, tzinfo=KST), at, 10)


def test_bad_time_string_raises_instead_of_falling_back(app):
    """시각 문자열이 틀리면 조용히 기본값으로 떨어지지 않는다."""
    runner = _runner()
    for bad in ("16시50", "25:00", "", "16:70"):
        with pytest.raises(ValueError):
            runner.parse_at(bad)


# --------------------------------------------------------------------------- #
# WORKER 감독자 배선 — WORKER 에서만, 기본 꺼짐
# --------------------------------------------------------------------------- #

def _repo_file(relative: str) -> str:
    import pathlib

    return (pathlib.Path(__file__).resolve().parents[3] / relative).read_text(encoding="utf-8")


def test_worker_job_gate_is_off_by_default_and_worker_only():
    """자동 발송 루프는 WORKER 감독자 작업 목록에만 있고, 게이트가 1일 때만 켜진다.

    배선의 정본은 ``tools/ops/worker_supervisor.py`` 의 ``worker_jobs`` 다(2026-09-29, 예전 ``start.sh``
    의 ``&`` 줄). 감독자는 ``start.sh`` WORKER 분기에서만 뜨고 web(gunicorn) 분기에는 없다 —
    네이버 호출 IP 단일 출구 계약.
    """
    from tests.support.worker_jobs import job_by_script, web_branch_of_start_sh, worker_branch_of_start_sh

    assert job_by_script("run_naver_auto_dispatch") is None, "기본은 꺼져 있어야 한다"
    assert job_by_script("run_naver_auto_dispatch", {"FOMS_NAVER_AUTO_DISPATCH_ENABLED": "0"}) is None
    assert job_by_script("run_naver_auto_dispatch", {"FOMS_NAVER_AUTO_DISPATCH_ENABLED": "1"}) is not None
    assert "worker_supervisor.py" in worker_branch_of_start_sh()
    web = web_branch_of_start_sh()
    assert "worker_supervisor.py" not in web and "run_naver_auto_dispatch.py" not in web


def test_worker_job_runs_as_a_loop_with_env_defaults():
    """감독자가 ``--loop`` 로 띄우고, 기본값을 env 로 바꿀 수 있어야 한다(비었으면 기본값)."""
    from tests.support.worker_jobs import job_by_script

    argv = list(job_by_script("run_naver_auto_dispatch", {"FOMS_NAVER_AUTO_DISPATCH_ENABLED": "1"}).argv)
    assert "--loop" in argv
    assert argv[argv.index("--at") + 1] == "16:50"
    assert argv[argv.index("--window") + 1] == "10"
    argv = list(job_by_script("run_naver_auto_dispatch", {"FOMS_NAVER_AUTO_DISPATCH_ENABLED": "1",
                                                           "FOMS_NAVER_AUTO_DISPATCH_AT": "17:05",
                                                           "FOMS_NAVER_AUTO_DISPATCH_WINDOW_MINUTES": "5"}).argv)
    assert argv[argv.index("--at") + 1] == "17:05"
    assert argv[argv.index("--window") + 1] == "5"


def test_runner_exposes_expected_cli_flags():
    """수동 점검(--once/--force/--json)과 배선(--loop/--at/--window)이 모두 있어야 한다."""
    source = _repo_file("scripts/maintenance/run_naver_auto_dispatch.py")
    for flag in ("--once", "--force", "--json", "--loop", "--at", "--window"):
        assert f'"{flag}"' in source, f"러너에 {flag} 가 없다"


# --------------------------------------------------------------------------- #
# 화면 안내 — 켜져 있을 때만, 두 띠가 같은 값
# --------------------------------------------------------------------------- #

def test_preview_carries_the_auto_notice(app, monkeypatch):
    """미리보기가 자동 여부·시각을 싣는다(화면마다 env 를 따로 읽지 않게)."""
    from foms.services.integrations.naver_commerce.bulk_dispatch import build_preview

    monkeypatch.setenv("FOMS_NAVER_AUTO_DISPATCH_AT", "16:50")
    notice = build_preview(db_session, on_date="2026-09-02")["auto"]
    assert notice == {"enabled": True, "at": "16:50"}


def test_auto_notice_is_off_when_switch_is_off(app, monkeypatch):
    """꺼져 있으면 화면은 아무 말도 하지 않는다."""
    from foms.services.integrations.naver_commerce.bulk_dispatch import build_preview

    monkeypatch.setenv("FOMS_NAVER_AUTO_DISPATCH_ENABLED", "0")
    assert build_preview(db_session, on_date="2026-09-02")["auto"]["enabled"] is False


def test_both_strips_speak_about_the_schedule():
    """두 띠 모두 자동 발송 시각을 말한다 — 사람이 자동인 줄 알아야 연타하지 않는다."""
    for path in ("templates/admin/naver_workbench.html",
                 "templates/measurement/partials/naver_dispatch_strip.html"):
        markup = _repo_file(path)
        assert "bulk_dispatch.auto.enabled" in markup, path
        assert "bulk_dispatch.auto.at" in markup, path
        assert "자동으로 발송처리됩니다" in markup, path
