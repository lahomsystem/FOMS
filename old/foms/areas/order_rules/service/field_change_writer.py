"""바뀐 칸을 바뀐 내역에 적는다."""

from __future__ import annotations

import logging
import re
from typing import Any, Iterable, Mapping

from foms.areas.order_rules.service.diff_values import normalize_for_ledger
from models import OrderFieldChange

logger = logging.getLogger("foms.services.orders.order_field_change_writer")  # 운영 기록에 남는 이름을 옛것과 같게 둔다

#: ``items.2.price`` / ``items.2`` 분해용(경로 문법은 structured_diff 가 만든 것과 같다).
_ITEM_PATH_RE = re.compile(r"^items\.(?P<index>\d+)(?:\.(?P<field>[A-Za-z0-9_]+))?$")

#: 컬럼 길이 상한(마이그레이션 ``orderdiff_01`` 과 같은 값). 여기서 잘라 두면 감사 쓰기가
#: 길이 초과로 실패해 **저장 트랜잭션을 죽이는 일**이 없다.
_PATH_LIMIT = 120
_NAME_LIMIT = 120
_UID_LIMIT = 36


def path_template_of(path: str) -> str:
    """품목 인덱스를 지운 질의 키를 만든다.

    ``items.2.price`` → ``items.*.price``. 품목 번호와 무관하게 "단가가 바뀐 것 전부"를
    인덱스 동등 비교로 물을 수 있게 하는 것이 목적이다(원본 경로는 ``path`` 에 남는다).

    :param path: 원본 점 경로.
    :return: 질의용 경로 템플릿(품목이 아니면 원본 그대로).
    """
    match = _ITEM_PATH_RE.match(path or "")
    if not match:
        return path or ""
    field = match.group("field")
    return f"items.*.{field}" if field else "items.*"


def _item_index_of(path: str) -> int | None:
    """품목 경로의 인덱스를 꺼낸다(스칼라 경로면 ``None``).

    :param path: 원본 점 경로.
    :return: 품목 인덱스 또는 ``None``.
    """
    match = _ITEM_PATH_RE.match(path or "")
    return int(match.group("index")) if match else None


def _text(value: Any) -> str | None:
    """기록에 담을 글로 바꾼다(비어 있으면 ``None``).

    :param value: 견주기가 만든 값(글 · 참거짓 · ``None``).
    :return: 글 또는 ``None``.
    """
    if value is None:
        return None
    return value if isinstance(value, str) else str(value)


def ledger_text(value: Any, path: str) -> str | None:
    """문서의 값이 기록에 어떤 글로 남는지 만든다.

    되돌리기가 "지금 값이 기록의 ``after_value`` 와 같은가"를 볼 때 쓴다. 저장할 때와 같은 함수를 거쳐야 적는
    꼴만 다른 것을 바뀐 것으로 잘못 보지 않는다.

    :param value: ``structured_data`` 에서 읽은 값 그대로.
    :param path: 그 값의 자리(점으로 이은 이름).
    :return: 기록에 남는 글(빈값이면 ``None``).
    """
    return _text(normalize_for_ledger(value, path))


def build_change_rows(
    changes: Iterable[Mapping[str, Any]],
    *,
    order_id: int,
    actor_user_id: int | None,
    change_set_id: str,
) -> list[OrderFieldChange]:
    """변경 목록을 기록 줄로 만든다. DB 는 읽지 않는다.

    :param changes: ``diff_structured`` 가 돌려준 ``changes``.
    :param order_id: 주문 번호.
    :param actor_user_id: 바꾼 사람의 번호(없으면 ``None``).
    :param change_set_id: 저장 한 번을 묶는 번호(``detail['change_set']`` 과 같은 값).
    :return: 저장할 ``OrderFieldChange`` 목록.
    """
    rows: list[OrderFieldChange] = []
    for change in changes:
        if not isinstance(change, Mapping):
            continue
        path = str(change.get("path") or "")[:_PATH_LIMIT]
        if not path:
            continue
        item_name = change.get("item")
        item_uid = change.get("uid")
        rows.append(OrderFieldChange(
            change_set_id=change_set_id,
            order_id=int(order_id),
            path=path,
            path_template=path_template_of(path)[:_PATH_LIMIT],
            item_index=_item_index_of(path),
            # 품목 자리는 저장할 때마다 바뀔 수 있어, 품목의 이력은 이 값으로 찾는다.
            item_uid=(str(item_uid)[:_UID_LIMIT] if item_uid else None),
            item_name=(str(item_name)[:_NAME_LIMIT] if item_name else None),
            op=str(change.get("op") or "set")[:8],
            before_value=_text(change.get("before")),
            after_value=_text(change.get("after")),
            actor_user_id=actor_user_id,
        ))
    return rows


def record_field_changes(
    session: Any,
    changes: Iterable[Mapping[str, Any]],
    *,
    order_id: int,
    actor_user_id: int | None,
    change_set_id: str,
) -> int:
    """바뀐 기록을 **주문 저장과 함께** 넣는다.

    기록하다 난 오류로 주문 저장이 실패하면 안 되므로 줄을 만들다 난 오류는 로그만 남기고 넘어간다. 너무 긴 값은
    :func:`build_change_rows` 가 미리 잘라 만든다.

    :param session: 주문을 저장하는 세션. 커밋은 부르는 쪽이 한다.
    :param changes: ``diff_structured`` 가 돌려준 ``changes`` 전부.
    :param order_id: 주문 번호.
    :param actor_user_id: 바꾼 사람의 번호.
    :param change_set_id: 저장 한 번을 묶는 번호.
    :return: 넣은 줄 수(실패하면 0).
    """
    try:
        rows = build_change_rows(
            changes,
            order_id=order_id,
            actor_user_id=actor_user_id,
            change_set_id=change_set_id,
        )
        if not rows:
            return 0
        session.add_all(rows)
        return len(rows)
    except Exception:
        logger.warning(
            "[ORDER-DIFF] 변경 원장 기록 실패: order=%s change_set=%s",
            order_id, change_set_id, exc_info=True,
        )
        return 0
