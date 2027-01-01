"""단계를 건너뛰어 바꾼다."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Callable, List, Mapping, Optional, Union

from sqlalchemy.orm import Session

from foms.areas.order_rules.service.draft_guard import draft_not_promoted_body, is_unpromoted_draft
from foms.areas.order_rules.service.items_construction_gate import (
    ItemsConstructionOpen,
    items_gate_blocks,
    items_open_bulk_body,
    items_open_response,
    order_stage,
)
from foms.areas.order_rules.service.logistics_overlay import close_logistics_before_main
from foms.areas.order_rules.service.mutation import (
    MAX_RESOURCES,
    MutationResult,
    RevisionError,
    execute_order_mutation,
)
from foms.areas.order_rules.service.stage_moves import AS_OVERLAY_BLOCK_MESSAGE, OVERRIDE_ALLOWED_ROLES
from foms.areas.order_rules.service.stage_override import apply_stage_override
from foms.areas.order_stage.queries.override import audit_stage_override_status
from foms.areas.order_stage.service.admin_override import (
    Answer,
    admin_override_error,
    log_admin_override_denied,
    resolve_admin_override,
)
from foms.areas.order_stage.service.admin_override_reply import (
    extended_bulk_response,
    extended_single_response,
    parse_if_match,
)
from foms.areas.order_stage.service.override_targets import (
    BAD_TARGET_MESSAGE,
    KIND_MAIN,
    classify_override_target,
    split_override_targets,
)
from foms.core.auth import log_access
from foms.services.error_logging import words_for_screen
from foms.services.order_hold.ask import all_held_body, set_aside
from foms.services.orders.drawing_fix_marks import release_on_stage_exit
from models import Order, User

#: 같은 요청이 두 번 왔는지 가릴 때 쓰는 이름. 권한과는 상관없고, 권한은 아래에서 역할로 본다.
STAGE_OVERRIDE_POLICY_ID = "STAGE_OVERRIDE"
NOT_CHANGED = "단계를 바꾸지 못했습니다. 잠시 뒤 다시 해 주세요."

#: ``(본문, 상태 번호)``. 머리글을 함께 보내는 성공 답에는 셋째 칸이 붙는다.
Reply = Union[Answer, tuple[dict[str, Any], int, dict[str, str]]]


@dataclass(frozen=True)
class _Ask:
    """들어온 사람과 본문을 확인한 강제 변경 요청. 단건과 일괄이 함께 쓴다."""

    user: User
    data: Mapping[str, Any]
    to_stage: str
    reason: str
    override: Any

    @property
    def user_name(self) -> str:
        """기록에 남길 이름."""
        return str(getattr(self.user, "name", "") or "")

    @property
    def close_items(self) -> bool:
        """남은 제품도 시공 끝으로 찍고 넘길지 — 화면이 확인을 받고 다시 보낼 때만 켠다."""
        return self.data.get("close_remaining_items") is True


@dataclass(frozen=True)
class _BulkPick:
    """일괄 요청의 주문을 옮길 것과 까닭별로 뺀 것으로 나눈 결과."""

    change: list[Order]
    skipped_same: list[int]
    skipped_as: list[dict[str, Any]]
    skipped_draft: list[int]
    not_found: list[int]
    blocked_hold: list[dict[str, Any]]


def stage_override_response(
    db: Any, order_id: int, *, user_id: Any, read_payload: Callable[[], Any], if_match: Optional[str]
) -> Reply:
    """주문 하나의 단계를 강제로 바꾸고 답을 만든다(커밋 포함).

    Args:
        read_payload: 요청 본문을 읽는 함수. 권한을 본 뒤에 부른다.
        if_match: ``If-Match`` 머리글 원문.
    """
    ask, refused = _checked_ask(
        db, user_id, read_payload, order_id=order_id, route="orders.stage_override"
    )
    if refused is not None:
        return refused
    # 판 번호는 안 보내도 된다. 보냈는데 읽을 수 없으면 넘기지 않고 400.
    expected_version, readable = parse_if_match(if_match)
    if not readable:
        return _json_error("If-Match 형식이 올바르지 않습니다.", 400)
    order, refused = _movable_order(db, order_id)
    if refused is not None:
        return refused

    # AS · 삭제 · 완료는 저장까지 맡는 서비스가 따로 있어 그쪽으로 보낸다.
    to_code, kind = classify_override_target(ask.to_stage)
    if kind is None:
        return _json_error(BAD_TARGET_MESSAGE, 400)
    if kind != KIND_MAIN or to_code == "COMPLETED":
        return extended_single_response(
            db, order, kind=kind, to_code=to_code, override=ask.override,
            expected_version=expected_version, data=ask.data, user=ask.user, user_id=user_id,
            audit_sink=log_access,
        )
    outcome, results, refused = _execute_override(
        db, ask, user_id=user_id, order_ids=[order_id], scope_key=f"{STAGE_OVERRIDE_POLICY_ID}:{order_id}",
        expected_versions={order_id: expected_version} if expected_version is not None else None,
    )
    if refused is not None:
        return refused
    return _single_override_success(outcome, results[0], user_id)


def _json_error(message: str, status: int) -> Answer:
    """표준 실패 답을 만든다."""
    return {"success": False, "error": message}, status


def _checked_ask(
    db: Any, user_id: Any, read_payload: Callable[[], Any], *, order_id: Optional[int], route: str
) -> tuple[Optional[_Ask], Optional[Answer]]:
    """사람 · 본문 · 뚫기 권한을 차례로 본다. ``(요청, 거절 답)`` 가운데 한쪽은 항상 None 이다.

    권한 판정은 업무 검사보다 먼저 — 관리자가 아닌 사람이 정확한 거절(403)을 받는다.
    """
    user, refused = _override_user(db, user_id)
    if refused is not None:
        return None, refused
    data = read_payload() or {}
    to_stage, reason, refused = _parse_override_payload(data)
    if refused is not None:
        return None, refused
    refused = admin_override_error(user, data)
    if refused is not None:
        log_admin_override_denied(
            db, order_id=order_id, gate=refused[0].get("code", ""), route=route, user=user
        )
        return None, refused
    return _Ask(user, data, to_stage, reason, resolve_admin_override(user, data)), None


def _override_user(db: Any, user_id: Any) -> tuple[Optional[User], Optional[Answer]]:
    """ADMIN/MANAGER 인지 확인한다. ``(사람, 거절 답)`` 가운데 한쪽은 항상 None 이다."""
    user = db.query(User).filter(User.id == user_id).first() if user_id else None
    if not user:
        return None, _json_error("로그인이 필요합니다.", 401)
    role = str(getattr(user, "role", "") or "").strip().upper()
    if role not in OVERRIDE_ALLOWED_ROLES:
        return None, _json_error("단계 강제 변경은 ADMIN/MANAGER만 가능합니다.", 403)
    return user, None


def _parse_override_payload(data: Mapping[str, Any]) -> tuple[str, str, Optional[Answer]]:
    """confirm/to_stage/reason 을 읽는다. 실패하면 셋째가 거절 답이다."""
    if data.get("confirm") is not True:
        return "", "", _json_error("confirm: true 가 필요합니다.", 400)
    return str(data.get("to_stage") or ""), str(data.get("reason") or ""), None


def _is_trashed(order: Order) -> bool:
    """지운 주문인지. 강제 변경으로도 되살아나면 안 된다(휴지통에서 조용히 사라진다)."""
    return order.deleted_at is not None or str(order.status or "") == "DELETED"


def _movable_order(db: Any, order_id: int) -> tuple[Optional[Order], Optional[Answer]]:
    """단계를 바꿀 수 있는 주문을 찾는다. ``(주문, 거절 답)`` 가운데 한쪽은 항상 None 이다."""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order or _is_trashed(order):
        return None, _json_error("주문을 찾을 수 없습니다.", 404)
    if is_unpromoted_draft(order):
        # 저장 전 초안은 관리자가 뚫어도 바꾸지 못한다. 저장이 먼저다.
        return None, (draft_not_promoted_body(order_id), 409)
    return order, None


def _parse_bulk_ids(raw: Any) -> list[int]:
    """받은 주문 번호를 양수만 남기고 겹치지 않게 추린다."""
    if not isinstance(raw, list):
        return []
    out: list[int] = []
    seen: set[int] = set()
    for item in raw:
        try:
            oid = int(item)
        except (TypeError, ValueError):
            continue
        if oid <= 0 or oid in seen:
            continue
        seen.add(oid)
        out.append(oid)
    return out


def _apply_locked_overrides(
    sess: Session,
    orders: List[Order],
    *,
    to_stage: str,
    reason: str,
    user_id: int,
    captured: dict[str, Any],
    close_items: bool = False,
    user_name: str = "",
) -> Mapping[int, List[str]]:
    """잠근 주문마다 단계를 바꾸고 비울 캐시 이름을 돌려준다(한 건이라도 막히면 전체 되감기)."""
    families: dict[int, list[str]] = {}
    results: list[dict[str, Any]] = []
    for order in orders:
        # 물류 표시를 먼저 정식 전환으로 닫는다 — 남기면 다음 계산에서 '설치예정'이 되살아난다.
        close_logistics_before_main(sess, order, to_stage, actor_id=user_id)
        payload = apply_stage_override(
            order=order, to_stage=to_stage, reason=reason, user_id=user_id, db=sess,
            close_remaining_items=close_items, user_name=user_name,
        )
        release_on_stage_exit(
            sess, order.id, order.structured_data, from_stage=payload.get("from"),
            to_stage=payload.get("to"), user_id=user_id, by_name=user_name or None,
        )
        # status 는 커밋 뒤에 읽으면 행을 다시 불러오니 여기서 적어 둔다.
        results.append({"order_id": int(order.id), "order": order, "status": order.status, **payload})
        families[int(order.id)] = [f"ORDER_DETAIL:{order.id}", "ORDERS_INDEX"]
    captured["results"] = results
    return families


def _execute_override(
    db: Any,
    ask: _Ask,
    *,
    user_id: Any,
    order_ids: list[int],
    scope_key: str,
    expected_versions: Optional[Mapping[int, int]] = None,
    bulk: bool = False,
) -> tuple[Optional[MutationResult], list[dict[str, Any]], Optional[Answer]]:
    """주문을 잠그고 단계를 바꾼 뒤 커밋한다. 막히면 되감고 셋째에 거절 답을 준다."""
    captured: dict[str, Any] = {"results": []}
    try:
        outcome = execute_order_mutation(
            db,
            actor_user_id=user_id,
            policy_id=STAGE_OVERRIDE_POLICY_ID,
            order_ids=order_ids,
            expected_versions=expected_versions,
            scope_hash=hashlib.sha256(scope_key.encode("utf-8")).hexdigest(),
            request_hash=hashlib.sha256(
                json.dumps(ask.data, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
            ).hexdigest(),
            mutation=lambda sess, orders: _apply_locked_overrides(
                sess, orders, to_stage=ask.to_stage, reason=ask.reason, user_id=user_id,
                captured=captured, close_items=ask.close_items, user_name=ask.user_name,
            ),
        )
        audit_stage_override_status(captured["results"], user_id)
        db.commit()
    except ItemsConstructionOpen as exc:
        db.rollback()
        return None, [], items_open_response(exc, bulk=bulk)
    except ValueError as exc:
        # 단계나 사유가 맞지 않거나 같은 단계다.
        db.rollback()
        return None, [], _json_error(words_for_screen(exc, NOT_CHANGED, "stage_override"), 400)
    except RevisionError as rev:
        # 그사이 남이 바꿨으면 409, 주문이 없으면 404.
        db.rollback()
        return None, [], ({"success": False, "error": str(rev), "code": rev.error_code}, rev.status_code)
    return outcome, captured["results"], None


def _single_override_success(outcome: MutationResult, moved: dict[str, Any], user_id: Any) -> Reply:
    """단건 강제 변경을 접근 기록에 남기고 성공 답을 만든다."""
    order_id = moved["order_id"]
    resources = outcome.body.get("resources") or [{}]
    # 열린 AS 는 단계만 옮기고 order.status 의 AS 표시를 그대로 둔다(잘못 접수한 AS 는 [AS 접수 취소]로 지운다).
    # 사용자가 "AS 표시가 지워졌다"고 여기지 않게 그 사실을 문장 · 응답으로 남긴다.
    overlay_kept = str(moved.get("as_overlay_kept") or "").strip()
    log_access(
        f"주문 #{order_id} 단계 강제 변경({moved['mode']}): "
        f"{moved['from']} → {moved['to']} ({moved['reason']})"
        + (f" · AS 표시 유지({overlay_kept})" if overlay_kept else ""),
        user_id,
    )
    data = {
        "order_id": order_id,
        "from": moved["from"],
        "to": moved["to"],
        "mode": moved["mode"],
        "reason": moved["reason"],
        "status": moved["status"],
        "mutation_version": resources[0].get("resulting_version"),
        "mutation_receipt": outcome.read_receipt_id,
        "as_overlay_kept": overlay_kept or None,
    }
    return {"success": True, "data": data}, 200, dict(outcome.headers)


def _bulk_override_success(
    outcome: MutationResult, results: list[dict[str, Any]], pick: _BulkPick, reason: str, user_id: int
) -> Reply:
    """일괄 강제 변경을 접근 기록에 남기고 성공 답을 만든다."""
    to_code = results[0]["to"] if results else ""
    skipped_as = pick.skipped_as
    log_access(
        f"주문 {len(results)}건 단계 강제 변경: → {to_code} ({str(reason or '').strip()})"
        + (f" · AS 상태 {len(skipped_as)}건 제외" if skipped_as else ""),
        user_id,
    )
    body: dict[str, Any] = {
        "updated": len(results),
        "to": to_code,
        "reason": str(reason or "").strip(),
        # 주문 행과 상태는 안에서만 쓰는 칸이라 답에 싣지 않는다.
        "results": [{k: v for k, v in item.items() if k not in ("order", "status")} for item in results],
        "skipped_same": pick.skipped_same,
        "skipped_as": skipped_as,
        "skipped_draft": pick.skipped_draft,
        "not_found": pick.not_found,
        "mutation_receipt": outcome.read_receipt_id,
    }
    if skipped_as:
        body["warning"] = AS_OVERLAY_BLOCK_MESSAGE
    if pick.blocked_hold:
        body["blocked_hold"] = pick.blocked_hold
    return {"success": True, "data": body}, 200, dict(outcome.headers)


def _pick_bulk_orders(
    db: Any, order_ids: list[int], to_code: str, kind: str, user: User, *, include_as: bool
) -> _BulkPick:
    """요청한 주문을 찾아 옮길 것과 뺄 것으로 나눈다."""
    found = db.query(Order).filter(Order.id.in_(order_ids)).all()  # perf-ok: request bulk id batch
    found_map = {int(order.id): order for order in found if not _is_trashed(order)}
    # 저장 전 초안은 빼고 번호만 알린다. 그것 때문에 나머지까지 막지는 않는다.
    skipped_draft = [
        oid for oid in order_ids if oid in found_map and is_unpromoted_draft(found_map[oid])
    ]
    ordered = [found_map[oid] for oid in order_ids if oid in found_map and oid not in skipped_draft]
    change, skipped_same, skipped_as = split_override_targets(ordered, to_code, kind, include_as=include_as)
    change, blocked_hold = set_aside(change, to_code, user)
    return _BulkPick(
        change=change, skipped_same=skipped_same, skipped_as=skipped_as, skipped_draft=skipped_draft,
        not_found=[oid for oid in order_ids if oid not in found_map], blocked_hold=blocked_hold,
    )


def _refuse_empty_pick(pick: _BulkPick) -> Answer:
    """옮길 주문이 하나도 없을 때 가장 알맞은 까닭으로 거절한다."""
    if pick.blocked_hold:
        return all_held_body(pick.blocked_hold), 409
    if pick.skipped_as:
        return _json_error(AS_OVERLAY_BLOCK_MESSAGE, 400)
    if pick.skipped_same and not pick.not_found:
        return _json_error("현재와 동일한 단계로는 변경할 수 없습니다.", 400)
    if pick.skipped_draft:
        return draft_not_promoted_body(pick.skipped_draft[0]), 409
    return _json_error("주문을 찾을 수 없습니다.", 404)


def _refuse_pick(pick: _BulkPick, to_code: str, close_items: bool) -> Optional[Answer]:
    """옮길 주문이 없거나 시공이 남은 제품이 있으면 거절한다.

    묶음 전체를 먼저 훑어 막힌 주문을 **모두** 알린다 — 화면이 그 목록을 보여 주고 동의를 받아야 다시 보낸다.
    첫 건만 알리면 나머지는 모르는 채로 찍힌다.
    """
    if not pick.change:
        return _refuse_empty_pick(pick)
    if close_items:
        return None
    blocked = [o for o in pick.change if items_gate_blocks(o.structured_data, to_code, current=order_stage(o))]
    return (items_open_bulk_body(blocked), 409) if blocked else None


def _refuse_ids(order_ids: list[int]) -> Optional[Answer]:
    """주문 번호가 없거나 너무 많으면 거절한다."""
    if not order_ids:
        return _json_error("order_ids(배열)가 필요합니다.", 400)
    if len(order_ids) > MAX_RESOURCES:
        return _json_error(f"한 번에 {MAX_RESOURCES}건까지 변경할 수 있습니다.", 400)
    return None


def _execute_bulk_override(db: Any, ask: _Ask, pick: _BulkPick, user_id: int) -> Reply:
    """고른 주문을 한꺼번에 본공정 단계로 옮기고 답을 만든다."""
    change_ids = [int(order.id) for order in pick.change]
    outcome, results, refused = _execute_override(
        db, ask, user_id=user_id, order_ids=change_ids, bulk=True,
        scope_key=f"{STAGE_OVERRIDE_POLICY_ID}:bulk:{','.join(str(i) for i in sorted(change_ids))}",
    )
    if refused is not None:
        return refused
    return _bulk_override_success(outcome, results, pick, ask.reason, user_id)


def bulk_stage_override_response(db: Any, *, user_id: Any, read_payload: Callable[[], Any]) -> Reply:
    """고른 주문 여러 건의 단계를 강제로 바꾸고 답을 만든다(커밋 포함).

    Args:
        read_payload: 요청 본문을 읽는 함수. 권한을 본 뒤에 부른다.
    """
    ask, refused = _checked_ask(
        db, user_id, read_payload, order_id=None, route="orders.bulk_stage_override"
    )
    if refused is not None:
        return refused
    to_code, kind = classify_override_target(ask.to_stage)
    if kind is None:
        return _json_error(BAD_TARGET_MESSAGE, 400)
    order_ids = _parse_bulk_ids(ask.data.get("order_ids"))
    refused = _refuse_ids(order_ids)
    if refused is not None:
        return refused
    pick = _pick_bulk_orders(db, order_ids, to_code, kind, ask.user, include_as=ask.data.get("include_as") is True)
    refused = _refuse_pick(pick, to_code, ask.close_items)
    if refused is not None:
        return refused
    actor_id = int(ask.user.id)
    if kind != KIND_MAIN or to_code == "COMPLETED":
        return extended_bulk_response(
            db, pick.change, kind=kind, to_code=to_code, override=ask.override, data=ask.data,
            user=ask.user, user_id=actor_id, skipped_same=pick.skipped_same,
            skipped_as=pick.skipped_as, not_found=pick.not_found, audit_sink=log_access,
            skipped_draft=pick.skipped_draft, blocked_hold=pick.blocked_hold,
        )
    return _execute_bulk_override(db, ask, pick, actor_id)
