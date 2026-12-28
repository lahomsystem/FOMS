"""출고 설정 시험의 씨앗. 이름은 모두 지어낸 것이다. 시험의 오늘은 2026-12-16 이다."""

from __future__ import annotations

from typing import Any

from db import db_session
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from models import SystemSetting
from tests.areas.shipment.switch_pair import Call, Person

SHIPPER = Person("가짜출고")
MANAGER = Person("가짜관리", role="MANAGER", team=None)
SETTINGS = "/api/erp/shipment-settings"
LOGOS = "/api/erp/orderer-logos"
VERSION = 3
SAVED = {
    "construction_time": ["오전", "오후"],
    "drawing_managers": [{"name": "가짜도면", "english_name": "Fake", "phone": "000-1111"}],
    "measurement_managers": [{"name": "가짜실측", "phone": "", "sort_order": 1}],
    "site_extra": ["사다리차"],
    "construction_workers": [{"name": "가짜기사갑", "capacity": 20, "off_dates": ["2026-12-27"]}],
    "separate_installers": [{"name": "가짜협력", "kind": "partner"}],
    "as_technicians": ["가짜수리"],
    "drawing_manager": "옛 칸",
    "drawing_manager_en": "Old",
    "measurement_manager": ["옛 실측"],
    "모르는 칸": {"그대로": True},
}


def add_setting(key: str, value: Any, version: int = VERSION) -> None:
    """설정 한 줄."""
    db_session.add(SystemSetting(setting_key=key, setting_value=value, version=version))
    db_session.commit()


def add_settings() -> None:
    """저장된 출고 설정. 이제 쓰지 않는 옛 칸도 들어 있다."""
    add_setting(ERP_SHIPMENT_SETTINGS_KEY, SAVED)


def save(body: Any, *, who: Person | None = SHIPPER, version: Any = VERSION, key: str | None = None) -> Call:
    """저장 요청. ``version`` 이 None 이면 판 번호를 보내지 않는다."""
    headers = {} if version is None else {"If-Match": str(version)}
    if key is not None:
        headers["Idempotency-Key"] = key
    return Call(who, "POST", SETTINGS, body, headers)


def lists(**changed: Any) -> dict[str, Any]:
    """꼭 보내야 하는 목록 넷에 바꿀 것을 얹은 몸."""
    return {"construction_time": ["종일"], "drawing_managers": [], "measurement_managers": [], "site_extra": [], **changed}
