"""바꾼 까닭이 꼭 있어야 하는지 가리고 적는다."""

from __future__ import annotations

import datetime
import logging
import re
from typing import Any, Iterable, Mapping

from foms.areas.order_changes.queries import reasons as reason_queries
from foms.areas.order_rules.service.diff_values import (
    AMOUNT_PATH_TEMPLATES,
    CONFIRMED_STAGES,
    CONSTRUCTION_SCHEDULE_TEMPLATES,
    SENSITIVE_ITEM_TEMPLATE,
    STAGE_TEMPLATES,
)
from foms.areas.order_rules.service.field_change_writer import path_template_of
from foms.services.datetime_kst import now_utc_naive
from models import OrderChangeReason

logger = logging.getLogger("foms.services.orders.change_reason")

#: 금액 변경을 "물어볼 만큼 큰 변경"으로 볼 절대 기준(원). 잔돈 조정까지 사유를 물으면
#: 창이 아무 때나 뜨고, 그러면 직원이 목록에서 아무거나 고른다.
AMOUNT_MATERIAL_ABSOLUTE = 50_000

#: 같은 판정의 상대 기준. 작은 금액에서는 5% 가 5만원보다 먼저 걸린다(둘 중 하나만 넘으면 된다).
AMOUNT_MATERIAL_RATIO = 0.05

#: 사유를 붙일 수 있는 기간. 감사 기록이라 언제까지나 거슬러 적게 두지 않는다 —
#: 한참 뒤에 적는 사유는 기억이 아니라 재구성이다.
REASON_ATTACH_WINDOW = datetime.timedelta(hours=24)

#: 메모를 담는 DB 칸의 길이와 같은 값.
REASON_NOTE_LIMIT = 200

#: 메모가 **필수**인 코드. 나머지는 목록 선택만으로 끝난다.
REASON_OTHER = "other"

#: 화면이 사유를 붙이지 않고 지나간 저장의 집계 키. 사용자가 고를 수 있는 값이 아니다.
REASON_UNSPECIFIED = "unspecified"

#: 사용자가 고르는 사유 코드. 적힌 차례대로 화면에 나온다. 자유 입력이 아니라 목록인 까닭은
#: "입력 오류 정정이 이번 달 몇 건" 같은 물음에 색인으로 바로 답해야 하기 때문이다.
REASON_CODES: tuple[str, ...] = (
    "customer_request",
    "site_condition",
    "input_correction",
    "internal_adjustment",
    REASON_OTHER,
)

#: 표시용 라벨(읽는 시점에만 쓴다).
REASON_LABELS: dict[str, str] = {
    "customer_request": "고객 요청",
    "site_condition": "현장 사정",
    "input_correction": "입력 오류 정정",
    "internal_adjustment": "내부 조정",
    REASON_OTHER: "기타",
    REASON_UNSPECIFIED: "사유 미입력",
}


def reason_label(code: str | None) -> str:
    """사유 코드의 사람 라벨을 돌려준다.

    :param code: 사유 코드(``None`` 이면 미입력으로 본다).
    :return: 라벨 문자열(모르는 코드는 코드 그대로 — 기록을 감추지 않는다).
    """
    if not code:
        return REASON_LABELS[REASON_UNSPECIFIED]
    return REASON_LABELS.get(code, str(code))


def _as_amount(value: Any) -> float | None:
    """바뀐 기록에 실린 금액 글자를 숫자로 읽는다(읽을 수 없으면 ``None``).

    ``"1,300,000"``·``1300000``·``"130만"`` 같은 값이 섞여 들어온다. 숫자로 못 읽는 값은
    비교하지 않고 **변경으로 인정**한다(모르면 묻는 쪽이 안전하다 — 아래 호출부 참고).

    :param value: 기록에 적힌 값.
    :return: 숫자 또는 ``None``.
    """
    if value is None:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    digits = re.sub(r"[^0-9.\-]", "", str(value))
    if digits in ("", "-", ".", "-."):
        return None
    try:
        return float(digits)
    except ValueError:
        return None


def _is_edit_of_existing_value(change: Mapping[str, Any]) -> bool:
    """이미 값이 있던 항목을 **고친** 변경인지 판정한다.

    빈칸을 처음 채우는 것(접수 직후 규격·금액 입력)은 "변경"이 아니라 입력이다. 그때까지
    사유를 물으면 신규 주문 한 건에 사유 창이 여러 번 뜨고, 정작 분쟁이 나는 **재조정**과
    구별되지 않는다.

    :param change: ``diff_structured`` 가 만든 변경 dict.
    :return: 이전 값이 있었으면 ``True``.
    """
    if change.get("op") in ("add", "remove"):
        return change.get("op") == "remove"
    before = change.get("before")
    if before is None:
        return False
    return str(before).strip() != ""


def is_material_amount_change(change: Mapping[str, Any]) -> bool:
    """금액 변경이 사유를 물어야 할 만큼 큰지 판정한다.

    기준은 **절대·상대 둘 중 하나**다: :data:`AMOUNT_MATERIAL_ABSOLUTE` 이상이거나
    이전 값의 :data:`AMOUNT_MATERIAL_RATIO` 이상. 값을 숫자로 못 읽으면 참으로 본다 —
    감사 기록에서 "몰라서 안 물었다"보다 "물었다"가 낫다.

    :param change: ``diff_structured`` 가 만든 변경 dict.
    :return: 사유를 물어야 하면 ``True``.
    """
    before = _as_amount(change.get("before"))
    after = _as_amount(change.get("after"))
    if before is None and after is None:
        return True
    delta = abs((after or 0.0) - (before or 0.0))
    if delta >= AMOUNT_MATERIAL_ABSOLUTE:
        return True
    return bool(before) and delta >= abs(before) * AMOUNT_MATERIAL_RATIO


def is_reason_required(
    changes: Iterable[Mapping[str, Any]],
    *,
    stage: str | None = None,
) -> bool:
    """이 저장이 변경 사유를 물어야 하는지 판정한다.

    묻는 것은 셋이고 규칙이 서로 다르다.

    * 시공 일정 — 고객 컨펌(``CONFIRMED_STAGES``) 뒤에만 묻는다. 접수 · 실측 · 도면 단계의
      시공일은 아직 잡는 중이라 바뀌는 게 정상이다.
    * 금액(``AMOUNT_PATH_TEMPLATES``) — 크게 바뀌어야 묻는다(:func:`is_material_amount_change`).
    * 단계 이동(취소 · 보류 포함).

    제품 세부 내역(규격 · 색상 · 손잡이 · 옵션)과 품목 추가 · 삭제는 기록만 남기고 묻지 않는다.
    자주 고치는 것까지 물으면 창이 너무 자주 떠서 목록에서 아무거나 고르게 된다.

    품목 경로는 번호를 지운 꼴로 견주므로 품목 번호가 밀려도 판정이 같다.

    :param changes: ``diff_structured`` 결과의 ``changes`` 목록.
    :param stage: 저장 후 ``workflow.stage``. 모르면(``None`` · 빈 값) 시공 일정도 묻는다.
    :return: 사유를 물어야 하면 ``True``.
    """
    stage_code = str(stage or "").strip().upper()
    # 빈 값 · 모르는 단계는 확정된 것으로 본다. 못 읽었다는 이유로 기록이 비면 안 된다.
    confirmed = not stage_code or stage_code in CONFIRMED_STAGES
    return any(_change_asks_reason(change or {}, confirmed) for change in changes or ())


def _change_asks_reason(change: Mapping[str, Any], confirmed: bool) -> bool:
    """바뀐 칸 하나가 사유를 물어야 하는 변경인지 본다. ``confirmed`` 는 고객 확정 뒤인지."""
    path = str(change.get("path") or "")
    if not path:
        return False
    template = path_template_of(path)
    # 품목 추가 · 삭제는 기록만 남긴다. 빈칸을 처음 채우는 것은 묻지 않는다.
    if template == SENSITIVE_ITEM_TEMPLATE or not _is_edit_of_existing_value(change):
        return False
    if template in CONSTRUCTION_SCHEDULE_TEMPLATES:
        return confirmed
    if template in AMOUNT_PATH_TEMPLATES and is_material_amount_change(change):
        return True
    return template in STAGE_TEMPLATES


def normalize_reason(code: Any, note: Any) -> tuple[str, str | None]:
    """입력받은 사유를 DB 에 넣을 꼴로 다듬는다.

    :param code: 사유 코드(목록 밖 값은 거부한다 — 집계가 목적이라 자유 코드를 허용하면
        목록으로 받은 뜻이 없다).
    :param note: 메모. ``other`` 일 때만 필수이며 :data:`REASON_NOTE_LIMIT` 자로 자른다.
    :return: ``(code, note)``.
    :raises ValueError: 목록 밖 코드이거나 ``other`` 인데 메모가 비었을 때.
    """
    normalized_code = str(code or "").strip()
    if normalized_code not in REASON_CODES:
        raise ValueError("사유 코드가 올바르지 않습니다.")

    normalized_note = str(note or "").strip()[:REASON_NOTE_LIMIT] or None
    if normalized_code == REASON_OTHER and not normalized_note:
        raise ValueError("기타 사유는 메모를 입력해야 합니다.")
    return normalized_code, normalized_note


class ReasonAttachError(Exception):
    """사유 붙이기 거절 — ``status`` 로 HTTP 코드를 함께 나른다.

    :param message: 사용자에게 보여줄 한글 사유.
    :param status: 응답 상태 코드(404 없음 · 403 권한 · 409 중복 · 410 기간 만료).
    """

    def __init__(self, message: str, status: int) -> None:
        super().__init__(message)
        self.status = status


def attach_reason(
    session: Any,
    *,
    order_id: int,
    change_set_id: str,
    code: str,
    note: str | None,
    actor_user_id: int | None,
    is_admin: bool = False,
) -> OrderChangeReason:
    """저장 한 번(change set)에 사유를 붙인다.

    저장할 때와 달리 여기서는 실패를 넘기지 않는다. 실패했는데 성공한 척하면 화면은
    "기록됐다"고 하는데 기록이 없게 된다. 거절하는 까닭은 그대로 사용자에게 보인다.

    규칙: 이 주문의 저장이어야 하고(404), 본인이 한 저장이어야 하며(403, ADMIN 은 모두),
    ``REASON_ATTACH_WINDOW`` 안이어야 하고(410), 이미 적힌 사유는 덮어쓰지 않는다(409).

    :param session: 부르는 쪽의 트랜잭션 세션(여기서 commit 하지 않는다).
    :param order_id: 대상 주문 id.
    :param change_set_id: 저장 한 번의 묶음 id.
    :param code: 사유 코드(``REASON_CODES``).
    :param note: 메모(``other`` 면 필수).
    :param actor_user_id: 사유를 적는 사람.
    :param is_admin: ADMIN 여부(남의 저장에 대신 적을 수 있다).
    :return: 만들어진 행(세션에 add 된 상태).
    :raises ValueError: 코드 · 메모가 규칙에 안 맞을 때.
    :raises ReasonAttachError: 위 규칙을 어겼을 때.
    """
    normalized_code, normalized_note = normalize_reason(code, note)

    rows = reason_queries.field_changes_of_set(session, str(change_set_id or ""))
    _reject_unless_attachable(
        rows, order_id=order_id, actor_user_id=actor_user_id, is_admin=is_admin,
    )
    if reason_queries.reason_of_set(session, str(change_set_id)) is not None:
        raise ReasonAttachError("이미 사유가 기록된 저장입니다.", 409)

    return _insert_reason(
        session, order_id=order_id, change_set_id=change_set_id,
        code=normalized_code, note=normalized_note, actor_user_id=actor_user_id,
    )


def _reject_unless_attachable(
    rows: list[Any],
    *,
    order_id: int,
    actor_user_id: int | None,
    is_admin: bool,
) -> None:
    """그 저장 기록에 지금 이 사람이 사유를 붙일 수 없으면 거절한다."""
    if not rows or any(row.order_id != int(order_id) for row in rows):
        raise ReasonAttachError("해당 저장 기록을 찾을 수 없습니다.", 404)

    if not is_admin and any(row.actor_user_id != actor_user_id for row in rows):
        raise ReasonAttachError("본인이 저장한 변경에만 사유를 남길 수 있습니다.", 403)

    saved_at = min((row.created_at for row in rows if row.created_at), default=None)
    if saved_at is not None and now_utc_naive() - saved_at > REASON_ATTACH_WINDOW:
        raise ReasonAttachError("사유 입력 기간(24시간)이 지났습니다.", 410)


def _insert_reason(
    session: Any,
    *,
    order_id: int,
    change_set_id: str,
    code: str,
    note: str | None,
    actor_user_id: int | None,
) -> OrderChangeReason:
    """사유 행 1건을 세션에 싣는다(커밋은 호출부 몫).

    :param session: 트랜잭션 세션.
    :param order_id: 대상 주문 id.
    :param change_set_id: 저장·행위 1회 묶음 id.
    :param code: 다듬은 사유 코드.
    :param note: 다듬은 메모.
    :param actor_user_id: 한 사람.
    :return: 만들어진 행.
    """
    reason = OrderChangeReason(
        change_set_id=str(change_set_id),
        order_id=int(order_id),
        reason_code=code,
        reason_note=note,
        actor_user_id=actor_user_id,
    )
    session.add(reason)
    return reason


def record_action_reason(
    session: Any,
    *,
    order_id: int,
    change_set_id: str,
    code: Any,
    note: Any,
    actor_user_id: int | None,
) -> tuple[str, str | None]:
    """저장이 아닌 **행위**(주문 취소 = 휴지통으로 옮기기)의 사유를 남긴다.

    :func:`attach_reason` 과 달리 저장 기록을 확인하지 않는다. 삭제는 바뀐 칸을 남기지 않아
    견줄 ``order_field_changes`` 행이 없다. 대신 부르는 쪽이 그 행위의 묶음 id 를 만들어
    감사 기록(``security_logs.detail['change_set']``)과 같은 값으로 넘긴다.

    사유가 없거나 꼴이 틀리면 ``REASON_UNSPECIFIED`` 로 남긴다. **삭제 자체는 막지 않는다.**
    기록에 실패해도 삭제는 이어진다.

    :param session: 삭제 트랜잭션 세션(여기서 commit 하지 않는다).
    :param order_id: 대상 주문 id.
    :param change_set_id: 행위 묶음 id.
    :param code: 사용자가 고른 사유 코드.
    :param note: 메모(``other`` 면 필수).
    :param actor_user_id: 한 사람.
    :return: 실제로 기록된 ``(code, note)``.
    """
    try:
        normalized_code, normalized_note = normalize_reason(code, note)
    except ValueError:
        normalized_code, normalized_note = REASON_UNSPECIFIED, None
    try:
        _insert_reason(
            session, order_id=order_id, change_set_id=change_set_id,
            code=normalized_code, note=normalized_note, actor_user_id=actor_user_id,
        )
    except Exception:
        logger.warning(
            "[ORDER-REASON] 삭제 사유 기록 실패: order=%s change_set=%s",
            order_id, change_set_id, exc_info=True,
        )
    return normalized_code, normalized_note


def reasons_for_change_sets(session: Any, change_set_ids: Iterable[str]) -> dict[str, dict]:
    """change set 별 사유를 읽기용 dict 로 모은다(이력 탭·감사 화면).

    :param session: 조회 세션.
    :param change_set_ids: 대상 change set id 목록.
    :return: ``{change_set_id: {'code','label','note'}}`` — 사유 없는 묶음은 키가 없다.
    """
    ids = [str(value) for value in change_set_ids if value]
    if not ids:
        return {}
    rows = reason_queries.reasons_of_sets(session, ids)
    return {
        row.change_set_id: {
            'code': row.reason_code,
            'label': reason_label(row.reason_code),
            'note': row.reason_note,
        }
        for row in rows
    }


def reason_stats(session: Any, *, days: int = 30) -> dict[str, Any]:
    """최근 N일의 사유 분포와 **미입력 수**를 센다.

    물어야 했던 저장(감사 기록의 ``detail.reason_required``) 수와 실제로 붙은 사유 수를 함께
    센다. 안 붙은 저장이 많으면 규칙이 잘못됐거나 화면이 불편하다는 뜻이다.

    :param session: 조회 세션.
    :param days: 집계 기간(일).
    :return: ``{'days','since','by_code':[{code,label,count}],'attached','required','skipped'}``.
    """
    since = now_utc_naive() - datetime.timedelta(days=max(int(days), 1))

    rows = reason_queries.reason_counts_since(session, since)
    counts = {code: int(total) for code, total in rows}
    attached = sum(counts.values())
    required = reason_queries.count_saves_asking_reason(session, since) or 0

    return {
        'days': int(days),
        'since': since.isoformat(),
        'by_code': [
            {'code': code, 'label': reason_label(code), 'count': counts.get(code, 0)}
            for code in REASON_CODES
        ],
        'attached': attached,
        'required': int(required),
        # 물었는데 안 붙은 저장. 뒤늦게 적은 사유가 기간을 넘나들 수 있어 0 아래로는 내리지 않는다.
        'skipped': max(0, int(required) - attached),
    }
