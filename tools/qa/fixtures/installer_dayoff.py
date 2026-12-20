"""시공팀 휴무 신청 화면의 준비물 — 기사님 · 출고 담당 계정, 휴무 신청 세 가지 상태, 출고 설정 시공자.

로그인 이름표: installer(기사님 박준호) · shipper(출고 담당) · admin(기본 관리자).
시안(2026-12-17-installer-dayoff_mockup.html)의 날짜 · 이름을 그대로 쓴다: 12-23 · 12-26 은 이미 받아 준 휴무,
12-30 은 박준호의 기다리는 신청, 12-28 · 29 는 이도윤의 기다리는 신청(12-28 에 이미 시공 2곳).
자료는 DB 에 바로 넣는다 — 신청 · 받아 주기 서비스를 부르지 않아 알림 · 푸시가 나가지 않는다. 바깥 연결은 틀이 막는다.
실행: python -m tools.qa.fixtures.installer_dayoff --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import datetime
from typing import Any

from tools.qa.fixtures import serve

LOGINS = {
    "installer": {"username": "qa_installer", "role": "STAFF", "team": "CONSTRUCTION", "name": "박준호"},
    "shipper": {"username": "qa_shipper", "role": "STAFF", "team": "SHIPMENT", "name": "최출고"},
}
#: 폰 셸(헤더 · 하단 탭)을 켜는 환경 변수 — 빠지면 PC 화면이 좁게 줄어든 모습만 나온다.
ENV = {"ERP_MOBILE_V2_ENABLED": "1", "FOMS_V3_SHELL_COHORT": "all", "FOMS_SHELL_V3_ENABLED": "1",
       "FOMS_SHELL_V3_COHORT": "all", "FLASK_USE_RELOADER": "0"}
ME, OTHER = "박준호", "이도윤"
APPROVED_DAYS = ["2026-12-23", "2026-12-26"]


def _worker(name: str, capacity: int, off_dates: list[str]) -> dict:
    return {"name": name, "capacity": capacity, "off_dates": off_dates}


def _order(db: Any, models: Any, day: str, worker: str, n: int) -> None:
    """그날 그 기사님에게 잡힌 시공 한 곳(휴무 겹침 · 주 달력 시공 곳 수용)."""
    sd = {"parties": {"customer": {"name": f"시험손님{n}"}}, "workflow": {"stage": "CONSTRUCTION"},
          "schedule": {"construction": {"date": day, "time": "오전"}}, "shipment": {"construction_workers": [worker]}}
    order = models.Order(received_date=day, customer_name=f"시험손님{n}", phone="010-0000-0000",
                         address=f"서울 어딘가 {n}", product="붙박이장", status="CONSTRUCTION", is_erp_order=True,
                         structured_data=sd, erp_stage_code="CONSTRUCTION")
    db.add(order)
    db.flush()
    db.add(models.OrderScheduleDate(order_id=order.id, kind="construction", date=day, source="beta_schedule"))


def _request(models: Any, user: Any, status: str, dates: list[str], **kw: Any) -> Any:
    return models.InstallerDayoffRequest(user_id=user.id, worker_name=kw.pop("worker", ME), dates=dates,
                                         status=status, **kw)


def seed(ctx: Any) -> None:
    """출고 설정 시공자 · 휴무 신청 세 상태 · 시공 몇 곳을 심는다."""
    import models
    from foms.services.datetime_kst import now_utc_naive
    from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY

    db, me, shipper = ctx.db_session, ctx.users["installer"], ctx.users["shipper"]
    workers = [_worker(ME, 20, list(APPROVED_DAYS)), _worker(OTHER, 15, []), _worker("한결", 15, [])]
    db.add(models.SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, version=3,
                                setting_value={"construction_workers": workers}))
    other = models.User(username="qa_installer2", password=me.password, role="STAFF", team="CONSTRUCTION",
                        name=OTHER, is_active=True)
    db.add(other)
    db.flush()
    decided = {"decided_by_user_id": shipper.id, "decided_at": now_utc_naive()}
    db.add_all([
        _request(models, me, "WAITING", ["2026-12-30"], memo="집안일"),
        _request(models, other, "WAITING", ["2026-12-28", "2026-12-29"], worker=OTHER),
        _request(models, me, "APPROVED", list(APPROVED_DAYS), **decided),
        _request(models, me, "REJECTED", ["2026-12-31"], reject_reason="그날 시공이 많습니다", **decided),
    ])
    for n, (day, who) in enumerate([("2026-12-24", ME), ("2026-12-28", OTHER), ("2026-12-28", OTHER)], 1):
        _order(db, models, day, who, n)
    db.commit()
    print(f"SEEDED dayoff day={datetime.date.today()}", flush=True)


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
