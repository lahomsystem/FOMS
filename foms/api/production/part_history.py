"""생산 파트 바뀐 기록 목록 API — 누를 때만 부른다(설계서 2026-11-23 §4-11 B12 · §7).

``GET /api/production/part-history?order_id=N[&part=edge][&key=<도면 장 key>][&sheet_id=<시트 신원>]``

* 한 주문의 카드 표시 이벤트(``PRODUCTION_PART_MARKED`` — 작업 시작 · 같이 작업 · 기본 · 완료 · 되돌리기 · 시작 취소 · 반장의
  남의 시작 취소 · 담당 바꾸기 · PC [완료 처리])와 공정 칸
  이벤트(``PRODUCTION_STEP_CHECKED`` — 손 체크 · 카드 동기화)를 시각 순으로 돌려준다. 카드 담당 칸 · 작업 시트
  [바뀐 기록 보기]가 연다(요약 "박엣지에서 바뀜 14:20" 은 표시 줄 칸이 이미 들고 있다 — 이 API 는 전체 목록).
* 거르기: ``part`` = 그 파트(카드 이벤트의 ``part`` · 공정 칸 이벤트의 ``key``), ``key`` · ``sheet_id`` = 그 장의 카드
  이벤트만(둘 다 주면 어느 하나라도 맞는 것 — 판이 바뀌어도 같은 시트를 잇는다). 장을 거르면 공정 칸 이벤트는 뺀다. 도면이 처음 와
  '도면 없음' 카드를 옮긴 뒤 ``@order`` 줄을 미정으로 돌린 기록(``action`` · ``via`` = ``order_card``)은 늘 뺀다.
* 쿼리 ≤ 2(로그인 사용자 읽기 빼고): 이벤트 ⋈ 주문(살아 있는 ERP 주문만) 1 + 이름 스냅샷(``by_name``)이 없는 옛
  이벤트의 사용자 이름 ``id IN`` 1(새 이벤트만이면 0). 날짜 탭 · PC 쿼리 상한과 무관하다(누를 때만, N+1 없음).
* 문: 생산 첫 화면을 볼 수 있는 직원(:func:`can_view_production_home`) + 주문 읽기 범위(:func:`user_can_read_order`) —
  30초 받아 오기(``part_marks_read.py``)와 같다. 읽기라 쓰기 정책 가드 · CSRF 대상이 아니다(GET).
* 같은 Blueprint(``production_part_marks``)에 라우트만 더한다 — ``foms/api/production/__init__.py`` 가 이 모듈을 import 한다.
"""

from __future__ import annotations

from typing import Any, Optional

from flask import g, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from db import get_db
from foms.api.production.part_marks import production_part_marks_bp
from foms.services.datetime_kst import parse_datetime_utc
from foms.services.orders.order_mutation_policy import user_can_read_order
from foms.services.production.home_access import can_view_production_home
from foms.services.production.order_card_carry import ACTION_ORDER_CARD, VIA_ORDER_CARD
from foms.services.production.part_constants import BASIC_ALLOWED_PART, BASIC_ALLOWED_PARTS, PRODUCTION_PART_KEYS, basic_word
from foms.services.production.restart_card import STOP_WORD, VIA_RESTART
from foms.services.production.step_expand import UNKNOWN_FINISHER
from models import Order, OrderEvent, User

MARK_EVENT = "PRODUCTION_PART_MARKED"
STEP_EVENT = "PRODUCTION_STEP_CHECKED"
HISTORY_EVENT_TYPES: tuple[str, ...] = (MARK_EVENT, STEP_EVENT)
#: 한 번에 돌려주는 기록 수 상한(가장 최근 것부터 자른다 — 한 주문 장 × 파트 × 누름이라 보통 수십 줄).
HISTORY_CAP = 500


class _BadRequest(Exception):
    """질의 값이 틀렸을 때(상태 · 코드 · 글)."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def _fail(status: int, code: str, message: str):
    return jsonify({"success": False, "data": {"code": code}, "error": message}), status


def _parse_filters(args: Any) -> dict[str, Any]:
    """질의 → ``{order_id, part, key, sheet_id}``.

    Raises:
        _BadRequest: 주문 번호가 양의 정수가 아니거나 · 모르는 파트 · 너무 긴 key · 시트 신원.
    """
    raw = str(args.get("order_id") or "").strip()
    if not raw.isdigit() or int(raw) <= 0:
        raise _BadRequest("주문 번호가 올바르지 않아요.")
    part = str(args.get("part") or "").strip().lower() or None
    if part is not None and part not in PRODUCTION_PART_KEYS:
        raise _BadRequest("파트 값이 올바르지 않아요.")
    key = str(args.get("key") or "").strip() or None
    sheet_id = str(args.get("sheet_id") or "").strip() or None
    if (key and len(key) > 500) or (sheet_id and len(sheet_id) > 64):
        raise _BadRequest("도면 장이 올바르지 않아요.")
    return {"order_id": int(raw), "part": part, "key": key, "sheet_id": sheet_id}


def fetch_history_events(db: Any, order_id: int) -> tuple[list[OrderEvent], bool]:
    """그 주문의 카드 · 공정 칸 이벤트(시각 순) — 쿼리 1. 살아 있는 ERP 주문만(지운 주문 · 초안 밖 주문은 빈 목록).

    Returns:
        (이벤트 목록, 상한에서 잘렸는지).
    """
    rows = (
        db.query(OrderEvent)
        .join(Order, Order.id == OrderEvent.order_id)
        .filter(OrderEvent.order_id == order_id, OrderEvent.event_type.in_(HISTORY_EVENT_TYPES),
                Order.active_filter(), Order.is_erp_order.is_(True))
        .order_by(OrderEvent.created_at.desc(), OrderEvent.id.desc())
        .limit(HISTORY_CAP + 1)
        .all()
    )
    truncated = len(rows) > HISTORY_CAP
    return list(reversed(rows[:HISTORY_CAP])), truncated


def _matches(event: OrderEvent, filters: dict[str, Any]) -> bool:
    payload = event.payload if isinstance(event.payload, dict) else {}
    is_mark = event.event_type == MARK_EVENT
    if is_mark and payload.get("action") == ACTION_ORDER_CARD and payload.get("via") == VIA_ORDER_CARD:
        # 도면이 처음 와 '도면 없음' 카드를 새 도면 줄로 옮긴 뒤 @order 줄을 미정으로 돌린 기록 — 보이는 목록에서 뺀다(낱말이 없어
        # "김도면 order_card" 로 나왔다, 2026-11-28 ⓑ 검토 6). 새 도면 줄로 옮긴 기록(시작 · 완료 · 기본)은 그대로 보인다
        return False
    part = payload.get("part") if is_mark else payload.get("key")
    if filters["part"] and part != filters["part"]:
        return False
    if filters["key"] or filters["sheet_id"]:
        if not is_mark:
            return False
        hit_key = filters["key"] and payload.get("key") == filters["key"]
        hit_sheet = filters["sheet_id"] and payload.get("sheet_id") == filters["sheet_id"]
        return bool(hit_key or hit_sheet)
    return True


def _missing_names(db: Any, events: list[OrderEvent]) -> dict[int, str]:
    """이름 스냅샷이 없는 옛 이벤트의 사용자 이름 — 있을 때만 쿼리 1(``id IN``)."""
    ids = sorted({int(e.created_by_user_id) for e in events if e.created_by_user_id is not None
                  and not (isinstance(e.payload, dict) and (e.payload.get("by_name") or e.payload.get(UNKNOWN_FINISHER)))})
    if not ids:
        return {}
    return {int(uid): (name or username) for uid, name, username in
            db.query(User.id, User.name, User.username).filter(User.id.in_(ids)).all()}


def _iso(value: Any) -> Optional[str]:
    aware = parse_datetime_utc(value) if value is not None else None
    return aware.isoformat() if aware is not None else None


#: 수정 제작이 고른 도면을 미정으로 돌린 기록 줄 글(설계서 2026-11-28 흐름 셋 §2-2 · §4-3 약속 9 — 이벤트 ``action: 'rework'``).
REWORK_WORD = "수정 제작 — 미정으로"
#: 완료 취소가 고른 도면의 검수를 미정으로 돌린 기록 줄 글(사장님 2026-12-10 "골라서 취소" — 이벤트 ``action: 'uncomplete'``).
UNCOMPLETE_WORD = "완료 취소 — 미정으로"


def history_word(payload: dict[str, Any]) -> Optional[str]:
    """기록 줄에 서버가 실어 주는 낱말 — 화면은 이 글이 있으면 제 낱말 표 대신 그대로 쓴다. 없으면 None(화면 낱말 표 — 재단 글은 그대로).

    조립 '조립 없음'(``basic``) · '조립 없음 취소'(``undo`` — 기본에서 미정으로) · 수정 제작(``rework``) · 도면이 바뀌어 옛 도면 줄을 다시
    시작으로 닫음(``done`` · ``via: 'restart'`` — '작업 멈춤', 다 끝낸 것이 아니다 · 사장님 2026-12-02 답 196).
    """
    action, part = payload.get("action"), payload.get("part")
    if action == "rework":
        return REWORK_WORD
    if action == "uncomplete":
        return UNCOMPLETE_WORD
    if action == "done" and payload.get("via") == VIA_RESTART:
        return STOP_WORD
    if part == BASIC_ALLOWED_PART or part not in BASIC_ALLOWED_PARTS:
        return None
    if action == "basic":
        return basic_word(part)
    return f"{basic_word(part)} 취소" if action == "undo" and payload.get("from") == "BASIC" else None


def _stopped_names(payload: dict[str, Any]) -> str:
    """다시 시작으로 닫은 사건에서 이번에 닫힌 몫 사람(사건 앞뒤 목록 ``holders_before`` · ``holders_after`` 의 ``done`` 이 바뀐 사람 — 모두,
    "외 n" 없이 Q10). 목록이 없는 사건이면 빈 글."""
    def _who(item: Any) -> tuple[Any, Any]:
        return (item.get("uid"), item.get("name")) if isinstance(item, dict) else (None, None)
    before = {_who(m) for m in payload.get("holders_before") or [] if isinstance(m, dict) and m.get("done")}
    after = [m for m in payload.get("holders_after") or [] if isinstance(m, dict) and m.get("done") and _who(m) not in before]
    return " · ".join(dict.fromkeys(str(m.get("name") or "").strip() for m in after if str(m.get("name") or "").strip()))


def history_item(event: OrderEvent, names: dict[int, str]) -> dict[str, Any]:
    """기록 한 줄 — 화면이 "박엣지 맡음 11/23 09:10 → 김민준으로 바뀜 14:20 → 김민준 완료 15:02" 를 그린다.

    ``kind``: 카드 = take · basic · done · undo · release · takeover · join · remove · check · rework(수정 제작이 미정으로 돌림), 공정 칸 =
    ``step_on`` · ``step_off``. ``word`` = 서버가 정한 낱말(:func:`history_word` — 조립 없음 · 조립 없음 취소 · 수정 제작 · 작업 멈춤, 그 밖 None).
    작업 멈춤 줄(``via: 'restart'``)의 ``by_name`` 은 멈춘 몫 사람(:func:`_stopped_names` — 답 196).
    ``target_name`` = 바꾸기 · 시작 취소 대상, ``joined_late`` = 늦은 [작업 시작]이 같이 작업으로 넘어감(2026-11-25 multi-holder §7-1).
    ``to_name`` = 담당 바꾸기에서 받은 사람(2026-11-28 — 반장 · 관리자가 남에게 줬으면 ``by_name`` 과 다르다, 옛 이벤트는 None).
    시각은 시간대 붙은 UTC ISO(화면이 KST 로 바꾼다).
    """
    payload = event.payload if isinstance(event.payload, dict) else {}
    is_mark = event.event_type == MARK_EVENT
    # 손 처리 풀어 쓰기에서 완료한 사람을 모르면(표지) 이름 없음 — 보낸 도면팀원 이름을 쓰지 않는다(D2 검토 F · 셋째 판 3)
    if payload.get(UNKNOWN_FINISHER):
        by_name = None
    else:
        by_name = payload.get("by_name") or names.get(int(event.created_by_user_id or 0))
    if is_mark and payload.get("via") == VIA_RESTART:  # 작업 멈춤 줄 = 멈춘 몫 사람(남이 새 도면을 끝내 닫혔으면 끝낸 사람이 아니다 — 답 196)
        by_name = _stopped_names(payload) or by_name
    return {
        "at": _iso(event.created_at),
        "kind": payload.get("action") if is_mark else ("step_on" if payload.get("done") else "step_off"),
        "word": history_word(payload) if is_mark else None,
        "part": payload.get("part") if is_mark else payload.get("key"),
        "drawing_key": payload.get("key") if is_mark else None,
        "sheet_id": payload.get("sheet_id") if is_mark else None,
        "from": payload.get("from") if is_mark else None,
        "to": payload.get("to") if is_mark else None,
        "by_name": by_name or None,
        "from_name": payload.get("from_name"),
        "holder_name": payload.get("holder_name"),
        "target_name": payload.get("target_name"),
        "to_name": payload.get("to_name"),
        "joined_late": bool(payload.get("joined_late")),
        "override": bool(payload.get("override")),
        "via": payload.get("via"),
        "trigger": payload.get("trigger"),
    }


@production_part_marks_bp.route("/part-history", methods=["GET"])
def api_part_history():
    """한 주문(· 파트 · 장)의 바뀐 기록 전체 — 볼 수 없는 사람 403, 질의가 틀리면 400."""
    user = getattr(g, "current_user", None)
    if user is None:
        return _fail(401, "AUTH_REQUIRED", "로그인이 필요해요.")
    if not can_view_production_home(user) or not user_can_read_order(user, None):
        return _fail(403, "FORBIDDEN", "생산 화면을 볼 수 있는 직원만 볼 수 있어요.")
    try:
        filters = _parse_filters(request.args)
    except _BadRequest as exc:
        return _fail(400, "BAD_REQUEST", exc.message)
    db = get_db()
    try:
        events, truncated = fetch_history_events(db, filters["order_id"])
        events = [e for e in events if _matches(e, filters)]
        names = _missing_names(db, events)
    except SQLAlchemyError:
        db.rollback()
        return _fail(500, "READ_FAILED", "기록을 받아 오지 못했어요. 잠시 뒤 다시 해 주세요.")
    data = {"order_id": filters["order_id"], "items": [history_item(e, names) for e in events],
            "truncated": truncated}
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, 200
