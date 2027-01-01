"""부품 표시를 바꾸거나 묻는 일을 한 번에 저장하고, 거절과 오류를 답으로 바꾼다."""

from __future__ import annotations

from typing import Any, Callable

from flask import g, jsonify
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from foms.areas.production_base.service import floor_alarm
from foms.areas.production_base.service.part_card_crew import attach_crew
from foms.areas.production_base.service.part_mark_rules import STALE_MESSAGE
from foms.areas.production_base.service.part_mark_write import MarkRefusal
from foms.areas.production_marks.routes.answers import fail, ok
from foms.core.db import get_db
from foms.core.order_doc import RevisionError
from foms.services.error_logging import log_handled_exception


_SAVE_FAILED = "저장하지 못했어요. 잠시 뒤 다시 해 주세요."
_READ_FAILED = "확인하지 못했어요. 잠시 뒤 다시 해 주세요."


def _refused(refusal: MarkRefusal):
    data = {"code": refusal.code, **refusal.extra}
    attach_crew(data.get("mark"), getattr(g, "current_user", None))  # 한발 늦은 화면이 카드를 지금 모습으로 고친다
    body = {"success": False, "data": data, "error": refusal.message}
    return jsonify(body), refusal.status


def run_write(handler: Callable[[Any], dict[str, Any]]):
    """한 번에 저장한다. 거절되거나 오류가 나면 모두 되돌린다. 적어 둔 현장 알림은 저장된 뒤에만 보낸다."""
    db = get_db()
    try:
        data = handler(db)
        db.commit()
    except MarkRefusal as refusal:
        db.rollback()
        return _refused(refusal)
    except RevisionError as exc:  # 공정 칸이나 제작 시작을 주문에 적다가 막혔다
        db.rollback()
        return _refused(MarkRefusal(exc.status_code, exc.error_code or "SAVE_FAILED", _SAVE_FAILED))
    except IntegrityError:  # 같은 도면과 파트를 동시에 두 번 처음 표시했다. 나중 것은 낡은 화면이다
        db.rollback()
        return _refused(MarkRefusal(409, "MARK_CONFLICT", STALE_MESSAGE))
    except SQLAlchemyError:
        db.rollback()
        log_handled_exception("파트 표시 저장")
        return _refused(MarkRefusal(500, "SAVE_FAILED", _SAVE_FAILED))
    floor_alarm.flush(db)
    return ok(data)


def run_read(handler: Callable[[Any], dict[str, Any]]):
    """읽기만 하는 일. 끝나면 언제나 되돌려 아무것도 남기지 않는다."""
    db = get_db()
    try:
        data = handler(db)
    except MarkRefusal as refusal:
        return fail(refusal.status, refusal.code, refusal.message)
    except SQLAlchemyError:
        log_handled_exception("파트 표시 읽기")
        return fail(500, "READ_FAILED", _READ_FAILED)
    finally:
        db.rollback()
    return ok(data)
