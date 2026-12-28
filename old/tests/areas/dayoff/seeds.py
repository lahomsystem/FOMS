"""쉬는 날 시험의 씨앗. 이름은 모두 지어낸 것이다. 시험의 오늘은 2026-12-16 이다."""

from __future__ import annotations

from db import db_session
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from models import InstallerDayoffRequest, SystemSetting
from tests.areas.ship_assign.seeds import add_order
from tests.areas.shipment.switch_pair import Person

ME = Person("가짜기사갑", team="CONSTRUCTION")
OTHER = Person("가짜기사을", team="CONSTRUCTION")
STRANGER = Person("가짜모름", team="CONSTRUCTION")
SHIPPER = Person("가짜출고")
MINE, DECIDE = "/api/construction/dayoff", "/api/shipment/dayoff"
MY_OFF, OTHER_OFF = "2026-12-27", "2027-01-05"


def add_settings() -> None:
    """기사님 둘이 든 출고 설정. 판 번호는 3 이다."""
    value = {
        "construction_workers": [
            {"name": ME.name, "capacity": 20, "off_dates": [MY_OFF]},
            {"name": OTHER.name, "capacity": 15, "off_dates": [OTHER_OFF]},
        ],
        "construction_time": ["오전", "오후"],
    }
    db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=value, version=3))
    db_session.commit()


def add_request(user_id: int, dates: list[str], *, status: str = "WAITING", name: str = ME.name, memo: str | None = None,
                reason: str | None = None) -> None:
    """쉬는 날 신청 한 줄."""
    db_session.add(InstallerDayoffRequest(user_id=user_id, worker_name=name, dates=dates, status=status, memo=memo,
                                          reject_reason=reason))
    db_session.commit()


def add_work() -> None:
    """시공이 잡힌 날들. 23일은 한 기사님이 두 곳이고, 24일은 다른 기사님 것이며, 28일은 두 날로 나뉜 시공이다."""
    add_order(days=("2026-12-23",), workers=[ME.name])
    add_order(days=("2026-12-23",), workers=[f" {ME.name} ", OTHER.name])
    add_order(days=("2026-12-24",), workers=[OTHER.name])
    add_order(days=("2026-12-28", "2026-12-29"), workers=[ME.name])
    add_order(days=("2026-12-30",), workers=[])
