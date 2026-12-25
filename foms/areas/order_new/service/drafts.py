"""쓰다 만 주문을 저장하고 다시 읽는다."""

from __future__ import annotations

import copy
import datetime
from typing import Any

from sqlalchemy import String, and_, cast, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified
from sqlalchemy.orm.exc import StaleDataError

from foms.areas.order_new.queries.drafts import get_draft
from foms.areas.order_new.service.draft_blank import is_blank_draft_data
from foms.services.datetime_kst import get_today_kst, now_utc_naive

# 옛 주소와 새 주소가 같은 예외를 잡아야 해서 옛 모듈의 것을 그대로 쓴다(두 벌로 만들지 않는다).
from foms.services.order_draft_service import (
    OrderDraftConflictError,
    OrderDraftNotFoundError,
    OrderDraftUnchanged,
)
from models import OrderDraft

_DRAFT_V1_REQUIRED = frozenset({"schema_version", "step", "data"})
_NEW_DRAFT_TTL_DAYS = 7
_EDIT_DRAFT_TTL_HOURS = 24

#: WIZ-SEND-01 D3 — 초안 발송 이력 kind. 값은 주문 ``structured_data`` 의 정본 키와 같다.
#: 승계(submit)가 **무변환 복사**이므로 두 이름이 갈리면 이력이 조용히 사라진다.
SEND_KIND_ALIMTALK = "alimtalk_measurement"
SEND_KIND_CHANNEL_MEASURE = "channeltalk_push_measure_room"
_SEND_KINDS = frozenset({SEND_KIND_ALIMTALK, SEND_KIND_CHANNEL_MEASURE})


def has_send_history_clause():
    """발송 종류 키(알림톡·실측 PUSH)가 적힌 초안 조건.

    열은 ``JSON`` 이라 파이썬 ``None`` 을 명시 대입하면 SQL NULL 이 아니라 JSON ``null`` 이
    들어간다 — ``IS NOT NULL`` 하나로는 그 행을 "발송함"으로 잘못 센다.
    같은 열에 발송이 아닌 부가 표시(:func:`write_draft_send_history_meta` — 예: 안 보낸 초안에
    미등록 알림을 보냈다는 표시)도 들어가므로 열이 비었는지가 아니라 **발송 종류 키**가 있는지를
    본다. 그 표시만 있는 초안이 "발송함"으로 잡히면 만료돼도 지워지지 않는다.
    """
    as_text = cast(OrderDraft.send_history, String)
    return and_(
        OrderDraft.send_history.isnot(None),
        or_(*[as_text.like(f'%"{kind}"%') for kind in sorted(_SEND_KINDS)]),
    )


def format_updated_at(value: datetime.datetime | None) -> str:
    """Serialize updated_at for API responses and If-Match headers."""
    if value is None:
        return ""
    return value.strftime("%Y-%m-%d %H:%M:%S")


def parse_updated_at(value: str | None) -> datetime.datetime | None:
    """Parse If-Match header value back to datetime."""
    if not value or not isinstance(value, str):
        return None
    raw = value.strip()
    if not raw:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.datetime.strptime(raw, fmt)
        except ValueError:
            continue
    return None


def _expires_at_for_key(draft_key: str, now: datetime.datetime | None = None) -> datetime.datetime:
    """Return TTL expiry for new.* (7d) vs edit.* (24h) draft keys."""
    base = now or datetime.datetime.now()
    if draft_key.startswith("edit."):
        return base + datetime.timedelta(hours=_EDIT_DRAFT_TTL_HOURS)
    return base + datetime.timedelta(days=_NEW_DRAFT_TTL_DAYS)


def validate_draft_payload(payload: Any) -> dict[str, Any]:
    """Minimal draft_v1 shape check (full JSON Schema deferred to client)."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object")
    missing = _DRAFT_V1_REQUIRED - set(payload.keys())
    if missing:
        raise ValueError(f"missing keys: {', '.join(sorted(missing))}")
    step = payload.get("step")
    if not isinstance(step, int) or step < 1 or step > 4:
        raise ValueError("step must be integer 1..4")
    data = payload.get("data")
    if not isinstance(data, dict):
        raise ValueError("data must be an object")
    return copy.deepcopy(payload)


def list_open_drafts(
    db: Session,
    user_id: int,
    *,
    limit: int = 20,
    now: datetime.datetime | None = None,
) -> list[OrderDraft]:
    """아직 주문이 되지 않은 내 초안을 최신순으로 준다.

    초안은 TTL 이 지나면 조용히 사라진다(``new.*`` 7일·``edit.*`` 24시간). 목록을 보여 주지
    않으면 화면을 한 번 떠난 사용자가 그것을 되찾을 방법이 없다.

    셋을 모두 건다(하나라도 빠지면 남의 초안이나 죽은 초안이 목록에 선다):

    * ``user_id`` — 본인 소유만.
    * ``order_id IS NULL`` — 이미 주문이 된 초안(편집 초안)은 "작성 중"이 아니다.
    * ``expires_at > now`` — 만료분은 곧 정리 대상이라 이어서 쓸 수 없다. **단 발송 기록이
      있는 초안은 만료돼도 남긴다** — 고객·실측방은 안내를 받았는데 주문이 없는 상태라
      조용히 지우면 안 된다(정리 cron 도 지우지 않는다).

    Args:
        db: 조회 세션.
        user_id: 초안 주인.
        limit: 최대 행 수(과도한 목록을 막는 상한).
        now: 만료 기준 시각(UTC naive). 생략하면 현재.

    Returns:
        ``updated_at`` 내림차순 ``OrderDraft`` 목록.
    """
    return (
        db.query(OrderDraft)
        .filter(*_open_draft_conditions(user_id, now))
        .order_by(OrderDraft.updated_at.desc(), OrderDraft.id.desc())
        .limit(max(1, int(limit)))
        .all()
    )


def _open_draft_conditions(user_id: int, now: datetime.datetime | None) -> tuple:
    """"작성 중인 주문" 조건 세 개(본인 · 주문 안 됨 · 안 만료 또는 발송함) — 목록과 건수가 같이 쓴다.

    Args:
        user_id: 초안 주인.
        now: 만료 기준 시각(UTC naive). 생략하면 현재.

    Returns:
        ``Query.filter`` 에 펼쳐 넣을 조건 튜플.
    """
    threshold = now if now is not None else now_utc_naive()
    return (
        OrderDraft.user_id == user_id,
        OrderDraft.order_id.is_(None),
        or_(OrderDraft.expires_at > threshold, has_send_history_clause()),
    )


def count_open_drafts(db: Session, user_id: int, *, now: datetime.datetime | None = None) -> int:
    """:func:`list_open_drafts` 와 같은 조건의 건수 — 홈이 초안 띠를 첫 그림에 그릴지 정한다.

    목록(이름·주소·단계)은 여전히 그린 뒤 API 로 받는다. 첫 그림에는 "있다 · 몇 건"만 있으면 띠가
    늦게 끼어들어 아래 단추를 밀지 않는다. 색인 ``uq_order_drafts_user_key`` 의
    앞 칸(user_id)을 타는 COUNT 1문이다.

    Args:
        db: 조회 세션.
        user_id: 초안 주인.
        now: 만료 기준 시각(UTC naive). 생략하면 현재.

    Returns:
        열린 초안 수(목록 상한 20 과 같게 자른다 — 띠 문구가 목록 줄 수와 어긋나지 않게).
    """
    total = db.query(OrderDraft.id).filter(*_open_draft_conditions(user_id, now)).count()
    return min(int(total), 20)


def draft_to_api_dict(row: OrderDraft) -> dict[str, Any]:
    """Serialize OrderDraft row for GET responses."""
    return {
        "draft_key": row.draft_key,
        "step": row.step,
        "payload": row.payload if isinstance(row.payload, dict) else {},
        "schema_version": row.schema_version,
        "updated_at": format_updated_at(row.updated_at),
        "order_id": row.order_id,
    }


def _is_user_key_unique_violation(exc: IntegrityError) -> bool:
    """True when flush hit uq_order_drafts_user_key (PG name or SQLite columns)."""
    raw = str(getattr(exc, "orig", None) or exc).lower()
    if "uq_order_drafts_user_key" in raw:
        return True
    return "unique" in raw and "draft_key" in raw


def _apply_draft_fields(
    row: OrderDraft,
    *,
    step: int,
    validated: dict[str, Any],
    now: datetime.datetime,
    draft_key: str,
    order_id: int | None,
) -> None:
    """Write upsert fields onto an existing OrderDraft row."""
    row.step = step
    row.payload = validated
    row.schema_version = int(validated.get("schema_version") or 1)
    row.updated_at = now
    row.expires_at = _expires_at_for_key(draft_key, now)
    if order_id is not None:
        row.order_id = order_id


def _check_not_stale(
    row: OrderDraft, validated: dict[str, Any], if_match: str | None, late: bool
) -> None:
    """저장된 행을 덮어도 되는지 본다.

    답이 화면에 닿지 못해 똑같은 내용이 다시 오면 충돌이 아니므로 행을 고치지 않고
    ``OrderDraftUnchanged`` 를 낸다. 표식(If-Match)이 다르거나, 늦게 온 저장에 표식이 아예 없는데
    내용까지 다르면 ``OrderDraftConflictError`` 를 낸다.
    """
    expected = parse_updated_at(if_match)
    stale = late and not if_match
    if expected is not None and row.updated_at:
        stale = row.updated_at.replace(microsecond=0) != expected.replace(microsecond=0)
    if not stale and not late:
        return
    if row.payload == validated:
        raise OrderDraftUnchanged(draft_to_api_dict(row))
    if stale:
        raise OrderDraftConflictError(draft_to_api_dict(row))


def _flush_changed(db: Session, key: str) -> None:
    """고친 초안을 DB 로 보낸다. 바로 그때 [등록]이나 [삭제]가 초안을 지웠으면 없어진 초안으로 답한다."""
    try:
        db.flush()
    except StaleDataError as exc:
        raise OrderDraftNotFoundError(key) from exc


def _insert_or_recover_draft(
    db: Session,
    *,
    user_id: int,
    key: str,
    step: int,
    validated: dict[str, Any],
    now: datetime.datetime,
    order_id: int | None,
    late: bool = False,
) -> OrderDraft:
    """INSERT a draft; on (user_id, draft_key) race, UPDATE the winner row."""
    row = OrderDraft(
        user_id=user_id,
        order_id=order_id,
        draft_key=key,
        step=step,
        payload=validated,
        schema_version=int(validated.get("schema_version") or 1),
        expires_at=_expires_at_for_key(key, now),
    )
    try:
        with db.begin_nested():
            db.add(row)
            db.flush()
    except IntegrityError as exc:
        if not _is_user_key_unique_violation(exc):
            raise
        if row in db:
            db.expunge(row)
        raced = get_draft(db, user_id, key)
        if raced is None:
            raise
        if late:
            _check_not_stale(raced, validated, None, late)
        _apply_draft_fields(
            raced, step=step, validated=validated, now=now, draft_key=key, order_id=order_id
        )
        _flush_changed(db, key)
        return raced
    return row


def _create_missing_draft(
    db: Session,
    *,
    user_id: int,
    key: str,
    step: int,
    validated: dict[str, Any],
    now: datetime.datetime,
    order_id: int | None,
    if_match: str | None,
    late: bool,
) -> OrderDraft | None:
    """고칠 행이 없을 때 새로 만든다.

    값이 하나도 없는 payload 면 만들지 않고 ``None`` 을 돌려준다(마법사를 열었다 닫기만 해도
    빈 초안 행이 생기지 않게). 표식(If-Match)을 들고 늦게 온 저장이면 고치려던 초안이 그사이
    등록되거나 버려진 것이라 되살리지 않고 ``OrderDraftNotFoundError`` 를 낸다.
    """
    if late and if_match:
        raise OrderDraftNotFoundError(key)
    if is_blank_draft_data(validated.get("data"), today_kst=get_today_kst().strftime("%Y-%m-%d")):
        return None

    return _insert_or_recover_draft(
        db,
        user_id=user_id,
        key=key,
        step=step,
        validated=validated,
        now=now,
        order_id=order_id,
        late=late,
    )


def upsert_draft(
    db: Session,
    *,
    user_id: int,
    draft_key: str,
    step: int,
    payload: dict[str, Any],
    if_match: str | None = None,
    order_id: int | None = None,
    late: bool = False,
) -> OrderDraft | None:
    """Create or update draft with optional optimistic concurrency (If-Match).

    Concurrent first-saves of the same key (iOS keepalive overlap, two web
    workers) can miss the SELECT and both INSERT. UniqueViolation is absorbed
    as an UPDATE of the winner row — last write wins, same as a later autosave.

    행이 없으면 :func:`_create_missing_draft` 가 만든다. 행이 이미 있으면 빈 payload 라도
    고친다(사용자가 일부러 다 지운 것일 수 있다). ``late`` 는 끊긴 동안 기기에 남았다가 늦게 온
    저장이며, 이미 있는 초안을 덮어도 되는지는 :func:`_check_not_stale` 이 가린다.
    """
    key = draft_key.strip()
    if not key:
        raise ValueError("draft_key required")

    validated = validate_draft_payload(payload)
    validated["step"] = step
    now = datetime.datetime.now()

    existing = get_draft(db, user_id, key)
    if existing is None:
        return _create_missing_draft(
            db, user_id=user_id, key=key, step=step, validated=validated, now=now,
            order_id=order_id, if_match=if_match, late=late,
        )
    _check_not_stale(existing, validated, if_match, late)
    _apply_draft_fields(
        existing, step=step, validated=validated, now=now, draft_key=key, order_id=order_id
    )
    _flush_changed(db, key)
    return existing


def record_draft_send(
    db: Session,
    *,
    draft_key: str,
    user_id: int,
    kind: str,
    entry: dict[str, Any],
) -> None:
    """초안 발송 이력 1건을 ``OrderDraft.send_history[kind]`` 에 굳힌다(서버 전용 쓰기).

    ``entry`` 는 주문 ``structured_data`` 의 정본 이력 모양 그대로 넣는다 — 승계(submit)가
    무변환 복사이기 때문이다. 커밋은 호출자 몫(flush 까지만 한다).

    Args:
        db: 활성 세션.
        draft_key: 초안 키.
        user_id: 초안 소유자. 다른 사용자의 초안에는 절대 쓰지 않는다.
        kind: :data:`SEND_KIND_ALIMTALK` 또는 :data:`SEND_KIND_CHANNEL_MEASURE`.
        entry: 이력 dict(깊은 복사해서 저장한다).

    Raises:
        ValueError: 허용되지 않은 ``kind`` 이거나 ``entry`` 가 dict 가 아닐 때.
        OrderDraftNotFoundError: 그 사용자 소유의 초안이 없을 때.
    """
    if kind not in _SEND_KINDS:
        raise ValueError(f"unsupported send kind: {kind!r}")
    if not isinstance(entry, dict):
        raise ValueError("entry must be an object")

    row = get_draft(db, user_id, draft_key)
    if row is None:
        raise OrderDraftNotFoundError(draft_key)

    history = copy.deepcopy(row.send_history) if isinstance(row.send_history, dict) else {}
    history[kind] = copy.deepcopy(entry)
    # updated_at 은 클라이언트가 들고 있는 If-Match 토큰이다. 이 서버 전용 쓰기가
    # onupdate 로 토큰을 흔들면 사용자가 손도 대지 않은 다음 autosave 가 409 로 튕긴다.
    # SQLAlchemy 는 값이 그대로인 속성을 SET 절에서 빼므로 "같은 값 재대입"으로는
    # onupdate 를 못 막는다 — flush 뒤 값이 밀렸으면 옛 값으로 되돌린다(그때는 값이
    # 달라서 SET 절에 실리고, 명시 값이 있으면 onupdate 는 적용되지 않는다).
    preserved_updated_at = row.updated_at
    row.send_history = history
    flag_modified(row, "send_history")
    db.flush()
    if row.updated_at != preserved_updated_at:
        row.updated_at = preserved_updated_at
        db.flush()


def write_draft_send_history_meta(
    db: Session, row: OrderDraft, *, key: str, value: dict[str, Any]
) -> None:
    """발송 이력 열에 발송이 아닌 부가 표시(예: 미등록 알림을 보냈다는 표시)를 굳힌다.

    :func:`record_draft_send` 와 같은 이유로 ``updated_at`` 을 지킨다 — 서버 전용 쓰기가
    If-Match 토큰을 흔들면 사용자의 다음 autosave 가 409 로 튕긴다. 발송 종류 키
    (:data:`_SEND_KINDS`)는 이 함수로 쓰지 않는다(발송 기록은 :func:`record_draft_send` 몫).

    Args:
        db: 활성 세션(flush 까지만, 커밋은 호출자).
        row: 대상 초안 행.
        key: 부가 표시 키.
        value: 저장할 dict(깊은 복사).

    Raises:
        ValueError: ``key`` 가 발송 종류 키이거나 ``value`` 가 dict 가 아닐 때.
    """
    if key in _SEND_KINDS:
        raise ValueError(f"send kind must be written by record_draft_send: {key!r}")
    if not isinstance(value, dict):
        raise ValueError("value must be an object")
    history = copy.deepcopy(row.send_history) if isinstance(row.send_history, dict) else {}
    history[key] = copy.deepcopy(value)
    preserved_updated_at = row.updated_at
    row.send_history = history
    flag_modified(row, "send_history")
    db.flush()
    if row.updated_at != preserved_updated_at:
        row.updated_at = preserved_updated_at
        db.flush()


def get_draft_send_history(
    db: Session,
    *,
    draft_key: str,
    user_id: int,
) -> dict[str, Any]:
    """``{kind: entry}`` 를 반환한다. 초안이 없거나 남의 것이면 ``{}``.

    Args:
        db: 활성 세션.
        draft_key: 초안 키.
        user_id: 초안 소유자.

    Returns:
        발송 이력 dict(호출자가 마음대로 고쳐도 되도록 깊은 복사본).
    """
    row = get_draft(db, user_id, draft_key)
    if row is None or not isinstance(row.send_history, dict):
        return {}
    return copy.deepcopy(row.send_history)
