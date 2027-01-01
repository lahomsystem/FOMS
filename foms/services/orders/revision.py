"""Order mutation revision · idempotency · read-after-write 공용 helper (REV-00).

초 단위 ``structured_updated_at`` 이 구분하지 못하는 동시 저장을, Order 별 단조 증가
``mutation_version`` (낙관적 concurrency) + ``FOR UPDATE`` 직렬화 + idempotency receipt
로 대체하기 위한 **기반 라이브러리**다. business mutation 자체는 구현하지 않는다 — 실제
Order row/scalar/JSONB/state 변경은 호출자가 넘기는 ``mutation`` 콜러블이 수행하고, 이
모듈은 오직 If-Match 검증 / row lock / version bump / idempotency replay / receipt·
read-resource 기록 / response 조립만 책임진다.

REV-00 은 이 helper 를 **실제 mutation route 에 적용하지 않는다**(STATE-CORE-00·DATA-01
등 하류 packet 몫). 여기서는 helper + 스키마 + PostgreSQL 계약 테스트만 확보한다.

전형적 하류 사용:

    def _mutate(session, orders):
        for o in orders:
            o.structured_data = ...        # 실제 업무 변경
        return {o.id: ["ORDERS_INDEX", f"ORDER_DETAIL:{o.id}"] for o in orders}

    result = execute_order_mutation(
        session,
        actor_user_id=user.id,
        policy_id="ORDER_STRUCTURED_PATCH",
        order_ids=[order.id],
        expected_versions={order.id: client_if_match},   # None 이면 precondition 없음
        idempotency_key=request_key,                      # None 이면 dedupe 안 함
        scope_hash=scope_sha256,
        request_hash=request_sha256,
        mutation=_mutate,
    )
    session.commit()
    return jsonify(result.body), result.headers   # {mutation_receipt, resources[]} + no-store
"""
from __future__ import annotations

import datetime
import hashlib
import json
import uuid
from dataclasses import dataclass
from typing import Any, Callable, Mapping, Optional, Sequence

from sqlalchemy import inspect as sa_inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from foms.core.own_words import SpokenError
from foms.services.datetime_kst import now_utc_naive
from models import Order, OrderMutationReadResource, OrderMutationReceipt

# read-after-write window: initiator 가 X-FOMS-Mutation-Receipt 로 자기 write 를 확실히
# 보는 시간. cleanup 은 REV-CLEANUP-01.
READ_RECEIPT_TTL = datetime.timedelta(minutes=2)
# idempotency replay window: 같은 key 재요청은 저장된 response 를 돌려준다. 초과 후 같은
# key 는 IDEMPOTENCY_KEY_EXPIRED. row purge 는 REV-CLEANUP-01.
IDEMPOTENCY_REPLAY_WINDOW = datetime.timedelta(hours=24)
MAX_RESOURCES = 1000  # 단건/batch/copy/import 정규화 상한 (§2.4 line 405)
NO_STORE_HEADERS = {"Cache-Control": "private, no-store"}

# REV-99 전역 If-Match 강제(428) config flag. 켜지면 mutation route 는
# ``require_if_match=if_match_enforced()`` 로 위임해, expected_version 누락 요청을
# PreconditionRequiredError(428) 로 막는다. **안전 기본값 OFF** — 클라이언트가 아직
# If-Match 를 전송하지 않는 단계에서 즉시 전역 강제하면 라이브 mutation 이 대량 428 로
# 파손되므로, WRITE-GUARD 관례와 달리 ``not TESTING`` 이 아니라 명시 opt-in(False) 이
# 기본이다. 점진 배포는 endpoint 별 cutover 후 이 flag 를 켜는 하류 packet 몫.
IF_MATCH_ENFORCED_CONFIG = "REV_IF_MATCH_ENFORCED"

# mutation 콜러블: 잠근 Order 목록을 받아 업무 변경을 수행하고, order_id → changed cache
# family 목록을 돌려준다(REV-00 은 family 를 계산하지 않고 보관만 한다). None/누락은 [].
MutationCallable = Callable[[Session, "list[Order]"], "Optional[Mapping[int, Sequence[str]]]"]

# 같은 누름이 다시 왔는데 처음 누른 것이 이미 저장돼 있을 때 직원에게 보여 주는 글.
ALREADY_SAVED_WORDS = "앞서 누른 것은 이미 저장되었습니다. 화면을 새로 고쳐 확인한 뒤 다시 해 주세요."


class RevisionError(SpokenError):
    """REV-00 helper 계약 위반의 베이스(호출자는 status_code 로 HTTP 매핑)."""

    status_code = 409
    error_code = "REVISION_ERROR"


class RevisionConflictError(RevisionError):
    """If-Match(mutation_version) 불일치. stale → 409 + 최신 version 반환."""

    status_code = 409
    error_code = "REVISION_CONFLICT"
    words = "그사이 이 주문이 바뀌었습니다. 화면을 새로 고친 뒤 다시 해 주세요."

    def __init__(self, current_versions: Mapping[int, int]):
        super().__init__(f"mutation_version mismatch; current={dict(current_versions)}")
        self.current_versions = dict(current_versions)


class PreconditionRequiredError(RevisionError):
    """require_if_match 인데 해당 order 의 expected_version 누락. 428."""

    status_code = 428
    error_code = "PRECONDITION_REQUIRED"
    words = "열어 둔 화면이 오래되어 저장하지 못했습니다. 화면을 새로 고친 뒤 다시 해 주세요."


class IdempotencyKeyExpiredError(RevisionError):
    """같은 idempotency key 가 24시간 replay window 를 넘김. 409."""

    status_code = 409
    error_code = "IDEMPOTENCY_KEY_EXPIRED"
    words = ALREADY_SAVED_WORDS


class IdempotencyKeyConflictError(RevisionError):
    """같은 key 를 다른 request_hash 로 재사용(replay 아님). 409."""

    status_code = 409
    error_code = "IDEMPOTENCY_KEY_CONFLICT"
    words = ALREADY_SAVED_WORDS


class OrderNotFoundError(RevisionError):
    """요청 order_id 중 존재하지 않는 것이 있음. 404."""

    status_code = 404
    error_code = "ORDER_NOT_FOUND"
    words = "주문을 찾을 수 없습니다."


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

    def version_step(self) -> dict:
        """주문 하나를 고친 일이 올린 번호의 앞 · 뒤. 주문 화면은 앞 번호가 자기가 본 번호일 때만 새 번호를 이어받는다.

        안 알려 주면 화면이 옛 번호로 저장해, 혼자 쓰는데도 "다른 사용자가 먼저 수정했습니다"라고 묻는다(2026-12-25).
        번호는 꼭 1 올리므로 앞 번호는 하나 뺀 값이다. 폼이 고치는 칸을 바꾸는 일에는 쓰지 않는다 — 화면이 그 칸을
        옛 값으로 되돌려 저장하게 된다.
        """
        version = self.body["resources"][0]["resulting_version"]
        return {"base_mutation_version": version - 1, "mutation_version": version}


def _lookup_receipt(
    session: Session, actor_user_id: int, policy_id: str, idempotency_key: str
) -> Optional[OrderMutationReceipt]:
    """(actor, policy, key) 로 기존 receipt 를 조회(없으면 None)."""
    return (
        session.query(OrderMutationReceipt)
        .filter(
            OrderMutationReceipt.actor_user_id == actor_user_id,
            OrderMutationReceipt.policy_id == policy_id,
            OrderMutationReceipt.idempotency_key == idempotency_key,
        )
        .one_or_none()
    )


def _replay(receipt: OrderMutationReceipt) -> MutationResult:
    """저장된 receipt 를 replay 결과로 감싼다."""
    return MutationResult(
        body=receipt.response_body,
        headers=dict(NO_STORE_HEADERS),
        read_receipt_id=str(receipt.read_receipt_id),
        replayed=True,
    )


def if_match_enforced() -> bool:
    """전역 If-Match 강제(428) 를 이 요청에서 적용할지(REV-99 enforcement flag).

    mutation route 는 ``require_if_match=if_match_enforced()`` 로 위임해, flag ON 이면
    expected_version 누락 mutation 을 :class:`PreconditionRequiredError` (428) 로 막는다.

    Returns:
        config ``REV_IF_MATCH_ENFORCED`` 값(있으면). 없으면 **안전 기본값 False** —
        클라 If-Match 미전송 단계의 라이브 파손을 막는 opt-in 기본. app context 밖
        (설정 없음)에서도 False 로 폴백해 강제하지 않는다.
    """
    try:
        from flask import current_app

        return bool(current_app.config.get(IF_MATCH_ENFORCED_CONFIG, False))
    except RuntimeError:
        # app context 밖(백그라운드/CLI): 강제 근거가 없으므로 안전 기본 OFF.
        return False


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
    from foms.services.common.dashboard_cache import MUTATION_CACHE_INTENT_KEY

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


def _expire_clean_cached_orders(session: Session, order_ids: Sequence[int]) -> None:
    """identity map 의 clean Order(대상 id)만 expire — 잠금 조회가 최신 행으로 다시 채운다."""
    wanted = set(order_ids)
    for obj in list(session.identity_map.values()):
        if not isinstance(obj, Order):
            continue
        state = sa_inspect(obj)
        ident = state.identity
        if not ident or ident[0] not in wanted:
            continue
        if session.is_modified(obj):
            continue
        session.expire(obj)


def lock_order_row(session: Session, order_id: int) -> Optional[Order]:
    """라우트의 **첫** 주문 조회 — ``FOR UPDATE`` 로 잠근 최신 행(없으면 None).

    읽기·권한 검사·상태 검사·deepcopy 를 모두 이 잠금 **뒤에** 하게 해 lost update 를
    막는다. 잠그기 전에 읽은 값으로 판정·계산하면, 잠금을 기다리는 사이 커밋된 남의 쓰기를
    못 본 채 옛 dict 를 되쓴다(엔진은 clean 객체만 비우므로 콜백 전에 dirty 로 만든 값은
    못 고친다). ``populate_existing`` 은 identity map 의 낡은 값을 최신 행으로 덮는다.
    SQLite 레인에서는 ``FOR UPDATE`` 가 무시된다(단일 writer). 선례:
    ``erp_orders_structured._lock_draft_row``.
    """
    return (
        session.query(Order)
        .filter(Order.id == order_id)
        .populate_existing()
        .with_for_update()
        .first()
    )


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
    """Order mutation 을 If-Match·row lock·version bump·idempotency·receipt 로 감싼다.

    호출자가 ``session.commit()`` 을 소유한다(이 함수는 replay 롤백 외에는 commit 하지
    않는다). ``mutation`` 콜러블 안에서 실제 업무 변경을 하고 order_id → changed cache
    family 목록을 반환한다.

    Args:
        session: business transaction 세션(호출자 소유, 커밋 미수행).
        actor_user_id: 요청 actor(receipt 소유자·idempotency scope).
        policy_id: mutation 정책 식별자(idempotency unique key 구성요소).
        order_ids: 잠글 Order id. ID 순으로 ``FOR UPDATE`` (§2.4 bulk 규칙). 최대 1000.
        scope_hash: 요청 scope 의 sha256 hex(receipt 저장).
        request_hash: 요청 payload 의 sha256 hex(같은 key/다른 hash 감지).
        mutation: ``(session, locked_orders) -> {order_id: [family, ...]}`` 콜러블.
        expected_versions: order_id → If-Match mutation_version. None 이면 precondition
            없음(신규 draft 흐름). 불일치 시 RevisionConflictError.
        idempotency_key: UUID 문자열(≤64자) 또는 None. 같은 key replay 는 저장된 응답을
            돌려주고 business write 0. None 이면 dedupe 하지 않는다.
        require_if_match: True 면 expected_versions 누락 order 에 PreconditionRequiredError
            (REV-99 전역 428 이관용). 기본 False.
        response_status: receipt 에 저장할 응답 status(기본 200).
        now: 테스트용 시각 주입(기본 now_utc_naive()).

    Returns:
        MutationResult(body/headers/read_receipt_id/replayed).

    Raises:
        RevisionConflictError: If-Match 불일치(현재 version 동봉).
        PreconditionRequiredError: require_if_match 인데 expected_version 누락.
        IdempotencyKeyExpiredError: 같은 key 가 24시간 window 초과.
        IdempotencyKeyConflictError: 같은 key 를 다른 request_hash 로 재사용.
        OrderNotFoundError: 존재하지 않는 order_id 포함.
        ValueError: order_ids 가 비었거나 1000 초과.
    """
    unique_ids = sorted(set(order_ids))
    if not unique_ids:
        raise ValueError("order_ids must not be empty.")
    if len(unique_ids) > MAX_RESOURCES:
        raise ValueError(f"order_ids exceeds MAX_RESOURCES ({MAX_RESOURCES}).")
    now = now or now_utc_naive()

    # 1) ID 순 FOR UPDATE — 같은 order 에 대한 동시 mutation 을 직렬화(lost update 차단)
    #    하고, 같은 key 동시 요청의 idempotency 조회를 커밋 순서대로 만든다.
    #    identity map 에 잠금 전에 읽어 둔 같은 order 가 있으면 FOR UPDATE 조회가 그 낡은 객체를
    #    그대로 돌려준다(값을 다시 채우지 않는다). 그러면 mutation 이 낡은 structured_data 를
    #    deepcopy 해 통째로 되쓰고, If-Match 도 낡은 mutation_version 과 비교한다. 그래서 변경이
    #    없는(clean) 객체는 비워서 잠금 조회가 최신 값으로 다시 채우게 한다. 호출자가 이미 고친
    #    (dirty) 객체는 그 변경을 지우지 않도록 건드리지 않는다(autoflush=False 세션 —
    #    populate_existing 은 dirty 변경까지 덮어쓴다).
    _expire_clean_cached_orders(session, unique_ids)
    locked = (
        session.query(Order)
        .filter(Order.id.in_(unique_ids))
        .order_by(Order.id.asc())
        .with_for_update()
        .all()
    )
    if len(locked) != len(unique_ids):
        found = {o.id for o in locked}
        raise OrderNotFoundError(f"orders not found: {sorted(set(unique_ids) - found)}")

    # 2) lock 획득 뒤 idempotency 조회 — 앞선 동일-key 트랜잭션이 커밋했다면 여기서 보고
    #    replay 한다(같은 order 동시 same-key 는 이 경로로 수렴).
    if idempotency_key is not None:
        existing = _lookup_receipt(session, actor_user_id, policy_id, idempotency_key)
        if existing is not None:
            if now > existing.expires_at:
                raise IdempotencyKeyExpiredError(
                    f"idempotency key expired at {existing.expires_at.isoformat()}"
                )
            if existing.request_hash != request_hash:
                raise IdempotencyKeyConflictError(
                    "idempotency key reused with a different request hash."
                )
            return _replay(existing)

    # 3) If-Match(mutation_version) 검증.
    expected = dict(expected_versions or {})
    conflicts = False
    for order in locked:
        if order.id in expected:
            if order.mutation_version != expected[order.id]:
                conflicts = True
        elif require_if_match:
            raise PreconditionRequiredError(
                f"If-Match required for order {order.id} (mutation_version)."
            )
    if conflicts:
        raise RevisionConflictError({o.id: o.mutation_version for o in locked})

    # 4) 업무 변경 → family 수집 → version bump.
    #    stage 는 변경 전/후를 모두 모아 dashboard 캐시 무효화 intent 로 넘긴다(아래 5-b).
    stages_before = [getattr(o, "erp_stage_code", None) for o in locked]
    families_raw = mutation(session, locked) or {}
    families = {oid: list(fams) for oid, fams in families_raw.items()}
    for order in locked:
        order.mutation_version = (order.mutation_version or 0) + 1
    _record_dashboard_cache_intent(session, locked, families, stages_before)

    resulting_versions = {o.id: o.mutation_version for o in locked}
    resources = [
        {
            "order_id": o.id,
            "resulting_version": o.mutation_version,
            "changed_cache_families": families.get(o.id, []),
        }
        for o in locked
    ]

    read_receipt_id = str(uuid.uuid4())
    body = {"mutation_receipt": read_receipt_id, "resources": resources}

    receipt = OrderMutationReceipt(
        read_receipt_id=read_receipt_id,
        actor_user_id=actor_user_id,
        policy_id=policy_id,
        idempotency_key=idempotency_key,
        scope_hash=scope_hash,
        request_hash=request_hash,
        response_status=response_status,
        response_body=body,
        resulting_versions={str(k): v for k, v in resulting_versions.items()},
        read_expires_at=now + READ_RECEIPT_TTL,
        expires_at=now + IDEMPOTENCY_REPLAY_WINDOW,
    )
    # 5) parent receipt insert. idempotency backstop: 서로 다른 order 를 같은 key 로
    #    동시 요청하면 FOR UPDATE 가 직렬화하지 못하므로(다른 row), unique
    #    (actor,policy,key) 제약이 두 번째 insert 를 여기서 막는다. 그 경우 이긴 쪽의
    #    저장 응답으로 replay 한다.
    #    ponytail: 같은-order 동시 same-key 는 위 lock+lookup 이 이미 처리하므로 이 경로는
    #    드문 cross-order 경합 backstop 이다.
    #    parent 를 먼저 flush 해야 child FK(read_receipt_id, 비-PK unique 참조)가 만족된다
    #    (두 매퍼 사이 relationship 이 없어 unit-of-work 가 순서를 보장하지 않음).
    session.add(receipt)
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        if idempotency_key is None:
            raise
        winner = _lookup_receipt(session, actor_user_id, policy_id, idempotency_key)
        if winner is None:
            raise
        return _replay(winner)

    for res in resources:
        session.add(
            OrderMutationReadResource(
                read_receipt_id=read_receipt_id,
                order_id=res["order_id"],
                resulting_version=res["resulting_version"],
                changed_cache_families_json=res["changed_cache_families"],
            )
        )
    session.flush()

    return MutationResult(
        body=body,
        headers=dict(NO_STORE_HEADERS),
        read_receipt_id=read_receipt_id,
        replayed=False,
    )
