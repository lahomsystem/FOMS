"""part_marks.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any

from flask import g, jsonify
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from foms.areas.production_base.service import floor_alarm
from foms.areas.production_base.service.part_card_crew import attach_crew
from foms.areas.production_base.service.part_mark_rules import STALE_MESSAGE
from foms.areas.production_base.service.part_mark_write import MarkRefusal
from foms.areas.production_marks.schemas.part_marks import _SAVE_FAILED
from foms.core.db import get_db
from foms.services.orders.revision import RevisionError


def _ok(data: dict[str, Any]):
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, 200


def _fail(refusal: MarkRefusal):
    data = {"code": refusal.code, **refusal.extra}
    attach_crew(data.get("mark"), getattr(g, "current_user", None))  # 진 경합 화면이 그 카드를 서버 모습으로(multi-holder M2)
    body = {"success": False, "data": data, "error": refusal.message}
    return jsonify(body), refusal.status


def _run(handler: Any) -> Any:
    """핸들러 하나를 한 tx 로 돌리고 응답으로 바꾼다(거절 · 동시 첫 표시 · DB 오류는 되감고 해요체 한 문장). 커밋 바로 뒤에 적어 둔
    알람을 보낸다(``floor_alarm.flush`` — 되감은 길은 그 앞에서 돌아가 닿지 않는다)."""
    db = get_db()
    try:
        data = handler(db)
        db.commit()
    except MarkRefusal as refusal:
        db.rollback()
        return _fail(refusal)
    except RevisionError as exc:  # 공정 칸 동기화 · 제작 시작의 주문 쓰기 길 — 이미 잠근 주문이라 드물다
        db.rollback()
        return _fail(MarkRefusal(exc.status_code, exc.error_code or "SAVE_FAILED", _SAVE_FAILED))
    except IntegrityError:  # 같은 장 · 파트 첫 표시가 동시에 두 번(잠금 없는 레인) — 나중 것은 낡은 화면이다
        db.rollback()
        return _fail(MarkRefusal(409, "MARK_CONFLICT", STALE_MESSAGE))
    except SQLAlchemyError:
        db.rollback()
        return _fail(MarkRefusal(500, "SAVE_FAILED", _SAVE_FAILED))
    floor_alarm.flush(db)
    return _ok(data)
