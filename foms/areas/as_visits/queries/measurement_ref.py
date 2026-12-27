"""영업 택배를 맡길 실측 주문에서 실측일과 담당자를 읽는다."""

import datetime
import re
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.services.erp_display import normalize_manager_name
from models import Order

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _iso_date_text(value: Any) -> Optional[str]:
    """날짜 값에서 'YYYY-MM-DD' 모양만 통과시킨다(varchar 오염값 '미정' 차단).

    Args:
        value: 날짜 원본(str/date/datetime/None).

    Returns:
        ISO 날짜 문자열 또는 None.
    """
    if value is None:
        return None
    if isinstance(value, datetime.datetime):
        return value.date().isoformat()
    if isinstance(value, datetime.date):
        return value.isoformat()
    text = str(value).strip()[:10]
    return text if _ISO_DATE_RE.match(text) else None


def _ref_measurement_date(ref: Order) -> Optional[str]:
    """기준 주문의 **현재** 실측일(Ds). ``order_schedule_dates`` 최솟값 우선.

    싱크 컬럼(``erp_measurement_date``)은 복수 실측 일정 중 첫 날짜만 담으므로 SSOT 가
    아니다. 행이 하나도 없을 때만 ``structured_data.schedule.measurement.date`` 를 읽고,
    거기 값이 리스트면 첫 날짜를 쓴다.

    Args:
        ref: 기준 실측 주문(활성 확인 완료).

    Returns:
        'YYYY-MM-DD' 문자열, 실측일이 하나도 없으면 None.
    """
    dates = sorted(
        value
        for value in (
            _iso_date_text(getattr(row, "date", None))
            for row in (getattr(ref, "schedule_dates", None) or [])
            if getattr(row, "kind", None) == "measurement"
        )
        if value
    )
    if dates:
        return dates[0]
    sd = ref.structured_data if isinstance(ref.structured_data, dict) else {}
    raw = ((sd.get("schedule") or {}).get("measurement") or {}).get("date")
    if isinstance(raw, (list, tuple)):
        raw = next((v for v in raw if _iso_date_text(v)), None)
    return _iso_date_text(raw)


def _ref_measurement_manager(ref: Order) -> Optional[str]:
    """기준 실측 주문의 담당자 표시명 스냅샷.

    ``structured_data.parties.manager`` 가 정본이고, 없으면 플랫 컬럼
    ``Order.manager_name`` 으로 폴백한다(둘 다 id 문자열일 수 있어 정규화한다).

    Args:
        ref: 기준 실측 주문.

    Returns:
        담당자 표시명, 없으면 None.
    """
    sd = ref.structured_data if isinstance(ref.structured_data, dict) else {}
    manager = (sd.get("parties") or {}).get("manager")
    raw = manager.get("name") if isinstance(manager, dict) else manager
    name = normalize_manager_name(raw, fallback=getattr(ref, "manager_name", "") or "")
    return name or None


def _current_measurement_date(db: Session, ref_order_id: Any) -> Optional[str]:
    """기준 주문 id 로 현재 실측일만 느슨하게 읽는다(없으면 None — 드리프트 판정용).

    ``ack``/``deliver`` 처럼 이미 걸린 링크를 다루는 액션은 기준 주문이 사라졌어도
    막지 않는다(그 상황의 정답은 해제이지 오류가 아니다). 그래서 여기서는 404 를
    만들지 않고 None 을 돌려 ``ref_gone`` 으로 흐르게 한다.

    Args:
        db: 요청 세션. ref_order_id: 링크에 적힌 기준 주문 id.

    Returns:
        'YYYY-MM-DD' 또는 None.
    """
    try:
        ref_id = int(ref_order_id)
    except (TypeError, ValueError):
        return None
    ref = db.get(Order, ref_id)
    if not ref or ref.status == "DELETED" or ref.deleted_at is not None:
        return None
    return _ref_measurement_date(ref)
