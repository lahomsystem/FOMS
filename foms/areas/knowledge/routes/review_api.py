"""제안함 · 다시 확인 · 판 되돌리기 주소."""

from __future__ import annotations

import logging
from typing import Any, Callable, Mapping, Optional

from flask import g, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.knowledge.service.inbox import actions
from foms.areas.knowledge.service.inbox.action_runner import perform
from foms.areas.knowledge.service.inbox.inbox import inbox, inbox_counts
from foms.areas.knowledge.service.inbox.learned import learned_list
from foms.areas.knowledge.service.inbox.recheck import recheck_counts, recheck_list
from foms.areas.knowledge.service.items.access import screen_viewer
from foms.areas.knowledge.service.items.errors import (
    BrainConfirmError,
    BrainConflictError,
    BrainDocSyncError,
    BrainError,
    BrainGroupError,
    BrainPermissionError,
    BrainRejectedError,
    BrainRetiredError,
    BrainRollbackBlockedError,
    BrainShapeError,
)
from foms.areas.knowledge.service.items.metrics import decision_metrics
from foms.areas.knowledge.service.items.schemas import spec_table
from foms.areas.knowledge.service.items.scope import Viewer
from foms.areas.knowledge.service.links.link_life import with_links
from foms.core.db import get_db
from foms.services.datetime_kst import get_today_kst, now_utc_naive

logger = logging.getLogger(__name__)
NOT_FOUND = actions.FAILURES["BRAIN_FORBIDDEN"]


def _reply(status: int, data: Any, error: Optional[str]) -> tuple[Any, int]:
    """응답 — 사람마다 보이는 것이 달라 캐시하지 않는다."""
    response = jsonify({"success": error is None, "data": data, "error": error})
    response.headers["Cache-Control"] = "private, no-store"
    return response, status


def _viewer() -> tuple[Optional[Viewer], Optional[tuple[Any, int]]]:
    """로그인 안 함 401 · 열 수 없는 사람 404 · 열 수 있으면 (Viewer, None)."""
    user = getattr(g, "current_user", None)
    if user is None:
        return None, _reply(401, None, "로그인이 필요합니다.")
    viewer = screen_viewer(user)
    if viewer is None:
        return None, _reply(404, None, NOT_FOUND)
    return viewer, None


def _body() -> dict[str, Any]:
    """JSON 본문(객체 아니면 빈 dict)."""
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else {}


def _error_reply(exc: BrainError) -> tuple[Any, int]:
    """서비스 오류 → 액션 목록의 말 · 코드(볼 수 없음 · 권한 없음은 없는 것과 같은 404)."""
    if isinstance(exc, BrainPermissionError):
        return _reply(404, None, NOT_FOUND)
    data: dict[str, Any] = {"code": exc.code if exc.code in actions.FAILURES else "BRAIN_ERROR"}
    status = 409
    if isinstance(exc, BrainConflictError):
        data["current_version"] = exc.current_version
    elif isinstance(exc, BrainConfirmError):
        data["field"], status = exc.field, 400
    elif isinstance(exc, BrainRejectedError):
        data["reject_code"] = exc.reject_code
    elif isinstance(exc, BrainRollbackBlockedError):
        data["count"] = exc.count
    elif isinstance(exc, BrainDocSyncError):
        data["brand"], data["reason"] = exc.brand, exc.reason
    elif isinstance(exc, BrainShapeError):
        data["problems"], status = list(exc.problems), 400
    elif isinstance(exc, BrainGroupError):
        status = 422
    elif isinstance(exc, BrainRetiredError):
        data["merged_into"] = exc.merged_into
        return _reply(status, data, exc.screen_message)
    return _reply(status, data, actions.message(data["code"]))


def _act(choose: Callable[[], Any], body: Mapping[str, Any], allowed: tuple[str, ...]) -> tuple[Any, int]:
    """권한 확인 → 액션 하나(이 경로가 받는 액션만) → 커밋. 서비스 오류 · DB 오류면 되돌린다."""
    _seen, denied = _viewer()
    if denied:
        return denied
    db = get_db()
    try:
        chosen = choose()
        if chosen not in allowed:
            raise BrainShapeError([f"action: {' / '.join(allowed)} 가운데 하나여야 한다"])
        _action, data = perform(db, chosen, actor=g.current_user, body=body)
        db.commit()
    except BrainError as exc:
        db.rollback()
        return _error_reply(exc)
    except SQLAlchemyError:
        db.rollback()
        logger.warning("[회사 지식 쓰기] DB 오류 endpoint=%s", request.endpoint)
        return _reply(500, None, "저장하지 못했습니다. 잠시 후 다시 시도해 주세요.")
    return _reply(200, data, None)


def _read(build: Callable[[Any, Viewer], Any]) -> tuple[Any, int]:
    """권한 확인 → 읽기 → 읽기 트랜잭션 닫기."""
    viewer, denied = _viewer()
    if denied:
        return denied
    db = get_db()
    try:
        data = build(db, viewer)
    finally:
        db.rollback()
    return _reply(200, data, None) if data is not None else _reply(404, None, NOT_FOUND)


def routed(endpoint: str) -> tuple[str, ...]:
    """그 경로가 받는 액션 이름(액션 목록의 ``endpoint`` 가 정본)."""
    return tuple(a.name for a in actions.ACTIONS.values() if a.endpoint == endpoint)


# ── 읽기 ─────────────────────────────────────────────────────────────────
def brain_inbox() -> tuple[Any, int]:
    """제안함(화면 4)."""
    return _read(lambda db, viewer: inbox(db, viewer, now=now_utc_naive()))


def brain_inbox_count() -> tuple[Any, int]:
    """알림 수 — 제안함 수 · 다시 확인 묶음 한 줄(폰 알림은 나중에 이 수를 쓴다)."""
    return _read(lambda db, viewer: {"inbox": inbox_counts(db, viewer, now_utc_naive()),
                                     "recheck": recheck_counts(db, viewer, today=get_today_kst())})


def brain_recheck() -> tuple[Any, int]:
    """다시 확인 목록(화면 5) — 사장님에게는 다시 볼 연결 줄 · 수(``links`` · ``counts.links`` — 연결 수명 설계 글 단계 2)도."""
    return _read(lambda db, viewer: with_links(db, viewer, recheck_list(db, viewer, today=get_today_kst()),
                                               today=get_today_kst()))


def brain_actions() -> tuple[Any, int]:
    """액션 · 도구 · 속성 틀 표(코드 상수 — DB 를 읽지 않는다). 사장님만 하는 액션은 ADMIN 에게만."""
    return _read(lambda _db, viewer: {"actions": [a for a in actions.specs(ui_only=False)
                                                  if viewer.is_admin or not a["admin_only"]],
                                      "tools": actions.tool_specs(), "schemas": spec_table()})


def brain_metrics() -> tuple[Any, int]:
    """결정 숫자 — ADMIN 만(그 밖 404)."""
    days = request.args.get("days", type=int) or 30
    return _read(lambda db, viewer: decision_metrics(db, now=now_utc_naive(), days=days) if viewer.is_admin else None)


def brain_learned() -> tuple[Any, int]:
    """AI 가 배워 바로 넣은 지식 목록 — ADMIN 만(그 밖 404)."""
    return _read(lambda db, viewer: learned_list(db, viewer))


# ── 쓰기(이름 있는 액션) ─────────────────────────────────────────────────
def brain_propose() -> tuple[Any, int]:
    """고칠 말 · 은퇴 · 지우기 · 항목 되돌리기 제안(사람 제안 — 제안함으로)."""
    body = _body()
    return _act(lambda: body.get("action"), body, routed("brain_review_api.brain_propose"))


def brain_apply(change_id: int) -> tuple[Any, int]:
    """넣기 · 고쳐 넣기(권한 · 보기 범위 · 기준 판 · 등급 B 확인 · 속성 틀을 다시 본다)."""
    body = {**_body(), "change_id": change_id}
    return _act(lambda: "edit_apply" if body.get("edits") else "apply", body, routed("brain_review_api.brain_apply"))


def brain_reject(change_id: int) -> tuple[Any, int]:
    """거절(까닭 칩)."""
    return _act(lambda: "reject", {**_body(), "change_id": change_id}, routed("brain_review_api.brain_reject"))


def brain_unsure(change_id: int) -> tuple[Any, int]:
    """모르겠음(카드는 열어 둔 채 맨 뒤로 — 권한 · 보기 범위는 거절과 같다)."""
    return _act(lambda: "unsure", {**_body(), "change_id": change_id}, routed("brain_review_api.brain_unsure"))


def brain_reopen(change_id: int) -> tuple[Any, int]:
    """방금 정한 것 되돌리기(내가 거절한 제안을 다시 연다 · 같이 넣은 지식 고침은 앞 글로)."""
    return _act(lambda: "reopen", {**_body(), "change_id": change_id}, routed("brain_review_api.brain_reopen"))


def brain_group() -> tuple[Any, int]:
    """묶음 결정 — 서버가 다시 센 묶음 안의 카드를 한 번에 승인하고 틀린 줄만 거절(권한은 한 장씩 승인과 같다)."""
    return _act(lambda: "group_decide", _body(), routed("brain_review_api.brain_group"))


def brain_group_undo() -> tuple[Any, int]:
    """묶음 승인 되돌리기 — 그 묶음으로 승인한 줄의 연결을 빼고 제안을 다시 연다(승인한 사람이나 사장님만, 하루 안)."""
    return _act(lambda: "group_undo", _body(), routed("brain_review_api.brain_group_undo"))


def brain_bulk_apply() -> tuple[Any, int]:
    """등급 A 만 한꺼번에 넣기."""
    return _act(lambda: "bulk_apply", _body(), routed("brain_review_api.brain_bulk_apply"))


def brain_recheck_confirm() -> tuple[Any, int]:
    """'아직 맞음' 한 번 — 확인 날만 바꾸는 제안 → 반영 동작."""
    return _act(lambda: "recheck", _body(), routed("brain_review_api.brain_recheck_confirm"))


def brain_recheck_link() -> tuple[Any, int]:
    """연결 다시 보기 한 줄 — 그대로 두기(새 연결 판) · 닫기. 사장님만(서비스가 본다 — 그 밖 404)."""
    return _act(lambda: "recheck_link", _body(), routed("brain_review_api.brain_recheck_link"))


def brain_release_rollback(number: int) -> tuple[Any, int]:
    """판 · 층 되돌리기(ADMIN 만 — 같은 판 번호를 한 번 더 받아 확인)."""
    return _act(lambda: "release_rollback", {**_body(), "number": number},
                routed("brain_review_api.brain_release_rollback"))


def brain_learned_seen(change_id: int) -> tuple[Any, int]:
    """AI 가 배운 것 '맞아요'(ADMIN 만 — 지식은 그대로, 봤다는 것만 남긴다)."""
    return _act(lambda: "learned_seen", {"change_id": change_id}, routed("brain_review_api.brain_learned_seen"))


def brain_learned_fix(change_id: int) -> tuple[Any, int]:
    """AI 가 배운 것 고치기(ADMIN 만 — 이름 · 글을 고쳐 곧바로 넣는다)."""
    return _act(lambda: "learned_fix", {"after": _body().get("after"), "change_id": change_id},
                routed("brain_review_api.brain_learned_fix"))


def brain_learned_undo(change_id: int) -> tuple[Any, int]:
    """AI 가 배운 것 지우기(ADMIN 만 — 새 지식은 지우고 고친 것은 앞 글로 되돌린다)."""
    return _act(lambda: "learned_undo", {"change_id": change_id}, routed("brain_review_api.brain_learned_undo"))


def brain_answer(change_id: int) -> tuple[Any, int]:
    """③ 질문 카드 답 한 번에 저장(사장님만 — 고침 제안 · 반영 · 카드 닫기 · 사장님 글 남기기를 한 트랜잭션에서, 막히면 모두
    되돌린다. 금액 알림이면 아무것도 쓰지 않고 ``saved`` 거짓 + 알림 한 줄)."""
    return _act(lambda: "answer_question", {**_body(), "change_id": change_id}, routed("brain_review_api.brain_answer"))


def brain_pick(change_id: int) -> tuple[Any, int]:
    """⑥ 규칙 잇기 · 다시 보기 카드 고르기(사장님만 — 이것 · 다른 곳 · 둘 다 · 맞아요 · 빼기를 한 저장점에서, 막히면 모두 되돌린다)."""
    return _act(lambda: "link_pick", {**_body(), "change_id": change_id}, routed("brain_review_api.brain_pick"))


def brain_merge_undo(change_id: int) -> tuple[Any, int]:
    """합치기 되돌리기(사장님만 — 은퇴한 지식 · 연결 · 남길 지식을 한 묶음으로 앞 모습으로)."""
    return _act(lambda: "merge_undo", {"change_id": change_id}, routed("brain_review_api.brain_merge_undo"))


def brain_bundle_undo(change_id: int) -> tuple[Any, int]:
    """묶음 · 결정 기록 카드 되돌리기(사장님만 — 만든 항목 지우기 한 번, 그 연결도 함께 닫힌다)."""
    return _act(lambda: "bundle_undo", {"change_id": change_id}, routed("brain_review_api.brain_bundle_undo"))


#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "brain_review_api.brain_inbox": brain_inbox,
    "brain_review_api.brain_inbox_count": brain_inbox_count,
    "brain_review_api.brain_recheck": brain_recheck,
    "brain_review_api.brain_actions": brain_actions,
    "brain_review_api.brain_metrics": brain_metrics,
    "brain_review_api.brain_learned": brain_learned,
    "brain_review_api.brain_propose": brain_propose,
    "brain_review_api.brain_apply": brain_apply,
    "brain_review_api.brain_reject": brain_reject,
    "brain_review_api.brain_unsure": brain_unsure,
    "brain_review_api.brain_reopen": brain_reopen,
    "brain_review_api.brain_group": brain_group,
    "brain_review_api.brain_group_undo": brain_group_undo,
    "brain_review_api.brain_bulk_apply": brain_bulk_apply,
    "brain_review_api.brain_recheck_confirm": brain_recheck_confirm,
    "brain_review_api.brain_recheck_link": brain_recheck_link,
    "brain_review_api.brain_release_rollback": brain_release_rollback,
    "brain_review_api.brain_learned_seen": brain_learned_seen,
    "brain_review_api.brain_learned_fix": brain_learned_fix,
    "brain_review_api.brain_learned_undo": brain_learned_undo,
    "brain_review_api.brain_answer": brain_answer,
    "brain_review_api.brain_pick": brain_pick,
    "brain_review_api.brain_merge_undo": brain_merge_undo,
    "brain_review_api.brain_bundle_undo": brain_bundle_undo,
}
