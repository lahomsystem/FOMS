"""가까운 곳의 주문을 찾는다."""

from __future__ import annotations

import datetime
import logging
from zoneinfo import ZoneInfo

from foms.core.db import get_db
from foms.services.common.address_converter import FOMSAddressConverter
from foms.services.datetime_kst import now_utc_naive
from foms.services.error_logging import log_handled_exception
from foms.services.schedule_recommendations import (
    compute_construction_nearby_fallback_payload,
    compute_construction_nearby_success_payload,
    compute_nearby_success_payload,
    load_construction_nearby_valid_items,
    load_measurement_nearby_valid_items,
    resolve_nearby_start_coordinates,
)

app_logger = logging.getLogger("app")  # 운영 기록에 남는 이름을 옛것(current_app.logger)과 같게 둔다

#: 후보 종류. 기본은 시공이고, 실측은 영업에 넘길 사람을 정할 때 쓴다.
NEARBY_KINDS = ("construction", "measurement")

#: 실측 후보는 건수가 많아 경로 계산에 반드시 타임아웃을 건다.
MEASUREMENT_ROUTE_TIMEOUT_SEC = 3.0


def _kind_is_empty(payload: dict) -> bool:
    """Return True when all three nearby result lists are empty."""
    return not (
        payload.get("by_distance")
        or payload.get("by_date")
        or payload.get("by_combined")
    )


def _failure(message: str) -> dict:
    """잘못된 요청에 주는 답."""
    return {"success": False, "message": message, "error": message}


def _kst_tomorrow() -> str:
    """기준일을 안 보냈을 때 쓰는 한국 시간의 내일."""
    try:
        return (
            datetime.datetime.now(ZoneInfo("Asia/Seoul")) + datetime.timedelta(days=1)
        ).strftime("%Y-%m-%d")
    except Exception:  # noqa: BLE001 — 시간대를 못 읽으면 UTC 에 아홉 시간을 더해 쓴다
        log_handled_exception("한국 시간대를 읽지 못해 UTC 로 내일 날짜를 셌다")
        return (
            now_utc_naive() + datetime.timedelta(hours=9, days=1)
        ).strftime("%Y-%m-%d")


def _distance_payload(
    db, kind, *, valid_items, target_address, exclude_id, ref_date, request_point, log_warning
) -> dict:
    """기준 자리를 정하고 후보마다 거리를 잰 답을 만든다."""
    is_measurement = kind == "measurement"
    converter = FOMSAddressConverter()
    start_lat, start_lng = resolve_nearby_start_coordinates(
        db, converter, target_address, *request_point, exclude_id
    )
    compute = (
        compute_nearby_success_payload
        if is_measurement
        else compute_construction_nearby_success_payload
    )
    return compute(
        valid_items=valid_items,
        converter=converter,
        start_lat=start_lat,
        start_lng=start_lng,
        ref_date=ref_date,
        log_warning=log_warning,
        route_timeout_sec=(
            MEASUREMENT_ROUTE_TIMEOUT_SEC if is_measurement else None
        ),
    )


def nearby_orders_response(args, *, log_warning, encode):
    """``/api/orders/nearby`` 의 답을 만든다.

    주소 뒤에 붙는 값(``args``):
        address: 기준 주소(필수).
        kind: ``construction``(기본) | ``measurement``. 그 외 값은 400.
        exclude_id · date · lat · lng: 뺄 주문 번호 · 날짜 · 좌표.

    Returns:
        (``encode`` 를 거친 답, 상태 번호). 성공한 답에는 ``parcel_suggested`` 도 들어간다.
        ``encode`` 가 실패해도 대신 답으로 넘어가도록 답을 바꾸는 일까지 여기서 감싼다.
    """
    target_address = args.get("address", "").strip()
    if not target_address:
        return encode(_failure("주소가 필요합니다.")), 400

    kind = (args.get("kind") or "construction").strip().lower()
    if kind not in NEARBY_KINDS:
        return encode(_failure("지원하지 않는 후보 종류입니다.")), 400

    exclude_id = args.get("exclude_id", type=int)
    ref_date = args.get("date", _kst_tomorrow())

    is_measurement = kind == "measurement"

    db = get_db()
    load_items = load_measurement_nearby_valid_items if is_measurement else load_construction_nearby_valid_items
    valid_items = load_items(db, ref_date, exclude_id)

    request_point = (args.get("lat", type=float), args.get("lng", type=float))

    try:
        payload = _distance_payload(
            db,
            kind,
            valid_items=valid_items,
            target_address=target_address,
            exclude_id=exclude_id,
            ref_date=ref_date,
            request_point=request_point,
            log_warning=log_warning,
        )
        payload["parcel_suggested"] = bool(is_measurement and _kind_is_empty(payload))
        return encode(payload), 200
    except Exception as error:  # noqa: BLE001 — 거리 계산이 어떻게 실패해도 대신 답을 준다
        app_logger.warning("[NEARBY] 카카오 API 오류, fallback 사용: %s", error, exc_info=True)

    fallback = compute_construction_nearby_fallback_payload(valid_items, target_address)
    fallback["parcel_suggested"] = bool(is_measurement and _kind_is_empty(fallback))
    return encode(fallback), 200
