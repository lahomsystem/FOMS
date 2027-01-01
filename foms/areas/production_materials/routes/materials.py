"""자재 목록 · 통계 · 도면별 자재를 주고받는 주소."""

from __future__ import annotations

from typing import Any, Callable

from flask import request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.production_base.service import materials
from foms.areas.production_base.service.home_access import can_view_production_home
from foms.areas.production_base.service.materials import MaterialRefusal
from foms.areas.production_materials.routes.material_answers import (
    fail_answer,
    fail_answer_plain,
    ok_answer,
    signed_in_user,
    write_answer,
)
from foms.areas.production_materials.queries.materials_write import order_sheets
from foms.areas.production_materials.service.materials_stats import parse_query, stats
from foms.areas.production_materials.service.materials_write import save_sheet
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception

_READ_FAILED = "불러오지 못했어요. 잠시 뒤 다시 열어 주세요."


def _body() -> dict[str, Any]:
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise MaterialRefusal("BAD_REQUEST")
    return body


def _read(handler: Callable[[Any, Any], Any]):
    """읽기 한 번 — 스위치 · 로그인 · 보기 문. 읽기만 했으니 끝에 되감는다."""
    user = signed_in_user()
    if user is None:
        return fail_answer_plain(401, "AUTH_REQUIRED", "로그인이 필요해요.")
    if not can_view_production_home(user):
        return fail_answer(MaterialRefusal("FORBIDDEN", "생산 화면을 볼 수 있는 사람만 열 수 있어요."))
    db = get_db()
    try:
        data = handler(db, user)
    except MaterialRefusal as refusal:
        db.rollback()
        return fail_answer(refusal)
    except SQLAlchemyError:
        db.rollback()
        log_handled_exception("자재 읽기")
        return fail_answer_plain(500, "READ_FAILED", _READ_FAILED)
    db.rollback()
    return ok_answer(data)


def api_materials_list():
    """자재 목록 전부(끈 것 포함, 순서대로)."""
    return _read(lambda db, user: {"materials": materials.list_materials(db)})


def api_materials_create():
    """자재 새로 넣기 — 이름 겹침은 409 ``NAME_DUPLICATE``."""
    return write_answer(lambda db, user: {"material": materials.create_material(db, user, _body())})


def api_materials_patch(material_id: int):
    """자재 고치기 — 몸 ``updated_at`` 이 지금 값과 다르면 409 ``MATERIAL_CHANGED``(다른 사람이 먼저 고침)."""
    return write_answer(lambda db, user: {"material": materials.patch_material(db, user, material_id, _body())})


def api_materials_reorder():
    """순서 바꾸기 — 몸 ``{ids: [...]}``(앞에 올 차례). 답은 새 목록."""
    return write_answer(lambda db, user: {"materials": materials.reorder_materials(db, user, _body().get("ids"))})


def api_materials_free_names():
    """공장에서 직접 적은(목록에 없는) 자재 이름 모음 — 많이 쓴 차례."""
    return _read(lambda db, user: {"names": materials.free_names(db)})


def api_materials_stats():
    """자재 통계 — 기간 · 공장을 골라 위 숫자 칸 · 제품별 1개당 · 많이 쓴 주문 · 모델 번호별 사용량을 한 번에."""
    return _read(lambda db, user: stats(db, *parse_query(request.args)))


def api_materials_promote():
    """직접 적은 이름을 목록에 올리고 옛 기록을 이어 준다."""
    return write_answer(lambda db, user: materials.promote_free_name(db, user, _body()))


def api_order_materials(order_id: int):
    """한 주문의 도면 장 목록 + 장마다 자재 기록 · 없음 표지 · 바뀜 여부."""
    return _read(lambda db, user: order_sheets(db, user, order_id))


def api_order_materials_save(order_id: int, ident: str):
    """한 장 통째 저장 — 몸 ``{lines, none}``. 지금 확정 도면에 없는 장은 409 ``DRAWING_NOT_CURRENT``."""

    def _handle(db: Any, user: Any) -> dict[str, Any]:
        body = _body()
        return save_sheet(db, user, order_id, ident, body.get("lines"), body.get("none", False))

    return write_answer(_handle)


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "production_materials.api_materials_list": api_materials_list,
    "production_materials.api_materials_create": api_materials_create,
    "production_materials.api_materials_patch": api_materials_patch,
    "production_materials.api_materials_reorder": api_materials_reorder,
    "production_materials.api_materials_free_names": api_materials_free_names,
    "production_materials.api_materials_stats": api_materials_stats,
    "production_materials.api_materials_promote": api_materials_promote,
    "production_materials.api_order_materials": api_order_materials,
    "production_materials.api_order_materials_save": api_order_materials_save,
}
