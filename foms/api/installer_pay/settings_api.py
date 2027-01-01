"""설치 시공비 — 설정 · 운임 미리 셈 · 거리 다시 재기(설계서 §5.3.2 · §5.2.2 · §5.2.5).

- ``GET /settings`` → ``{version, settings, accounts}`` — accounts = 이을 수 있는 시공팀 계정 ``[{id, name, username}]``
- ``PUT /settings`` ``{base_version, settings}`` → ``{version, settings}``. 그사이 다른 사람이 저장했으면 409.
  기준 주소가 있는데 좌표가 비었으면(화면은 주소를 고치면 좌표를 비워 보낸다) 저장 전에 카카오로 좌표를 찾아 채운다.
  못 찾으면 400 — 좌표 없는 본사로 저장하면 운임 셈이 조용히 멈추기 때문이다(§5.1.4).
- ``POST /settings/freight-preview`` ``{km, rule}`` → ``{km, freight}`` — 쓰는 것은 없다(운임 셈을 서버 한 곳에 두려고).
- ``POST /distances/refresh`` ``{order_ids: [...]}`` → ``{refreshed, not_measured_yet, skipped, measured}`` — 거리 기억 행을
  ``REFRESH`` 로 바꿔 두고(앞 값은 ``prev_distance_m`` 에 남김) 그 자리에서 카카오로 바로 잰다(많아야 20곳 · 15초).
  ``measured`` = ``{ok, later, route_fail}`` 주문 번호 목록. ``later`` 는 다음 밤 일꾼이 잰다(사장님 12-15).
"""
from __future__ import annotations

import logging
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from flask import request
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from db import get_db
from foms.api.installer_pay import accounting_user, fail, installer_pay_api_bp, ok
from foms.core.own_words import own_words
from foms.services.common.address_converter import FOMSAddressConverter
from foms.services.installer_pay import live_cache
from foms.services.installer_pay.branch_rules import measure_origins
from foms.services.installer_pay.distance import measure_now, origin_from_settings
from foms.services.installer_pay.freight import freight_for_km
from foms.services.installer_pay.settings import InstallerPaySettingsError, load_settings, save_settings
from foms.services.installer_pay.settings_phone import worker_account_choices
from models import InstallerPayDistance, Order, SecurityLog

logger = logging.getLogger(__name__)

KM_MAX = 10_000
REFRESH_MAX = 200
_SAVE_FAILED = "저장하지 못했습니다. 잠시 뒤 다시 해 주세요."
_STALE = "그사이 다른 사람이 설치 시공비 설정을 저장했습니다. 화면을 새로 고친 뒤 다시 해 주세요."
_ORIGIN_NOT_FOUND = "기준 주소의 위치를 찾지 못했습니다. 주소를 도로명이나 지번까지 정확히 적어 주세요."
_ORIGIN_LOOKUP_FAILED = "기준 주소의 위치를 지금 찾을 수 없습니다. 잠시 뒤 다시 저장해 주세요."


def _route_converter():
    """길 찾기 변환기. 시험에서 바꿔 끼울 수 있게 따로 둔다."""
    return FOMSAddressConverter()


def _geocode(address: str):
    """주소 → ``(lat, lng)``. 못 찾으면 ``(None, None)``. 시험에서 바꿔 끼울 수 있게 따로 둔다."""
    lat, lng, _status, _kind = FOMSAddressConverter().convert_address_with_reason(address)
    return lat, lng


def _fill_origin_coords(settings) -> str | None:
    """기준 주소와 지사 거점 주소에 좌표가 비었으면 찾아 채운다(제자리 수정). 못 하면 화면에 보일 까닭, 되면 None."""
    if not isinstance(settings, dict):
        return None
    if error := _fill_coords(settings.get("origin"), "기준 주소"):
        return error
    found: dict[str, dict] = {}   # 같은 주소는 한 번만 찾는다
    for origin in measure_origins(settings):
        address = str(origin.get("address") or "").strip()
        if address in found and origin.get("lat") in (None, ""):
            origin.update(found[address])
        elif error := _fill_coords(origin, "거점 주소"):
            return error
        found[address] = {"lat": origin.get("lat"), "lng": origin.get("lng")}
    return None


def _fill_coords(origin, label: str) -> str | None:
    if not isinstance(origin, dict):
        return None
    address = str(origin.get("address") or "").strip()
    if not address or (origin.get("lat") not in (None, "") and origin.get("lng") not in (None, "")):
        return None
    try:
        lat, lng = _geocode(address)
    except Exception:  # 열쇠 없음 · 끊김 — 주소 탓이 아니다
        logger.exception("[INSTALLER_PAY] %s 좌표 찾기 실패", label)
        return _ORIGIN_LOOKUP_FAILED.replace("기준 주소", label)
    if lat is None or lng is None:
        return _ORIGIN_NOT_FOUND.replace("기준 주소", label)
    origin["lat"], origin["lng"] = float(lat), float(lng)
    return None


def _body() -> dict:
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


@installer_pay_api_bp.route("/settings", methods=["GET"], endpoint="get_settings")
def api_get_settings():
    """설정 읽기(줄이 없으면 version 0 과 처음 값)."""
    _actor, denied = accounting_user()
    if denied:
        return denied
    db = get_db()
    version, settings = load_settings(db)
    accounts = worker_account_choices(db)   # 기사님 줄 '로그인 계정' 칸 — 시공팀 계정만
    db.rollback()
    return ok({"version": version, "settings": settings, "accounts": accounts})


@installer_pay_api_bp.route("/settings", methods=["PUT"], endpoint="save_settings")
def api_save_settings():
    """설정 전체 저장. 화면이 본 version 이 지금과 다르면 409."""
    actor, denied = accounting_user()
    if denied:
        return denied
    body = _body()
    base_version = body.get("base_version", body.get("version"))
    origin_error = _fill_origin_coords(body.get("settings"))
    if origin_error:
        return fail(400, origin_error)
    db = get_db()
    try:
        version, cleaned = save_settings(db, body.get("settings"), base_version=base_version,
                                         actor_user_id=int(actor.id))
        db.add(SecurityLog(
            user_id=int(actor.id), action="INSTALLER_PAY_SETTINGS_SAVED", target_type="installer_pay_settings",
            target_id=version, message=f"설치 시공비 설정 저장: version {version}",
            detail={"version": version, "price_versions": len(cleaned["price_versions"]),
                    "workers": len(cleaned["workers"]), "phone_level": cleaned.get("phone_level"),
                    "office_phone": cleaned.get("office_phone"),
                    "pay_day": cleaned.get("pay_day")},
        ))
        db.commit()
    except InstallerPaySettingsError as exc:
        db.rollback()
        return fail(exc.status, str(exc))
    except IntegrityError:  # 줄이 없던 때 첫 저장이 동시에 두 번 — 나중 것은 낡은 화면이다
        db.rollback()
        return fail(409, _STALE)
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[INSTALLER_PAY] 설정 저장 실패")
        return fail(500, _SAVE_FAILED)
    return ok({"version": version, "settings": cleaned})


@installer_pay_api_bp.route("/settings/freight-preview", methods=["POST"], endpoint="freight_preview")
def api_freight_preview():
    """[바로 계산해 보기] — km(사사오입해 정수로) 와 운임 규칙으로 운임을 셈한다. 쓰는 것은 없다."""
    _actor, denied = accounting_user()
    if denied:
        return denied
    body = _body()
    try:
        km = int(Decimal(str(body.get("km"))).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    except (InvalidOperation, ValueError, TypeError):
        return fail(400, "거리(km)를 숫자로 넣어 주세요.")
    if not 0 <= km <= KM_MAX:
        return fail(400, f"거리는 0 ~ {KM_MAX:,}km 사이로 넣어 주세요.")
    rule = body.get("rule")
    if rule is not None and not isinstance(rule, dict):
        return fail(400, "운임 규칙 모양이 맞지 않아요.")
    try:
        freight = freight_for_km(km, rule)
    except (ValueError, TypeError) as exc:
        return fail(400, own_words(exc, "운임 규칙 값은 숫자로 넣어 주세요."))
    return ok({"km": km, "freight": freight})


def _order_ids(raw) -> list[int] | None:
    if not isinstance(raw, list) or not raw or len(raw) > REFRESH_MAX:
        return None
    out: list[int] = []
    for value in raw:
        if isinstance(value, bool) or not str(value).strip().isdigit():
            return None
        out.append(int(value))
    return sorted(set(out))


@installer_pay_api_bp.route("/distances/refresh", methods=["POST"], endpoint="refresh_distances")
def api_refresh_distances():
    """고른 주문의 주소를 다시 재도록 표시하고 그 자리에서 바로 잰다. 바로 못 잰 것은 다음 밤에 잰다."""
    actor, denied = accounting_user()
    if denied:
        return denied
    ids = _order_ids(_body().get("order_ids"))
    if ids is None:
        return fail(400, f"다시 잴 주문을 1 ~ {REFRESH_MAX}건 골라 주세요.")
    db = get_db()
    try:
        _version, settings = load_settings(db)
        origin = origin_from_settings(settings)
        if origin is None:
            db.rollback()
            return fail(400, "본사 주소의 좌표를 설정에 먼저 넣어 주세요.")
        orders = db.query(Order.id, Order.address_hash).filter(Order.id.in_(ids), Order.active_filter()).all()
        by_hash: dict[str, list[int]] = {}
        for oid, address_hash in orders:
            if address_hash:
                by_hash.setdefault(address_hash, []).append(int(oid))
        rows = db.query(InstallerPayDistance).filter(
            InstallerPayDistance.origin_key == origin[0],
            InstallerPayDistance.address_hash.in_(list(by_hash) or [""]),
        ).all() if by_hash else []
        refreshed = 0
        manual: list[int] = []
        for row in rows:
            if row.status == "MANUAL":
                # 사람이 직접 넣은 거리는 밤 재기가 덮지 않는다 — 건너뛴 것으로 알린다.
                manual.extend(by_hash.get(row.address_hash, []))
                continue
            if row.status != "REFRESH":
                if row.distance_m is not None:
                    row.prev_distance_m = row.distance_m
                row.status = "REFRESH"
                row.attempts = 0
                row.last_error = None
            refreshed += 1
        seen = {r.address_hash for r in rows}
        waiting = sorted(oid for h, oids in by_hash.items() if h not in seen for oid in oids)
        skipped = sorted((set(ids) - {oid for oids in by_hash.values() for oid in oids}) | set(manual))
        db.add(SecurityLog(
            user_id=int(actor.id), action="INSTALLER_PAY_DISTANCE_REFRESH", target_type="installer_pay_distance",
            target_id=None, message=f"설치 시공비 거리 다시 재기 표시: 주소 {refreshed}곳",
            detail={"order_ids": ids, "refreshed": refreshed, "not_measured_yet": waiting, "skipped": skipped},
        ))
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[INSTALLER_PAY] 거리 다시 재기 표시 실패")
        return fail(500, _SAVE_FAILED)
    manual_set = set(manual)
    measure_ids = sorted(oid for oids in by_hash.values() for oid in oids if oid not in manual_set)
    measured = {"ok": [], "later": list(measure_ids), "route_fail": []}
    if measure_ids:
        try:
            targets = db.query(Order).filter(Order.id.in_(measure_ids)).all()
            measured = measure_now(db, targets, origin=origin, converter=_route_converter())
        except Exception:  # 표시는 이미 저장됐다 — 바로 재기가 깨져도 밤 일꾼이 잰다
            db.rollback()
            logger.exception("[INSTALLER_PAY] 거리 바로 재기 실패 — 밤에 잼")
    live_cache.drop()   # 거리는 주문에 붙어 어느 달인지 모른다 — 전부 지운다
    return ok({"refreshed": refreshed, "not_measured_yet": waiting, "skipped": skipped, "measured": measured})
