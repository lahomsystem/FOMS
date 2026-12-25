"""separate_rows.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any

from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from foms.services.shipment.separate_install import SeparateView, separate_map
from models import SystemSetting


def stored_sep_map(db: Any) -> dict[str, str]:
    """요청 밖(워커 · 알림 마무리 · 읽기 전용 도구)용 — 저장된 출고 설정만 읽는다(쿼리 1 · 쓰기 없음). ``load_erp_shipment_settings`` 는
    저장값이 없으면 옛 JSON 을 DB 로 옮겨 쓰므로(읽기 전용 미리 보기가 쓰기를 하게 된다) 여기서는 안 부른다. 저장값이 없으면 빈 지도.

    '별도 시공' 칸은 옛 꼴 투영(``shipment_reference.project_to_legacy_shape``)이 그대로 넘기는 칸이라 저장값을 바로 읽어도 같다.
    """
    raw = db.query(SystemSetting.setting_value).filter(SystemSetting.setting_key == ERP_SHIPMENT_SETTINGS_KEY).scalar()
    return separate_map(raw)


def has_workers(sd: Any) -> bool:
    """시공자 칸에 이름이 하나라도 있나 — 없으면 이름 판정은 늘 '지금 그대로'라 설정을 안 읽는다(쿼리를 아끼는 빠른 거르기)."""
    shipment = sd.get('shipment') if isinstance(sd, dict) and isinstance(sd.get('shipment'), dict) else {}
    workers = shipment.get('construction_workers')
    return isinstance(workers, list) and any(workers)


def _sd(order: Any) -> dict[str, Any]:
    """주문(ORM 또는 칸만 읽은 행)의 ``structured_data`` — 사전이 아니면 빈 사전."""
    sd = getattr(order, 'structured_data', None)
    return sd if isinstance(sd, dict) else {}


def _outsource_view(view: SeparateView) -> bool:
    """이름이 모두 외주 시공인 별도 줄 — 별도 · 공장에서 안 만듦 · 우리 이름 없음."""
    return view.separate and not view.made_by_us and not view.our_names
