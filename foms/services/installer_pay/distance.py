"""설치 시공비 거리 — 본사에서 현장까지의 편도 자동차 거리를 읽고(화면) 재는(밤) 길(설계서 §5.1.4 · §5.1.5 · §5.2.5).

두 갈래로 나눈다.

* **읽기** :func:`read_distances` — 화면 요청이 부른다. 거리 기억 표(``installer_pay_distances``)를 한 번만 읽고, 카카오를
  부르지 않고, 행을 쓰지 않는다. 기억에 없는 주소는 '아직 안 잼'으로만 알린다(셈하면서 저장하지 않는다).
* **재기** :func:`run_nightly` — 밤 일꾼(FOMS-cron, ``tools/cron/installer_pay_distances.py``)만 부른다. 지난달(그 앞
  여섯 달 안에 마감 안 한 달이 있으면 그 달부터) ~ 다음 달에 시공일 · AS 방문일이 든 주문의 주소 가운데 기억이 없거나
  ``RETRY`` · ``REFRESH`` 인 것만 잰다. 밤 한 번에 잴 수 · 시간에 상한이 있다.

기억한 거리는 **지금 주소가 기억할 때 주소와 같을 때만** 쓴다(§5.1.5). 곧 지금 주소의 지문이 ``Order.address_hash`` 와 같고
``geocode_status`` 가 'success' 일 때만 찾는다. 주소를 고친 뒤 좌표 채우기가 잠깐 실패하면 상태만 'pending' 이 되고 지문 · 좌표는
옛것이 남기 때문에, 지문만 믿으면 옛 주소의 거리로 운임이 나간다.

미터에서 km 로 가는 반올림은 :func:`foms.services.installer_pay.freight.km_from_meters` 한 곳에서만 한다.
"""
from __future__ import annotations

import hashlib
import logging
import time
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Callable, Iterable, Mapping, Optional

from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError

from foms.services.common.address_converter import FOMSAddressConverter
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.geocode_helpers import STATUS_SUCCESS, compute_address_hash, extract_address_from_order
from foms.services.installer_pay.freight import km_from_meters
from foms.services.shipment_dashboard_helpers import shipment_dashboard_order_scope
from models import InstallerPayDistance, Order, OrderScheduleDate

logger = logging.getLogger(__name__)

__all__ = [
    "DEFAULT_MAX_PER_NIGHT",
    "DEFAULT_TIME_BUDGET_SECONDS",
    "DistanceReading",
    "MeasureTarget",
    "ROUTE_PRIORITY",
    "distance_dicts",
    "measure_now",
    "measure_target",
    "measure_window",
    "month_window",
    "origin_from_settings",
    "origin_key_for",
    "pick_targets",
    "read_distances",
    "run_nightly",
]

#: 잰 길 종류. 정본 §2 — 기사님이 휴대폰 지도로 보시는 km 와 가까운 '추천 길'로 정했다.
ROUTE_PRIORITY = "RECOMMEND"
#: 밤 한 번에 잴 수의 상한. 처음 켜는 밤에 지난 달치가 한꺼번에 몰려도 다음 밤으로 넘긴다.
DEFAULT_MAX_PER_NIGHT = 150
#: 밤 한 번에 쓸 시간(초). 길 찾기 한 번의 기다림 한도가 10초이고, 밤 단계 한 개의 제한이 20분이라 그 안에 끝낸다.
DEFAULT_TIME_BUDGET_SECONDS = 15 * 60
#: [거리 다시 재기]를 누른 자리에서 바로 잴 주소 수와 쓸 시간(초). 넘으면 남은 것은 밤에 잰다(사장님 12-15 "바로 재고, 안 되면 밤에").
NOW_MAX = 20
NOW_TIME_BUDGET_SECONDS = 15
#: 밤 재기가 보는 날짜 찾기 표 종류 — 본 시공일과 AS 방문일(지난 방문까지. AS 방문 줄도 운임 현장이다).
_MEASURE_KINDS = ("construction", "as_visit", "as_done")
#: 셈에서 빼는 주문 상태 글자(설계서 §5.1.1 주의 3).
_CANCELLED = ("CANCELLED", "CANCELED")

# 거리를 못 쟀을 때의 까닭(화면이 풀어 쓴다).
REASON_NO_ORIGIN = "NO_ORIGIN"            # 본사 좌표가 설정에 없음
REASON_NO_ADDRESS = "NO_ADDRESS"          # 주문 주소 또는 주소 지문이 비어 있음
REASON_ADDRESS_CHANGED = "ADDRESS_CHANGED"  # 지금 주소의 지문이 기억할 때 지문과 다름
REASON_GEOCODE_NOT_READY = "GEOCODE_NOT_READY"  # 좌표 채우기가 success 가 아님
REASON_NOT_MEASURED = "NOT_MEASURED"      # 아직 안 쟀음(밤을 기다림)
REASON_RETRY = "RETRY"                    # 잠깐 실패해서 다음 밤에 다시
REASON_ROUTE_FAIL = "ROUTE_FAIL"          # 길을 찾지 못함
REASON_REFRESHING = "REFRESHING"          # [거리 다시 재기]를 눌러 다음 밤을 기다림


@dataclass(frozen=True)
class DistanceReading:
    """주문 하나의 거리 읽기 결과. ``meters`` 가 None 이면 '거리를 못 잼' 이고 ``reason`` 이 까닭이다."""

    meters: Optional[int]
    source: str = ""                      # 'KAKAO'(잰 값) · 'MANUAL'(담당자가 넣은 km) · 못 쟀으면 빈 글
    reason: str = ""
    previous_m: Optional[int] = None      # 다시 재는 중일 때 앞 값(보여 주기만 하고 셈에는 쓰지 않는다)
    last_error: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.meters is not None


@dataclass(frozen=True)
class MeasureTarget:
    """밤에 잴 주소 하나(같은 주소의 주문은 한 번만)."""

    address_hash: str
    lat: float
    lng: float
    order_id: int
    kind: str                             # 'NEW' · 'REFRESH' · 'RETRY'


# --------------------------------------------------------------------------- #
# 본사 좌표 지문
# --------------------------------------------------------------------------- #
def origin_key_for(lat: Any, lng: Any) -> Optional[str]:
    """본사 좌표 지문(64자). 소수 여섯 자리(약 10cm)로 맞춰 sha256 한다. 좌표가 없거나 깨졌으면 None.

    본사를 옮기면 지문이 바뀌어 거리 기억이 전부 새로 시작한다(§5.2.5).
    """
    try:
        la, ln = float(lat), float(lng)
    except (TypeError, ValueError):
        return None
    if not (-90.0 <= la <= 90.0 and -180.0 <= ln <= 180.0):
        return None
    return hashlib.sha256(f"{la:.6f},{ln:.6f}".encode("utf-8")).hexdigest()


def origin_from_settings(settings: Optional[Mapping[str, Any]]) -> Optional[tuple[str, float, float]]:
    """시공비 설정의 ``origin`` 에서 ``(origin_key, lat, lng)``. 좌표가 없으면 None."""
    origin = (settings or {}).get("origin") if isinstance(settings, Mapping) else None
    if not isinstance(origin, Mapping):
        return None
    key = origin_key_for(origin.get("lat"), origin.get("lng"))
    if key is None:
        return None
    return key, float(origin["lat"]), float(origin["lng"])


# --------------------------------------------------------------------------- #
# 읽기 — 화면 요청용. 카카오 호출 0 · 행 쓰기 0
# --------------------------------------------------------------------------- #
def _manual_meters(km: Any) -> Optional[int]:
    if km is None:
        return None
    return int((Decimal(str(km)) * 1000).to_integral_value(rounding=ROUND_HALF_UP))


def _address_gate(order: Any) -> str:
    """§5.1.5 의 조건. 지나면 빈 글, 아니면 못 잼의 까닭."""
    current = compute_address_hash(extract_address_from_order(order))
    stored = getattr(order, "address_hash", None) or ""
    if not current or not stored:
        return REASON_NO_ADDRESS
    if current != stored:
        return REASON_ADDRESS_CHANGED
    if getattr(order, "geocode_status", None) != STATUS_SUCCESS:
        return REASON_GEOCODE_NOT_READY
    return ""


def read_distances(db: Any, orders: Iterable[Any], origin_key: Optional[str]) -> dict[int, DistanceReading]:
    """주문들의 거리를 거리 기억 표에서 읽는다 → ``{order.id: DistanceReading}``.

    표는 주소 지문 묶음으로 **한 번만** 읽는다. 카카오를 부르지 않고 행을 쓰지 않는다(화면 요청 안에서 불러도 안전).
    """
    orders = list(orders)
    out: dict[int, DistanceReading] = {}
    if not origin_key:
        return {o.id: DistanceReading(None, reason=REASON_NO_ORIGIN) for o in orders}
    passing: list[Any] = []
    for order in orders:
        reason = _address_gate(order)
        if reason:
            out[order.id] = DistanceReading(None, reason=reason)
        else:
            passing.append(order)
    if not passing:
        return out
    hashes = sorted({o.address_hash for o in passing})
    rows = {
        r.address_hash: r
        for r in db.query(InstallerPayDistance).filter(
            InstallerPayDistance.origin_key == origin_key,
            InstallerPayDistance.address_hash.in_(hashes),
        )
    }
    for order in passing:
        out[order.id] = _reading_from_row(rows.get(order.address_hash))
    return out


def _reading_from_row(row: Optional[InstallerPayDistance]) -> DistanceReading:
    if row is None:
        return DistanceReading(None, reason=REASON_NOT_MEASURED)
    status = row.status
    if status == "MANUAL":
        meters = _manual_meters(row.manual_km)
        if meters is None:
            return DistanceReading(None, reason=REASON_NOT_MEASURED)
        return DistanceReading(meters, source="MANUAL")
    if status == "OK":
        if row.distance_m is None:
            return DistanceReading(None, reason=REASON_NOT_MEASURED)
        return DistanceReading(int(row.distance_m), source="KAKAO")
    reason = {"RETRY": REASON_RETRY, "ROUTE_FAIL": REASON_ROUTE_FAIL, "REFRESH": REASON_REFRESHING}.get(
        status, REASON_NOT_MEASURED)
    # 다시 재는 중이거나 실패한 행의 옛 값은 보여 주기만 한다 — 셈에는 쓰지 않는다(§5.1.5, 못 잰 날은 운임 보류).
    return DistanceReading(None, reason=reason, previous_m=row.distance_m, last_error=row.last_error)


# --------------------------------------------------------------------------- #
# 재기 — 밤 일꾼용
# --------------------------------------------------------------------------- #
def month_window(today: date) -> tuple[str, str]:
    """지난달 1일 ~ 다음 달 말일(``YYYY-MM-DD`` 글, 양 끝 포함). 날짜 찾기 표의 날짜 칸이 글이라 글로 돌려준다."""
    y, m = today.year, today.month
    py, pm = (y - 1, 12) if m == 1 else (y, m - 1)
    ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
    after_y, after_m = (ny + 1, 1) if nm == 12 else (ny, nm + 1)
    first = date(py, pm, 1)
    last = date.fromordinal(date(after_y, after_m, 1).toordinal() - 1)
    return first.isoformat(), last.isoformat()


def measure_window(db: Any, today: date) -> tuple[str, str]:
    """밤에 잴 날짜 범위 — 이번 달 1일 ~ 다음 달 말일(2026-12-14 사장님 "이번 달 것만 재").

    지난달은 거슬러 올라가 재지 않는다. 지난달 운임이 비면 화면의 '다시 재기'나 손 실행으로 채운다. ``db`` 는 옛 호출을 위해 받기만 한다.
    """
    _first, last = month_window(today)
    return date(today.year, today.month, 1).isoformat(), last


def _candidate_orders(db: Any, today: date) -> list[Order]:
    first, last = measure_window(db, today)
    ids = db.query(OrderScheduleDate.order_id).filter(
        OrderScheduleDate.kind.in_(_MEASURE_KINDS),
        OrderScheduleDate.date >= first,
        OrderScheduleDate.date <= last,
    )
    return (
        db.query(Order)
        .filter(
            Order.id.in_(ids),
            Order.active_filter(),
            shipment_dashboard_order_scope(),
            or_(Order.status.is_(None), Order.status.notin_(_CANCELLED)),
            Order.geocode_status == STATUS_SUCCESS,
            Order.lat.isnot(None),
            Order.lng.isnot(None),
            Order.address_hash.isnot(None),
            Order.address_hash != "",
        )
        .order_by(Order.id)
        .all()
    )


_KIND_ORDER = {"REFRESH": 0, "NEW": 1, "RETRY": 2}


def pick_targets(db: Any, origin_key: str, today: date, limit: Optional[int] = None,
                 orders: Optional[Iterable[Order]] = None) -> tuple[list[MeasureTarget], int]:
    """밤에 잴 주소를 고른다 → ``(잴 것 앞에서 limit 개, 잴 것 전체 수)``.

    조건: :func:`measure_window` 안에 시공일 · AS 방문일이 든 주문(휴지통 · 초안 · 취소 뺌)이고, 좌표 채우기가 success 이며 지금 주소의
    지문이 기억한 지문과 같은 것 가운데, ``(origin_key, address_hash)`` 행이 없거나 ``RETRY`` · ``REFRESH`` 인 것.
    ``orders`` 를 주면 그 주문들에서 고른다(지사 거점). 같은 주소의 주문은 한 번만 센다. 차례는 다시 재기를 누른 것 → 처음 재는 것 → 잠깐 실패한 것(같은 무리 안은 주문 번호순).
    """
    by_hash: dict[str, Order] = {}
    for order in _candidate_orders(db, today) if orders is None else orders:
        if _address_gate(order):
            continue  # 지금 주소가 기억한 주소와 다르면 아직 좌표를 채우는 중이라 잴 수 없다
        by_hash.setdefault(order.address_hash, order)
    if not by_hash:
        return [], 0
    rows = {
        r.address_hash: r.status
        for r in db.query(InstallerPayDistance.address_hash, InstallerPayDistance.status).filter(
            InstallerPayDistance.origin_key == origin_key,
            InstallerPayDistance.address_hash.in_(list(by_hash)),
        )
    }
    targets: list[MeasureTarget] = []
    for address_hash, order in by_hash.items():
        status = rows.get(address_hash)
        if status is None:
            kind = "NEW"
        elif status in ("RETRY", "REFRESH"):
            kind = status
        else:
            continue  # OK · MANUAL · ROUTE_FAIL 은 다시 재지 않는다(ROUTE_FAIL 은 [거리 다시 재기]를 눌러야 함)
        targets.append(MeasureTarget(address_hash, float(order.lat), float(order.lng), order.id, kind))
    targets.sort(key=lambda t: (_KIND_ORDER[t.kind], t.order_id))
    total = len(targets)
    return (targets if limit is None else targets[: max(0, int(limit))]), total


def _short(text: Any, limit: int = 500) -> str:
    return str(text or "")[:limit]


def measure_target(
    db: Any,
    target: MeasureTarget,
    *,
    origin_key: str,
    origin_lat: float,
    origin_lng: float,
    converter: Any,
    now: Any,
) -> str:
    """주소 하나를 재서 표에 쓴다(커밋은 부르는 쪽). 돌려주는 값: 'OK' · 'RETRY' · 'ROUTE_FAIL' · 'SKIPPED'.

    * 길을 찾으면 ``OK``. 행에 앞 값이 있었으면(다시 재기 · 다시 재기 뒤 잠깐 실패) ``prev_distance_m`` 에 남긴다.
    * 잠깐 실패(``failure_kind`` 가 TRANSIENT 이거나 모를 때)는 ``RETRY`` — 다음 밤에 다시. 앞 값은 지우지 않는다.
    * 길 없음(NO_ROUTE)과 카카오가 거리를 안 준 답은 ``ROUTE_FAIL`` — 담당자가 다시 재기를 누르거나 km 를 넣을 때까지 그대로.
    """
    try:
        result = converter.calculate_route(
            origin_lat, origin_lng, target.lat, target.lng, priority=ROUTE_PRIORITY)
    except Exception as exc:  # 변환기는 예외를 결과로 돌려주지만, 대역 · 새 코드가 던져도 밤 전체를 죽이지 않는다
        logger.warning("[INSTALLER_PAY] 길 찾기 예외 — 다음 밤에 다시 잼", exc_info=True)
        result = {"status": "error", "message": f"길 찾기 예외: {exc}", "failure_kind": "TRANSIENT"}
    result = result if isinstance(result, Mapping) else {"status": "error", "message": "길 찾기 답이 비었습니다"}

    row = (
        db.query(InstallerPayDistance)
        .filter(InstallerPayDistance.origin_key == origin_key, InstallerPayDistance.address_hash == target.address_hash)
        .with_for_update()
        .one_or_none()
    )
    if row is not None and row.status in ("OK", "MANUAL"):
        return "SKIPPED"  # 고르고 재는 사이에 다른 쪽이 먼저 채웠다
    created = row is None
    if created:
        row = InstallerPayDistance(origin_key=origin_key, address_hash=target.address_hash, attempts=0)

    meters = result.get("distance_m")
    if result.get("status") == "success" and isinstance(meters, int) and not isinstance(meters, bool) and meters >= 0:
        outcome = "OK"
        if row.distance_m is not None:
            row.prev_distance_m = row.distance_m
        row.distance_m = meters
        row.last_error = None
    elif result.get("status") == "success":
        outcome = "ROUTE_FAIL"
        row.last_error = "카카오가 거리를 주지 않았습니다"
    elif result.get("failure_kind") == "NO_ROUTE":
        outcome = "ROUTE_FAIL"
        row.last_error = _short(result.get("message"))
    else:
        outcome = "RETRY"
        row.last_error = _short(result.get("message"))
    row.status = outcome
    row.priority = ROUTE_PRIORITY
    row.measured_at = now
    row.attempts = int(row.attempts or 0) + 1

    if created:
        try:
            with db.begin_nested():
                db.add(row)
        except IntegrityError:
            return "SKIPPED"  # 같은 시각에 다른 일꾼이 같은 행을 만들었다 — 그쪽 값을 둔다
    return outcome


def measure_now(
    db: Any,
    orders: Iterable[Any],
    *,
    origin: tuple[str, float, float],
    converter: Any,
    now: Any = None,
    limit: int = NOW_MAX,
    time_budget_seconds: float = NOW_TIME_BUDGET_SECONDS,
    clock: Callable[[], float] = time.monotonic,
) -> dict[str, list[int]]:
    """[거리 다시 재기]를 누른 자리에서 고른 주문의 주소를 바로 잰다. 한 주소마다 커밋한다.

    돌려주는 값: ``{"ok": [...], "later": [...], "route_fail": [...]}`` — 주문 번호 목록.
    ``later`` 는 잠깐 실패 · 좌표 채우는 중 · 상한이나 시간을 넘김 · 저장 실패라서 밤 일꾼에게 맡긴 것이다
    (행은 ``REFRESH`` · ``RETRY`` 로 남거나 아직 없으므로 :func:`pick_targets` 가 고른다).
    손으로 넣은 거리(``MANUAL``)는 부르는 쪽이 미리 뺀다 — 여기서도 :func:`measure_target` 이 건너뛴다.
    """
    origin_key, o_lat, o_lng = origin
    by_hash: dict[str, list[Any]] = {}
    for order in orders:
        by_hash.setdefault(getattr(order, "address_hash", None) or "", []).append(order)
    out: dict[str, list[int]] = {"ok": [], "later": [], "route_fail": []}
    started = clock()
    done = 0
    for address_hash, group in by_hash.items():
        ids = sorted(int(o.id) for o in group)
        first = min(group, key=lambda o: int(o.id))
        if (not address_hash or _address_gate(first) or done >= max(0, int(limit))
                or clock() - started >= time_budget_seconds):
            out["later"].extend(ids)
            continue
        done += 1
        target = MeasureTarget(address_hash, float(first.lat), float(first.lng), int(first.id), "REFRESH")
        try:
            outcome = measure_target(db, target, origin_key=origin_key, origin_lat=o_lat, origin_lng=o_lng,
                                     converter=converter, now=now or now_utc_naive())
            db.commit()
        except Exception:
            db.rollback()
            logger.exception("[INSTALLER_PAY] 바로 재기 저장 실패 order_id=%s", target.order_id)
            outcome = "RETRY"
        key = {"OK": "ok", "ROUTE_FAIL": "route_fail"}.get(outcome, "later")
        out[key].extend(ids)
    for key in out:
        out[key].sort()
    return out


def run_nightly(
    db: Any,
    *,
    settings: Optional[Mapping[str, Any]],
    converter: Any = None,
    today: Optional[date] = None,
    now: Any = None,
    apply: bool = True,
    max_per_night: int = DEFAULT_MAX_PER_NIGHT,
    time_budget_seconds: float = DEFAULT_TIME_BUDGET_SECONDS,
    clock: Callable[[], float] = time.monotonic,
) -> dict[str, Any]:
    """밤 한 번의 거리 재기. 한 건마다 커밋해서 시간 제한에 걸려도 잰 만큼은 남는다.

    본사에서 시공 · AS 집을 잰 다음, 지사 거점마다 그 지사가 실측한 집을 잰다(:mod:`branch_distance`). 수와 시간의 상한은 함께 쓴다.
    좌표가 있는 곳이 하나도 없으면 아무것도 하지 않고 ``{"status": "no_origin"}`` 만 돌려준다.
    ``apply`` 가 거짓이면 잴 수만 세고 카카오를 부르지 않으며 아무것도 쓰지 않는다.
    """
    from foms.services.installer_pay.branch_distance import branch_runs   # 그쪽이 이 파일을 읽는다(서로 부름)
    today = today or get_today_kst()
    origin = origin_from_settings(settings)
    runs = [(origin, None)] if origin else []
    runs += branch_runs(db, settings, today)
    if not runs:
        return {"status": "no_origin", "pending": 0, "measured": 0}
    targets: list[tuple[tuple[str, float, float], MeasureTarget]] = []
    pending = 0
    for place, orders in runs:
        found, total = pick_targets(db, place[0], today, limit=max_per_night - len(targets), orders=orders)
        targets += [(place, t) for t in found]
        pending += total
    summary: dict[str, Any] = {"status": "done", "pending": pending, "measured": 0, "ok": 0, "retry": 0,
                               "route_fail": 0, "skipped": 0, "left": pending, "applied": bool(apply)}
    if not apply or not targets:
        return summary
    if converter is None:
        converter = FOMSAddressConverter()
    started = clock()
    for (origin_key, o_lat, o_lng), target in targets:
        if clock() - started >= time_budget_seconds:
            summary["status"] = "time_budget"
            break
        try:
            outcome = measure_target(db, target, origin_key=origin_key, origin_lat=o_lat, origin_lng=o_lng,
                                     converter=converter, now=now or now_utc_naive())
            db.commit()
        except Exception:
            db.rollback()
            logger.exception("[installer_pay_distances] 거리 저장 실패 order_id=%s", target.order_id)
            summary["skipped"] += 1
            continue
        summary["measured"] += 1
        key = {"OK": "ok", "RETRY": "retry", "ROUTE_FAIL": "route_fail"}.get(outcome)
        if key:
            summary[key] += 1
        else:
            summary["skipped"] += 1
            summary["measured"] -= 1
    summary["left"] = max(0, pending - summary["ok"] - summary["route_fail"])
    return summary


def distance_dicts(readings: Mapping[int, Any]) -> dict[str, dict[str, Any]]:
    """화면에 내는 거리 표 ``{주문 번호 글자: {km, source, reason, previous_km}}``. 못 잰 거리는 ``None``."""
    def km(reading: Any, field: str) -> Optional[int]:
        meters = getattr(reading, field, None)
        return None if meters is None else km_from_meters(meters)

    return {str(oid): {"km": km(r, "meters"), "source": getattr(r, "source", "") or "",
                       "reason": getattr(r, "reason", "") or "", "previous_km": km(r, "previous_m")}
            for oid, r in readings.items()}
