"""주문을 바꾸는 하나뿐인 문. 같은 요청이 두 번 와도 한 번만 바꾸고, 그사이 남이 바꿨으면 알린다."""

from __future__ import annotations

import datetime
import hashlib
import json
import uuid
from dataclasses import dataclass
from typing import Any, Callable, Mapping, Optional, Sequence

from sqlalchemy.orm import Session

from foms.areas.order_rules.queries.mutation import (
    _lookup_receipt,
    lock_orders,
    save_read_resources,
    save_receipt,
)
from foms.services.common.dashboard_cache import MUTATION_CACHE_INTENT_KEY
from foms.services.datetime_kst import now_utc_naive
from models import Order, OrderMutationReceipt

# read-after-write window: initiator 가 X-FOMS-Mutation-Receipt 로 자기 write 를 확실히
# 보는 시간. cleanup 은 REV-CLEANUP-01.
READ_RECEIPT_TTL = datetime.timedelta(minutes=2)

# idempotency replay window: 같은 key 재요청은 저장된 response 를 돌려준다. 초과 후 같은
# key 는 IDEMPOTENCY_KEY_EXPIRED. row purge 는 REV-CLEANUP-01.
IDEMPOTENCY_REPLAY_WINDOW = datetime.timedelta(hours=24)
MAX_RESOURCES = 1000  # 단건/batch/copy/import 정규화 상한 (§2.4 line 405)
NO_STORE_HEADERS = {"Cache-Control": "private, no-store"}

# mutation 콜러블: 잠근 Order 목록을 받아 업무 변경을 수행하고, order_id → changed cache
# family 목록을 돌려준다(REV-00 은 family 를 계산하지 않고 보관만 한다). None/누락은 [].
MutationCallable = Callable[[Session, "list[Order]"], "Optional[Mapping[int, Sequence[str]]]"]


class RevisionError(RuntimeError):
    """REV-00 helper 계약 위반의 베이스(호출자는 status_code 로 HTTP 매핑)."""

    status_code = 409
    error_code = "REVISION_ERROR"


class RevisionConflictError(RevisionError):
    """If-Match(mutation_version) 불일치. stale → 409 + 최신 version 반환."""

    status_code = 409
    error_code = "REVISION_CONFLICT"

    def __init__(self, current_versions: Mapping[int, int]):
        super().__init__(f"mutation_version mismatch; current={dict(current_versions)}")
        self.current_versions = dict(current_versions)


class PreconditionRequiredError(RevisionError):
    """require_if_match 인데 해당 order 의 expected_version 누락. 428."""

    status_code = 428
    error_code = "PRECONDITION_REQUIRED"


class IdempotencyKeyExpiredError(RevisionError):
    """같은 idempotency key 가 24시간 replay window 를 넘김. 409."""

    status_code = 409
    error_code = "IDEMPOTENCY_KEY_EXPIRED"


class IdempotencyKeyConflictError(RevisionError):
    """같은 key 를 다른 request_hash 로 재사용(replay 아님). 409."""

    status_code = 409
    error_code = "IDEMPOTENCY_KEY_CONFLICT"


class OrderNotFoundError(RevisionError):
    """요청 order_id 중 존재하지 않는 것이 있음. 404."""

    status_code = 404
    error_code = "ORDER_NOT_FOUND"


@dataclass(frozen=True)
class MutationResult:
    """execute_order_mutation 반환값. 하류 route 가 HTTP 응답으로 변환한다.

    Attributes:
        body: ``{"mutation_receipt": <read_receipt_id>, "resources": [...]}``.
        headers: ``Cache-Control: private, no-store``.
        read_receipt_id: opaque 128-bit read-after-write 토큰.
        replayed: idempotency replay(저장된 응답 재사용, business write 미수행)면 True.
    """

    body: dict
    headers: dict
    read_receipt_id: str
    replayed: bool


def _replay(receipt: OrderMutationReceipt) -> MutationResult:
    """저장된 receipt 를 replay 결과로 감싼다."""
    return MutationResult(
        body=receipt.response_body,
        headers=dict(NO_STORE_HEADERS),
        read_receipt_id=str(receipt.read_receipt_id),
        replayed=True,
    )


def _record_dashboard_cache_intent(
    session: Session,
    locked: Sequence[Order],
    families: Mapping[int, Sequence[str]],
    stages_before: Sequence[Optional[str]],
) -> None:
    """MUT-CACHE-01: 이 mutation 이 무효화해야 할 dashboard 범위를 session.info 에 남긴다.

    실제 무효화는 ``after_commit`` 리스너
    (:func:`foms.services.common.dashboard_cache.register_dashboard_cache_invalidation_listener`)
    가 커밋 성공 뒤에 수행한다 — 여기서 바로 지우면 롤백된 트랜잭션이 캐시를 날린다.
    같은 트랜잭션에 mutation 이 여러 번 실행되면 intent 는 누적(합집합)된다.

    ``TRASH_INDEX`` family(삭제·복원)는 주문이 전 탭에서 사라지거나 다시 나타나는 전이라
    broad 로 표시한다. 나머지는 변경 전/후 stage 를 그대로 넘겨 소비자가 매핑한다.

    Args:
        session: 진행 중인 business 세션.
        locked: 이 mutation 이 잠근 Order 목록(변경 후 상태).
        families: mutation 콜러블이 돌려준 order_id → cache family 목록.
        stages_before: ``locked`` 와 같은 순서의 변경 **전** ``erp_stage_code``.
    """

    intent = session.info.get(MUTATION_CACHE_INTENT_KEY)
    if not isinstance(intent, dict):
        intent = {"broad": False, "stages": []}
        session.info[MUTATION_CACHE_INTENT_KEY] = intent

    flat_families = {str(f) for fams in families.values() for f in fams}
    if "TRASH_INDEX" in flat_families:
        intent["broad"] = True

    stages = intent["stages"]
    stages.extend(stages_before)
    for order in locked:
        # flat 컬럼(erp_stage_code)은 라우트가 mutation 밖에서 동기화하는 경우가 있어
        # structured workflow.stage 도 함께 넣는다(좁게 잡아 놓치는 것보다 넓게).
        stages.append(getattr(order, "erp_stage_code", None))
        sd = getattr(order, "structured_data", None)
        workflow = (sd or {}).get("workflow") if isinstance(sd, dict) else None
        stage = (workflow or {}).get("stage") if isinstance(workflow, dict) else None
        if isinstance(stage, str) and stage.strip():
            stages.append(stage.strip())


def bump_mutation_version(order: Order) -> None:
    """이 모듈 밖에서 주문을 직접 고치는 길이 주문 번호를 1 올린다(커밋은 호출자 몫).

    안 올리면 이 주문을 먼저 열어 둔 화면의 저장이 그대로 통과해, 방금 고친 값이 화면에 남은 옛 값으로 되돌아간다.
    잠그지 않고 읽은 주문도 맞게 세도록 DB 가 더한다 — flush 앞까지 ``order.mutation_version`` 은 숫자가 아니라 SQL 식이다.
    """
    order.mutation_version = Order.mutation_version + 1


def execute_single_order_write(
    session: Session,
    *,
    order_id: int,
    actor_user_id: int,
    policy_id: str,
    payload: Any,
    write: Callable[[Order], None],
) -> MutationResult:
    """이미 :func:`lock_order_row` 로 잠근 주문 1건의 쓰기를 엔진 콜백 안에서 한다.

    ``write(locked_order)`` 가 실제 ``structured_data`` 재대입·``flag_modified`` 를 하고,
    엔진이 버전을 1 올린다. If-Match·idempotency key 는 쓰지 않는다(도면 라우트는 받지
    않는다). scope/request 해시는 정책 id·주문 id·요청 본문에서 만든다. 커밋은 호출자 몫.
    """
    scope_hash = hashlib.sha256(f"{policy_id}:{order_id}".encode("utf-8")).hexdigest()
    body = json.dumps(payload or {}, sort_keys=True, ensure_ascii=False, default=str)
    request_hash = hashlib.sha256(body.encode("utf-8")).hexdigest()

    def _mutate(_session: Session, orders: "list[Order]"):
        write(orders[0])
        return {orders[0].id: ["ORDERS_INDEX", f"ORDER_DETAIL:{orders[0].id}"]}

    return execute_order_mutation(
        session, actor_user_id=actor_user_id, policy_id=policy_id,
        order_ids=[order_id], scope_hash=scope_hash, request_hash=request_hash,
        mutation=_mutate,
    )


def _checked_ids(order_ids: Sequence[int]) -> list[int]:
    """겹친 번호를 빼고 차례대로 놓는다. 늘 같은 차례로 잠가야 두 요청이 서로를 기다리며 멈추지 않는다."""
    unique_ids = sorted(set(order_ids))
    if not unique_ids:
        raise ValueError("order_ids must not be empty.")
    if len(unique_ids) > MAX_RESOURCES:
        raise ValueError(f"order_ids exceeds MAX_RESOURCES ({MAX_RESOURCES}).")
    return unique_ids


def _locked_or_missing(session: Session, unique_ids: Sequence[int]) -> list[Order]:
    """주문을 모두 잠근다. 하나라도 없으면 OrderNotFoundError 를 낸다."""
    locked = lock_orders(session, unique_ids)
    if len(locked) != len(unique_ids):
        found = {o.id for o in locked}
        raise OrderNotFoundError(f"orders not found: {sorted(set(unique_ids) - found)}")
    return locked


def _saved_answer(
    session: Session, key: tuple[int, str, Optional[str]], request_hash: str, now: datetime.datetime
) -> Optional[MutationResult]:
    """같은 요청이 이미 처리됐으면 그때의 답을 돌려준다. 처음 온 요청이거나 열쇠가 없으면 None.

    Args:
        key: 요청한 사람 번호, 정책 이름, 되풀이를 알아보는 열쇠.
    """
    actor_user_id, policy_id, idempotency_key = key
    if idempotency_key is None:
        return None
    existing = _lookup_receipt(session, actor_user_id, policy_id, idempotency_key)
    if existing is None:
        return None
    if now > existing.expires_at:
        raise IdempotencyKeyExpiredError(f"idempotency key expired at {existing.expires_at.isoformat()}")
    if existing.request_hash != request_hash:
        raise IdempotencyKeyConflictError("idempotency key reused with a different request hash.")
    return _replay(existing)


def _check_versions(locked: Sequence[Order], expected: Mapping[int, int], require_if_match: bool) -> None:
    """화면이 읽어 간 판 번호와 지금 번호를 견준다. 그사이 남이 바꿨으면 RevisionConflictError 를 낸다."""
    conflicts = False
    for order in locked:
        if order.id in expected:
            if order.mutation_version != expected[order.id]:
                conflicts = True
        elif require_if_match:
            raise PreconditionRequiredError(f"If-Match required for order {order.id} (mutation_version).")
    if conflicts:
        raise RevisionConflictError({o.id: o.mutation_version for o in locked})


def _change(session: Session, locked: "list[Order]", mutation: MutationCallable) -> list[dict[str, Any]]:
    """업무 변경을 하고 판 번호를 1 올린다. 주문마다 새 번호와 비울 캐시 이름을 돌려준다."""
    stages_before = [getattr(o, "erp_stage_code", None) for o in locked]
    families = {oid: list(fams) for oid, fams in (mutation(session, locked) or {}).items()}
    for order in locked:
        order.mutation_version = (order.mutation_version or 0) + 1
    _record_dashboard_cache_intent(session, locked, families, stages_before)
    return [
        {
            "order_id": o.id,
            "resulting_version": o.mutation_version,
            "changed_cache_families": families.get(o.id, []),
        }
        for o in locked
    ]


def _with_receipt(
    session: Session, resources: list[dict[str, Any]], now: datetime.datetime, **asked: Any
) -> MutationResult:
    """영수증을 적고 답을 만든다. 같은 열쇠의 요청이 먼저 적었으면 그 답을 준다.

    Args:
        asked: 요청에서 받아 영수증에 그대로 적는 칸.
    """
    read_receipt_id = str(uuid.uuid4())
    body = {"mutation_receipt": read_receipt_id, "resources": resources}
    receipt = OrderMutationReceipt(
        **asked,
        read_receipt_id=read_receipt_id,
        response_body=body,
        resulting_versions={str(res["order_id"]): res["resulting_version"] for res in resources},
        read_expires_at=now + READ_RECEIPT_TTL,
        expires_at=now + IDEMPOTENCY_REPLAY_WINDOW,
    )
    winner = save_receipt(session, receipt)
    if winner is not None:
        return _replay(winner)
    save_read_resources(session, read_receipt_id, resources)
    return MutationResult(body=body, headers=dict(NO_STORE_HEADERS), read_receipt_id=read_receipt_id, replayed=False)


def execute_order_mutation(
    session: Session,
    *,
    actor_user_id: int,
    policy_id: str,
    order_ids: Sequence[int],
    scope_hash: str,
    request_hash: str,
    mutation: MutationCallable,
    expected_versions: Optional[Mapping[int, int]] = None,
    idempotency_key: Optional[str] = None,
    require_if_match: bool = False,
    response_status: int = 200,
    now: Optional[datetime.datetime] = None,
) -> MutationResult:
    """주문을 잠그고, 같은 요청인지 · 그사이 남이 바꿨는지 본 뒤 바꾸고, 영수증을 적는다.

    커밋은 부르는 쪽이 한다. 같은 열쇠가 부딪히면 여기서 되돌린다.

    Args:
        scope_hash · request_hash: 요청 범위와 내용의 sha256. 같은 열쇠에 다른 내용이 오는지 본다.
        mutation: 잠근 주문을 받아 바꾸고, 주문 번호마다 비울 캐시 이름을 돌려주는 함수.
        expected_versions: 화면이 읽어 간 판 번호. 주지 않으면 견주지 않는다.
        idempotency_key: 되풀이를 알아보는 열쇠. 같은 열쇠가 또 오면 바꾸지 않고 저장된 답을 준다.
        require_if_match: 판 번호를 안 보낸 주문이 있으면 막을지.

    Raises:
        RevisionError: 막힌 까닭마다 갈래가 다르다. 부르는 쪽은 status_code 로 답한다.
        ValueError: 주문 번호가 없거나 너무 많을 때.
    """
    unique_ids = _checked_ids(order_ids)
    now = now or now_utc_naive()
    locked = _locked_or_missing(session, unique_ids)
    # 잠근 뒤에 찾아야, 앞서 커밋된 같은 열쇠의 요청이 보인다.
    saved = _saved_answer(session, (actor_user_id, policy_id, idempotency_key), request_hash, now)
    if saved is not None:
        return saved
    _check_versions(locked, dict(expected_versions or {}), require_if_match)

    return _with_receipt(
        session, _change(session, locked, mutation), now, actor_user_id=actor_user_id, policy_id=policy_id,
        idempotency_key=idempotency_key, scope_hash=scope_hash, request_hash=request_hash,
        response_status=response_status,
    )
