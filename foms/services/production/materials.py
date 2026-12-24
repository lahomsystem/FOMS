"""생산 도면별 자재 입력 — 자재 목록(프리셋) 읽기 · 만들기 · 고치기 · 순서, 직접 적은 자재 모으기 · 목록에 넣기, 카드 진행(설계서 2026-12-17 §3 · §6 · §9).

도면 장마다 넣는 기록의 저장 · 읽기는 :mod:`foms.services.production.materials_write` 가 맡는다(이 파일 500줄 안쪽을 지키려고 나눴다).
API(``foms/api/production/materials.py``)는 스위치 · 로그인 · 문 · 몸 읽기 · 커밋 · 되감기만 하고 여기를 부른다.

* 스위치 ``FOMS_PRODUCTION_MATERIALS``(기본 꺼짐) — 읽는 곳은 :func:`enabled` 하나.
* 주문 ``structured_data`` 는 건드리지 않는다(``ProductionPartMark`` 와 같은 까닭 — 동시 편집 · ``mutation_version`` 보존).
* 받는 값 검사(수량 · 이름 · 모델 번호)는 쿼리 없는 순수 함수다 — 시험이 바로 부른다.
* 거절은 :class:`MaterialRefusal`(코드 · 글 · 상태 번호). 코드는 화면이 글을 고르는 열쇠다.
"""

from __future__ import annotations

import datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Iterable, Optional

from sqlalchemy import cast, func, null, select, update
from sqlalchemy import Numeric, String
from sqlalchemy.orm import Session

from foms.services.datetime_kst import now_utc_naive
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.feature_flags import env_bool
from foms.services.orders.drawing_fix import fix_ident
from foms.services.production.part_mark_notes import actor_name
from models import Order, ProductionMaterial, ProductionMaterialNone, ProductionMaterialUse

SWITCH_ENV = "FOMS_PRODUCTION_MATERIALS"

#: 종류(``category``) — 목록에서 묶어 보여 주는 단위.
CATEGORIES = ("BOARD", "EDGE", "GLASS", "HARDWARE", "ETC")
#: 단위(``unit``).
UNITS = ("장", "m", "개", "롤", "통")
NAME_MAX = 40
MODEL_MAX = 40
MODELS_MAX = 30
QTY_MAX = Decimal("99999.9")
CARD_SUMMARY_MAX = 3

MESSAGES = {
    "BAD_REQUEST": "보낸 값이 올바르지 않아요.",
    "NAME_REQUIRED": "자재 이름을 적어 주세요.",
    "NAME_TOO_LONG": f"자재 이름은 {NAME_MAX}자까지 적을 수 있어요.",
    "NAME_DUPLICATE": "같은 이름의 자재가 이미 있어요.",
    "BAD_CATEGORY": "자재 종류를 다시 골라 주세요.",
    "BAD_UNIT": "단위를 다시 골라 주세요.",
    "MODELS_TOO_MANY": f"모델 번호는 {MODELS_MAX}개까지 넣을 수 있어요.",
    "MODEL_TOO_LONG": f"모델 번호는 {MODEL_MAX}자까지 적을 수 있어요.",
    "BAD_QTY": "수량을 다시 확인해 주세요.",
    "QTY_BOARD_STEP": "장 단위는 0.5장씩 넣을 수 있어요.",
    "QTY_WHOLE": "개 · 롤 · 통은 소수 없이 넣어 주세요.",
    "QTY_METER_STEP": "m 는 소수 첫째 자리까지 넣을 수 있어요.",
    "QTY_NOT_POSITIVE": "수량은 0보다 커야 해요.",
    "TOO_MANY_LINES": "한 도면에 넣을 수 있는 줄이 너무 많아요.",
    "MATERIAL_OFF": "꺼 둔 자재예요. 자재 목록에서 다시 켜 주세요.",
    "MATERIAL_CHANGED": "다른 사람이 방금 고쳤어요. 새로 불러올게요.",
    "DRAWING_NOT_CURRENT": "도면이 바뀌었어요. 새로 불러올게요.",
    "FORBIDDEN": "자재는 생산팀과 관리자만 넣을 수 있어요.",
    "NOT_FOUND": "찾을 수 없어요.",
}
_STATUS = {"BAD_REQUEST": 400, "NOT_FOUND": 404, "FORBIDDEN": 403, "MATERIAL_CHANGED": 409, "DRAWING_NOT_CURRENT": 409,
           "NAME_DUPLICATE": 409, "MATERIAL_OFF": 409}


class MaterialRefusal(Exception):
    """거절 — 코드 · 글 · 상태 번호. 코드가 :data:`_STATUS` 에 없으면 400."""

    def __init__(self, code: str, message: Optional[str] = None, status: Optional[int] = None) -> None:
        super().__init__(code)
        self.code = code
        self.message = message or MESSAGES.get(code, MESSAGES["BAD_REQUEST"])
        self.status = status or _STATUS.get(code, 400)


def enabled() -> bool:
    """자재 입력 스위치가 켜졌는지(환경 변수 ``FOMS_PRODUCTION_MATERIALS``, 없으면 꺼짐)."""
    return env_bool(SWITCH_ENV, False)


# --------------------------------------------------------------------------- #
# 받는 값 검사(쿼리 0)
# --------------------------------------------------------------------------- #
def norm_name(name: Any) -> str:
    """이름 겹침 비교 열쇠 — 띄어쓰기 · 대소문자를 없앤 글(색인 ``lower(regexp_replace(name, '\\s', '', 'g'))`` 와 같은 뜻)."""
    return "".join(str(name or "").split()).lower()


def clean_name(value: Any) -> str:
    """자재 이름 — 앞뒤 공백을 없애고 속의 공백은 한 칸으로. 비면 ``NAME_REQUIRED``, 40자 넘으면 ``NAME_TOO_LONG``."""
    if value is not None and not isinstance(value, str):
        raise MaterialRefusal("BAD_REQUEST")
    text = " ".join((value or "").split())
    if not text:
        raise MaterialRefusal("NAME_REQUIRED")
    if len(text) > NAME_MAX:
        raise MaterialRefusal("NAME_TOO_LONG")
    return text


def clean_category(value: Any) -> str:
    if value not in CATEGORIES:
        raise MaterialRefusal("BAD_CATEGORY")
    return str(value)


def clean_unit(value: Any) -> str:
    if value not in UNITS:
        raise MaterialRefusal("BAD_UNIT")
    return str(value)


def clean_model_no(value: Any) -> Optional[str]:
    """줄의 모델 번호 — 빈 글은 None, 40자 넘으면 ``MODEL_TOO_LONG``."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise MaterialRefusal("BAD_REQUEST")
    text = " ".join(value.split())
    if len(text) > MODEL_MAX:
        raise MaterialRefusal("MODEL_TOO_LONG")
    return text or None


def clean_models(value: Any) -> list[str]:
    """목록의 모델 번호들 — 30개 · 각 40자. 빈 글은 버리고 겹친 것은 앞의 것만 남긴다."""
    if value is None:
        return []
    if not isinstance(value, list):
        raise MaterialRefusal("BAD_REQUEST")
    out: list[str] = []
    for item in value:
        text = clean_model_no(item)
        if text and text not in out:
            out.append(text)
    if len(out) > MODELS_MAX:
        raise MaterialRefusal("MODELS_TOO_MANY")
    return out


def clean_qty(value: Any, unit: str) -> Decimal:
    """수량 검사 — 0 보다 크고, 장은 0.5 단위 · 개 · 롤 · 통은 정수 · m 는 소수 첫째 자리까지.

    Args:
        value: 숫자 또는 숫자 글(불리언 · 빈 글 · NaN · 무한대는 거절).
        unit: 줄의 단위(:data:`UNITS`).

    Returns:
        소수 첫째 자리로 맞춘 ``Decimal``.

    Raises:
        MaterialRefusal: ``BAD_QTY`` · ``QTY_NOT_POSITIVE`` · ``QTY_BOARD_STEP`` · ``QTY_WHOLE`` · ``QTY_METER_STEP``.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float, str, Decimal)):
        raise MaterialRefusal("BAD_QTY")
    try:
        qty = Decimal(str(value).strip())
    except InvalidOperation:
        raise MaterialRefusal("BAD_QTY") from None
    if not qty.is_finite():
        raise MaterialRefusal("BAD_QTY")
    if qty <= 0:
        raise MaterialRefusal("QTY_NOT_POSITIVE")
    if qty > QTY_MAX:
        raise MaterialRefusal("BAD_QTY")
    if unit == "장" and (qty * 2) != (qty * 2).to_integral_value():
        raise MaterialRefusal("QTY_BOARD_STEP")
    if unit in ("개", "롤", "통") and qty != qty.to_integral_value():
        raise MaterialRefusal("QTY_WHOLE")
    if unit == "m" and (qty * 10) != (qty * 10).to_integral_value():
        raise MaterialRefusal("QTY_METER_STEP")
    return qty.quantize(Decimal("0.1"))


def fmt_qty(qty: Any) -> str:
    """수량 글 — 정수면 ``5``, 아니면 ``5.5``."""
    value = Decimal(str(qty))
    return str(int(value)) if value == value.to_integral_value() else format(value.normalize(), "f")


def _text_to_dt(value: Any) -> datetime.datetime:
    if not isinstance(value, str) or not value.strip():
        raise MaterialRefusal("BAD_REQUEST")
    try:
        return datetime.datetime.fromisoformat(value.strip())
    except ValueError:
        raise MaterialRefusal("BAD_REQUEST") from None


# --------------------------------------------------------------------------- #
# 자재 목록
# --------------------------------------------------------------------------- #
def material_view(row: ProductionMaterial) -> dict[str, Any]:
    """자재 한 줄의 응답 꼴. ``updated_at`` 은 고칠 때 되돌려 보내는 부딪힘 확인표(ISO 글)다."""
    return {
        "id": int(row.id), "name": row.name, "category": row.category, "unit": row.unit,
        "models": list(row.models or []), "pinned": bool(row.pinned), "active": bool(row.active),
        "sort_order": int(row.sort_order), "updated_by_name": row.updated_by_name,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def list_materials(db: Session) -> list[dict[str, Any]]:
    """자재 목록 전부(끈 것 포함 — ``active`` 로 가른다). 켜진 것이 앞(순서대로), 끈 것은 맨 아래(순서대로). 쿼리 1."""
    rows = (db.query(ProductionMaterial)
            .order_by(ProductionMaterial.active.desc(), ProductionMaterial.sort_order, ProductionMaterial.id).all())
    return [material_view(row) for row in rows]


def _name_taken(db: Session, name: str, *, except_id: Optional[int] = None) -> Optional[ProductionMaterial]:
    """켜진 줄 가운데 같은 이름(띄어쓰기 · 대소문자 무시)이 있으면 그 줄. 목록이 작아 파이썬에서 견준다."""
    key = norm_name(name)
    query = db.query(ProductionMaterial).filter(ProductionMaterial.active.is_(True))
    if except_id is not None:
        query = query.filter(ProductionMaterial.id != except_id)
    return next((row for row in query.all() if norm_name(row.name) == key), None)


def create_material(db: Session, user: Any, body: Any) -> dict[str, Any]:
    """자재 만들기 — 이름 · 종류(기본 기타) · 단위 · 모델 번호 · 늘 보이기 · 켬(기본 켬). 순서는 맨 끝."""
    if not isinstance(body, dict):
        raise MaterialRefusal("BAD_REQUEST")
    name = clean_name(body.get("name"))
    category = clean_category(body.get("category", "ETC"))
    unit = clean_unit(body.get("unit"))
    models = clean_models(body.get("models"))
    pinned, active = bool(body.get("pinned", False)), bool(body.get("active", True))
    if active and _name_taken(db, name):
        raise MaterialRefusal("NAME_DUPLICATE")
    last = db.query(func.max(ProductionMaterial.sort_order)).scalar() or 0
    row = ProductionMaterial(name=name, category=category, unit=unit, models=models, pinned=pinned, active=active,
                             sort_order=int(last) + 10, updated_by_user_id=getattr(user, "id", None),
                             updated_by_name=actor_name(user))
    db.add(row)
    db.flush()
    return material_view(row)


def patch_material(db: Session, user: Any, material_id: int, body: Any) -> dict[str, Any]:
    """자재 고치기 — ``updated_at``(보던 때)이 지금 값과 다르면 409 ``MATERIAL_CHANGED``. 보낸 칸만 바꾼다(줄은 지우지 않는다 — 끄기만)."""
    if not isinstance(body, dict):
        raise MaterialRefusal("BAD_REQUEST")
    row = db.query(ProductionMaterial).filter(ProductionMaterial.id == int(material_id)).with_for_update().first()
    if row is None:
        raise MaterialRefusal("NOT_FOUND")
    if row.updated_at is None or _text_to_dt(body.get("updated_at")) != row.updated_at:
        raise MaterialRefusal("MATERIAL_CHANGED")
    name = clean_name(body["name"]) if "name" in body else row.name
    active = bool(body["active"]) if "active" in body else bool(row.active)
    if active and _name_taken(db, name, except_id=int(row.id)):
        raise MaterialRefusal("NAME_DUPLICATE")
    if "category" in body:
        row.category = clean_category(body["category"])
    if "unit" in body:
        row.unit = clean_unit(body["unit"])
    if "models" in body:
        row.models = clean_models(body["models"])
    if "pinned" in body:
        row.pinned = bool(body["pinned"])
    row.name, row.active = name, active
    row.updated_by_user_id, row.updated_by_name = getattr(user, "id", None), actor_name(user)
    row.updated_at = max(now_utc_naive(), row.updated_at + datetime.timedelta(microseconds=1))  # 시계가 같은 값을 또 줘도(Windows 15ms) 확인표는 늘 바뀐다 · 바뀐 칸이 없어도 고친 사람 · 때를 남긴다(다음 확인표가 새로 나간다)
    db.flush()
    return material_view(row)


def reorder_materials(db: Session, user: Any, ids: Any) -> list[dict[str, Any]]:
    """순서 바꾸기 — 보낸 id 차례가 앞, 안 보낸 줄은 옛 차례대로 뒤. 차례가 바뀐 줄에는 고친 사람을 남긴다.

    줄의 ``updated_at`` 은 건드리지 않는다(고치는 사람의 확인표 보존).
    """
    if not isinstance(ids, list) or any(isinstance(i, bool) or not isinstance(i, int) for i in ids) or len(set(ids)) != len(ids):
        raise MaterialRefusal("BAD_REQUEST")
    rows = (db.query(ProductionMaterial)
            .order_by(ProductionMaterial.active.desc(), ProductionMaterial.sort_order, ProductionMaterial.id).with_for_update().all())
    known = {int(r.id) for r in rows}
    if any(i not in known for i in ids):
        raise MaterialRefusal("NOT_FOUND")
    order = list(ids) + [int(r.id) for r in rows if int(r.id) not in set(ids)]
    now_orders = {int(r.id): int(r.sort_order) for r in rows}
    for position, material_id in enumerate(order, start=1):
        wanted = position * 10
        if now_orders[material_id] != wanted:
            db.execute(update(ProductionMaterial).where(ProductionMaterial.id == material_id)
                       .values(sort_order=wanted, updated_at=ProductionMaterial.updated_at,
                               updated_by_user_id=getattr(user, "id", None), updated_by_name=actor_name(user)))
    db.expire_all()
    return list_materials(db)


# --------------------------------------------------------------------------- #
# 공장에서 직접 적은 자재 → 목록에 넣기
# --------------------------------------------------------------------------- #
def free_names(db: Session, limit: int = 200) -> list[dict[str, Any]]:
    """``material_id`` 가 비어 있는 기록을 ``lower(trim(이름)), 단위`` 로 묶어 이름 · 단위 · 횟수 · 주문 수 · 마지막 때 · 마지막에 적은 사람을 낸다. 쿼리 2."""
    key = func.lower(func.trim(ProductionMaterialUse.material_name))
    rows = (db.query(func.max(ProductionMaterialUse.material_name), ProductionMaterialUse.unit, func.count(ProductionMaterialUse.id),
                     func.count(func.distinct(ProductionMaterialUse.order_id)), func.max(ProductionMaterialUse.updated_at))
            .filter(ProductionMaterialUse.material_id.is_(None))
            .group_by(key, ProductionMaterialUse.unit)
            .order_by(func.count(ProductionMaterialUse.id).desc(), func.max(ProductionMaterialUse.updated_at).desc())
            .limit(int(limit)).all())
    by_whom = _last_writers(db, [(name, unit) for name, unit, *_ in rows])
    return [{"name": name, "unit": unit, "count": int(count), "orders": int(orders),
             "last_at": last.isoformat() if last else None,
             "last_by_name": by_whom.get((str(name).strip().lower(), unit))} for name, unit, count, orders, last in rows]


def _last_writers(db: Session, pairs: list[tuple[Any, str]]) -> dict[tuple[str, str], Optional[str]]:
    """이름 · 단위 묶음마다 가장 나중에 고친 줄의 적은 사람 이름. 묶음이 없으면 쿼리 0."""
    wanted = {(str(name).strip().lower(), unit) for name, unit in pairs}
    if not wanted:
        return {}
    key = func.lower(func.trim(ProductionMaterialUse.material_name))
    rows = (db.query(key, ProductionMaterialUse.unit, ProductionMaterialUse.updated_by_name)
            .filter(ProductionMaterialUse.material_id.is_(None), key.in_([k for k, _ in wanted]))
            .order_by(ProductionMaterialUse.updated_at.asc(), ProductionMaterialUse.id.asc()).all())
    out: dict[tuple[str, str], Optional[str]] = {}
    for name, unit, who in rows:  # 오래된 줄부터 덮어써서 마지막 줄의 이름이 남는다
        if (name, unit) in wanted:
            out[(name, unit)] = who
    return out


def promote_free_name(db: Session, user: Any, body: Any) -> dict[str, Any]:
    """직접 적은 이름 하나를 목록에 넣고, 같은 이름 · 같은 단위의 옛 기록에 ``material_id`` 를 이어 준다(이름 스냅샷은 그대로).

    같은 이름이 이미 켜진 목록에 있으면(같은 단위) 새로 만들지 않고 그 자재에 옛 기록만 잇는다. 단위가 다르면 ``NAME_DUPLICATE``.

    Returns:
        ``{"material": 자재 한 줄, "linked": 이어 준 기록 수, "created": 새로 만들었는지}``.
    """
    if not isinstance(body, dict):
        raise MaterialRefusal("BAD_REQUEST")
    name = clean_name(body.get("name"))
    unit = clean_unit(body.get("unit"))
    key = name.strip().lower()
    match = (ProductionMaterialUse.material_id.is_(None), func.lower(func.trim(ProductionMaterialUse.material_name)) == key,
             ProductionMaterialUse.unit == unit)
    if db.query(func.count(ProductionMaterialUse.id)).filter(*match).scalar() == 0:
        raise MaterialRefusal("NOT_FOUND")
    existing = _name_taken(db, name)
    created = existing is None
    if existing is not None:
        if existing.unit != unit:
            raise MaterialRefusal("NAME_DUPLICATE")
        db.execute(update(ProductionMaterial).where(ProductionMaterial.id == int(existing.id))
                   .values(updated_at=ProductionMaterial.updated_at, updated_by_user_id=getattr(user, "id", None),
                           updated_by_name=actor_name(user)))  # 이어 준 사람을 남긴다(확인표 updated_at 은 그대로)
        db.refresh(existing)
        view = material_view(existing)
        material_id = int(existing.id)
    else:
        view = create_material(db, user, {"name": name, "category": body.get("category", "ETC"), "unit": unit,
                                          "pinned": bool(body.get("pinned", False))})
        material_id = int(view["id"])
    result = db.execute(update(ProductionMaterialUse).where(*match).values(material_id=material_id,
                                                                            updated_at=ProductionMaterialUse.updated_at))
    return {"material": view, "linked": int(result.rowcount or 0), "created": created}


# --------------------------------------------------------------------------- #
# 생산 홈 카드 — 자재 칸
# --------------------------------------------------------------------------- #
def _sheet_idents(sd: Any) -> list[str]:
    """지금 확정 도면 장의 열쇠들(쿼리 0)."""
    return [ident for ident in (fix_ident(e) for e in resolve_final_drawing_files(sd)) if ident]


def day_progress(files: Iterable[Any], days: dict[str, list[str]], filled: set[str],
                 by_ident: dict[str, dict[tuple[str, str, str], Decimal]]) -> dict[str, dict[str, Any]]:
    """날짜 나눔 주문의 날마다 자재 칸 값 ``{날: {done, total, summary, keys}}`` — 그 날 도면 장에 넣은 것만 센다(쿼리 0).

    Args:
        files: 지금 확정 도면 장(``resolve_final_drawing_files``).
        days: 시공일(ISO) → 그 날 묶음의 도면 key 들.
        filled: 기록이나 '자재 없음' 표지가 있는 장의 열쇠.
        by_ident: 장 열쇠 → 자재별 합계.
    """
    entries = [(entry.get("key"), fix_ident(entry)) for entry in files]
    out: dict[str, dict[str, Any]] = {}
    for day, keys in days.items():
        idents = [ident for key, ident in entries if ident and key in keys]
        totals: dict[tuple[str, str, str], Decimal] = {}
        for ident in dict.fromkeys(idents):
            for slot, qty in by_ident.get(ident, {}).items():
                totals[slot] = totals.get(slot, Decimal(0)) + qty
        out[day] = {"done": len(set(idents) & filled), "total": len(idents), "summary": card_summary(totals), "keys": list(keys)}
    return out


def material_progress_by_order(db: Session, orders: Iterable[Any],
                               days: dict[int, dict[str, list[str]]] | None = None) -> dict[int, dict[str, Any]]:
    """카드의 자재 칸 값 — 주문마다 ``{"done": k, "total": N, "summary": "18T MDF 6 · 15T PB 3"}``. **쿼리 1번**(기록 묶음 + 표지 합침).

    N = 지금 확정 도면 장 수, k = 기록이 있거나 "자재 없음" 표지가 있는 **지금 도면** 장 수(빠진 장의 기록은 k 에 안 센다).
    ``summary`` = 이 주문에 넣은 자재 가운데 많이 쓴 판재 셋(판재가 없으면 아무 종류나)을 ``이름 합계`` 로 이은 글 — 기록이 없으면 빈 글.
    빠진 장에 넣은 기록도 실제로 쓴 것이라 합계에는 들어간다(설계서 §5).

    Args:
        db: 세션.
        orders: 이미 읽어 둔 ``Order`` 들(``structured_data`` 로 도면 장 수를 센다 — 추가 쿼리 없음). 정수 id 가 섞이면 그것만 한 번 더 읽는다.
        days: 날짜 나눔 주문만 ``{주문 id: {시공일: 그 날 도면 key 들}}`` — 그 주문 칸에 ``days``(:func:`day_progress`)를 더 단다.

    Returns:
        ``{주문 id: {...}}`` — 넘긴 주문마다 한 칸(기록이 없으면 ``done`` 0 · 빈 글).
    """
    sheets: dict[int, list[str]] = {}
    split = days or {}
    split_files: dict[int, list[Any]] = {}
    ids_only: list[int] = []
    for item in orders:
        if isinstance(item, int):
            ids_only.append(int(item))
        else:
            sheets[int(item.id)] = _sheet_idents(item.structured_data)
            if int(item.id) in split:
                split_files[int(item.id)] = resolve_final_drawing_files(item.structured_data)
    if ids_only:
        for order_id, sd in db.query(Order.id, Order.structured_data).filter(Order.id.in_(ids_only)).all():
            sheets[int(order_id)] = _sheet_idents(sd)
    result = {oid: {"done": 0, "total": len(idents), "summary": ""} for oid, idents in sheets.items()}
    if not sheets:
        return result
    uses = (select(ProductionMaterialUse.order_id.label("o"), ProductionMaterialUse.drawing_ident.label("i"),
                   ProductionMaterialUse.material_name.label("n"), ProductionMaterialUse.category.label("c"),
                   ProductionMaterialUse.unit.label("u"), func.sum(ProductionMaterialUse.qty).label("q"))
            .where(ProductionMaterialUse.order_id.in_(list(sheets)))
            .group_by(ProductionMaterialUse.order_id, ProductionMaterialUse.drawing_ident, ProductionMaterialUse.material_name,
                      ProductionMaterialUse.category, ProductionMaterialUse.unit))
    marks = (select(ProductionMaterialNone.order_id, ProductionMaterialNone.drawing_ident, cast(null(), String(40)),
                    cast(null(), String(16)), cast(null(), String(8)), cast(null(), Numeric(10, 1)))
             .where(ProductionMaterialNone.order_id.in_(list(sheets))))
    filled: dict[int, set[str]] = {}
    totals: dict[int, dict[tuple[str, str, str], Decimal]] = {}
    by_ident: dict[int, dict[str, dict[tuple[str, str, str], Decimal]]] = {}
    for order_id, ident, name, category, unit, qty in db.execute(uses.union_all(marks)).all():
        order_id = int(order_id)
        filled.setdefault(order_id, set()).add(ident)
        if name is not None:
            bucket = totals.setdefault(order_id, {})
            slot = (name, category, unit)
            bucket[slot] = bucket.get(slot, Decimal(0)) + Decimal(str(qty))
            if order_id in split_files:
                by_ident.setdefault(order_id, {}).setdefault(ident, {})[slot] = Decimal(str(qty))
    for order_id, idents in sheets.items():
        result[order_id]["done"] = len(set(idents) & filled.get(order_id, set()))
        result[order_id]["summary"] = card_summary(totals.get(order_id, {}))
    for order_id, files in split_files.items():
        result[order_id]["days"] = day_progress(files, split[order_id], filled.get(order_id, set()), by_ident.get(order_id, {}))
    return result


def card_summary(totals: dict[tuple[str, str, str], Decimal]) -> str:
    """많이 쓴 판재 셋(없으면 아무 종류) — ``18T MDF 6 · 15T PB 3``. 이름이 같은 줄은 단위가 달라도 따로 센다."""
    boards = {slot: qty for slot, qty in totals.items() if slot[1] == "BOARD"} or totals
    top = sorted(boards.items(), key=lambda kv: (-kv[1], kv[0][0]))[:CARD_SUMMARY_MAX]
    return " · ".join(f"{slot[0]} {fmt_qty(qty)}" for slot, qty in top)


__all__ = [
    "CATEGORIES", "MESSAGES", "MaterialRefusal", "SWITCH_ENV", "UNITS", "clean_category", "clean_model_no", "clean_models",
    "clean_name", "clean_qty", "card_summary", "clean_unit", "create_material", "day_progress", "enabled", "fmt_qty", "free_names", "list_materials",
    "material_progress_by_order", "material_view", "norm_name", "patch_material", "promote_free_name", "reorder_materials",
]
