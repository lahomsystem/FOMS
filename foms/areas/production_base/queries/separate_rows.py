"""'별도 시공'을 판정할 때 쓰는 저장된 출고 설정과 시공자 이름을 읽는다."""

from __future__ import annotations

from typing import Any

from foms.core.settings import saved_setting
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from foms.services.shipment.separate_install import SeparateView, separate_map


def stored_sep_map(db: Any) -> dict[str, str]:
    """저장된 출고 설정에서 '별도 시공' 값만 읽는다. 저장값이 없거나 사전이 아니면 빈 사전. 워커 · 알림 마무리 · 읽기 전용 도구가 쓴다.

    ``load_erp_shipment_settings`` 는 저장값이 없으면 DB 에 새로 쓰기 때문에, 읽기만 해야 하는 여기서는 부르지 않는다.
    """
    return separate_map(saved_setting(db, ERP_SHIPMENT_SETTINGS_KEY).value)


def has_workers(sd: Any) -> bool:
    """시공자 이름이 하나라도 있는지. 없으면 이름으로 판정할 것이 없어 설정을 읽지 않는다."""
    shipment = sd.get('shipment') if isinstance(sd, dict) and isinstance(sd.get('shipment'), dict) else {}
    workers = shipment.get('construction_workers')
    return isinstance(workers, list) and any(workers)


def doc_of(order: Any) -> dict[str, Any]:
    """주문의 ``structured_data``. 사전이 아니면 빈 사전."""
    sd = getattr(order, 'structured_data', None)
    return sd if isinstance(sd, dict) else {}


def outsource_view(view: SeparateView) -> bool:
    """시공자가 모두 외주인 별도 줄인지 — 공장에서 만들지 않고 우리 직원 이름도 없다."""
    return view.separate and not view.made_by_us and not view.our_names
