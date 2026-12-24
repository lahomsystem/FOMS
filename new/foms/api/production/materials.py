"""생산 자재 입력 API — 자재 목록 관리 + 도면 장마다 자재 입력(설계서 2026-12-17 production-materials §3 · §4 · §9).

* ``GET  /api/production/materials`` — 자재 목록 전부(끈 것 포함). 문 = 생산 첫 화면을 볼 수 있음.
* ``POST /api/production/materials`` — 자재 새로 넣기 ``{name, category?, unit, models?, pinned?}``.
* ``PATCH /api/production/materials/<id>`` — 고치기. 몸에 읽어 온 ``updated_at`` 을 되돌려 보낸다(다르면 409 ``MATERIAL_CHANGED``).
* ``POST /api/production/materials/reorder`` — 순서 바꾸기 ``{ids: [...]}``.
* ``GET  /api/production/materials/free-names`` — 공장에서 직접 적은 이름(목록에 없는 것) 모음.
* ``GET  /api/production/materials/stats?from=YYYY-MM-DD&to=YYYY-MM-DD&factory=0|1|2`` — 자재 통계(§7, 보기만).
* ``POST /api/production/materials/promote`` — 직접 적은 이름 하나를 목록에 넣기 ``{name, unit, category?, pinned?}``.
* ``GET  /api/orders/<id>/production/materials`` — 그 주문의 도면 장 목록 + 장마다 기록.
* ``PUT  /api/orders/<id>/production/materials/<ident>`` — 한 장 통째 저장 ``{lines: [{material_id?, name?, unit?, model_no?, qty}], none: bool}``.
  ``<ident>`` 는 ``sheet:<id>`` · ``file:<key>`` 를 주소 글로 바꾼 것.

스위치(``FOMS_PRODUCTION_MATERIALS``)가 꺼져 있으면 아홉 길 모두 없는 길과 같은 404 다. 쓰기 다섯은 다른 생산 쓰기처럼 before_request 의
CSRF · 정책 가드(매니페스트 두 곳 — ``PRODUCTION_EDIT``)가 먼저 건다. 거절 꼴 ``{"success": false, "data": {"code": ...}, "error": 글}``.
이 모듈은 스위치 · 로그인 · 문 · 몸 읽기 · tx 만 맡는다. 함수 몸은 :mod:`foms.services.production.materials` · ``materials_write``.
"""

from __future__ import annotations

from typing import Any, Callable

from flask import Blueprint, abort, g, jsonify, request
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from db import get_db
from foms.services.production import materials
from foms.services.production.home_access import can_view_production_home
from foms.services.production.materials import MaterialRefusal
from foms.services.production.materials_stats import parse_query, stats
from foms.services.production.materials_write import order_sheets, save_sheet
from foms.services.production.write_access import can_write_production

production_materials_bp = Blueprint("production_materials", __name__, url_prefix="/api")

_SAVE_FAILED = "저장하지 못했어요. 잠시 뒤 다시 해 주세요."
_READ_FAILED = "불러오지 못했어요. 잠시 뒤 다시 열어 주세요."


def _ok(data: Any):
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, 200


def _fail(refusal: MaterialRefusal):
    return jsonify({"success": False, "data": {"code": refusal.code}, "error": refusal.message}), refusal.status


def _fail_plain(status: int, code: str, message: str):
    return jsonify({"success": False, "data": {"code": code}, "error": message}), status


def _user() -> Any:
    """스위치(꺼짐 = 없는 길과 같은 404) → 로그인한 사람(없으면 None)."""
    if not materials.enabled():
        abort(404)
    return getattr(g, "current_user", None)


def _body() -> dict[str, Any]:
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise MaterialRefusal("BAD_REQUEST")
    return body


def _read(handler: Callable[[Any, Any], Any]):
    """읽기 한 번 — 스위치 · 로그인 · 보기 문. 읽기만 했으니 끝에 되감는다."""
    user = _user()
    if user is None:
        return _fail_plain(401, "AUTH_REQUIRED", "로그인이 필요해요.")
    if not can_view_production_home(user):
        return _fail(MaterialRefusal("FORBIDDEN", "생산 화면을 볼 수 있는 사람만 열 수 있어요."))
    db = get_db()
    try:
        data = handler(db, user)
    except MaterialRefusal as refusal:
        db.rollback()
        return _fail(refusal)
    except SQLAlchemyError:
        db.rollback()
        return _fail_plain(500, "READ_FAILED", _READ_FAILED)
    db.rollback()
    return _ok(data)


def _write(handler: Callable[[Any, Any], Any]):
    """쓰기 한 번 — 스위치 · 로그인 · 쓰기 문(몸 읽기보다 먼저) → 한 tx(거절 · 겹침 · DB 오류는 되감는다)."""
    user = _user()
    if user is None:
        return _fail_plain(401, "AUTH_REQUIRED", "로그인이 필요해요.")
    if not can_write_production(user):
        return _fail(MaterialRefusal("FORBIDDEN"))
    db = get_db()
    try:
        data = handler(db, user)
        db.commit()
    except MaterialRefusal as refusal:
        db.rollback()
        return _fail(refusal)
    except IntegrityError:  # 같은 이름이 동시에 두 번(잠금 없는 레인) — 나중 것이 졌다
        db.rollback()
        return _fail(MaterialRefusal("NAME_DUPLICATE"))
    except SQLAlchemyError:
        db.rollback()
        return _fail_plain(500, "SAVE_FAILED", _SAVE_FAILED)
    return _ok(data)


@production_materials_bp.route("/production/materials", methods=["GET"])
def api_materials_list():
    """자재 목록 전부(끈 것 포함, 순서대로)."""
    return _read(lambda db, user: {"materials": materials.list_materials(db)})


@production_materials_bp.route("/production/materials", methods=["POST"])
def api_materials_create():
    """자재 새로 넣기 — 이름 겹침은 409 ``NAME_DUPLICATE``."""
    return _write(lambda db, user: {"material": materials.create_material(db, user, _body())})


@production_materials_bp.route("/production/materials/<int:material_id>", methods=["PATCH"])
def api_materials_patch(material_id: int):
    """자재 고치기 — 몸 ``updated_at`` 이 지금 값과 다르면 409 ``MATERIAL_CHANGED``(다른 사람이 먼저 고침)."""
    return _write(lambda db, user: {"material": materials.patch_material(db, user, material_id, _body())})


@production_materials_bp.route("/production/materials/reorder", methods=["POST"])
def api_materials_reorder():
    """순서 바꾸기 — 몸 ``{ids: [...]}``(앞에 올 차례). 답은 새 목록."""
    return _write(lambda db, user: {"materials": materials.reorder_materials(db, user, _body().get("ids"))})


@production_materials_bp.route("/production/materials/free-names", methods=["GET"])
def api_materials_free_names():
    """공장에서 직접 적은(목록에 없는) 자재 이름 모음 — 많이 쓴 차례."""
    return _read(lambda db, user: {"names": materials.free_names(db)})


@production_materials_bp.route("/production/materials/stats", methods=["GET"])
def api_materials_stats():
    """자재 통계(§7) — 기간 · 공장을 골라 위 숫자 칸 · 제품별 1개당 · 많이 쓴 주문 · 모델 번호별 사용량을 한 번에."""
    return _read(lambda db, user: stats(db, *parse_query(request.args)))


@production_materials_bp.route("/production/materials/promote", methods=["POST"])
def api_materials_promote():
    """직접 적은 이름을 목록에 올리고 옛 기록을 이어 준다."""
    return _write(lambda db, user: materials.promote_free_name(db, user, _body()))


@production_materials_bp.route("/orders/<int:order_id>/production/materials", methods=["GET"])
def api_order_materials(order_id: int):
    """한 주문의 도면 장 목록 + 장마다 자재 기록 · 없음 표지 · 바뀜 여부."""
    return _read(lambda db, user: order_sheets(db, user, order_id))


@production_materials_bp.route("/orders/<int:order_id>/production/materials/<path:ident>", methods=["PUT"])
def api_order_materials_save(order_id: int, ident: str):
    """한 장 통째 저장 — 몸 ``{lines, none}``. 지금 확정 도면에 없는 장은 409 ``DRAWING_NOT_CURRENT``."""

    def _handle(db: Any, user: Any) -> dict[str, Any]:
        body = _body()
        return save_sheet(db, user, order_id, ident, body.get("lines"), body.get("none", False))

    return _write(_handle)
