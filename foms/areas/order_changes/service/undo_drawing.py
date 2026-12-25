"""도면 담당자를 바꾼 일을 되돌린다."""

from __future__ import annotations

from typing import Any

from foms.areas.order_changes.queries.history import users_by_ids
from foms.areas.order_changes.queries.undo import working_users_by_ids, working_users_by_names


class CompensationRejected(Exception):
    """그대로 되돌리면 안 되는 일이다. 이를테면 그 뒤에 값이 또 바뀌었다.

    Attributes:
        message: 화면에 보일 글.
        status_code: 답의 번호. 따로 주지 않으면 409.
    """

    def __init__(self, message: str, status_code: int = 409) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _split_names(value: object) -> "list[str]":
    """쉼표로 이어 적은 이름을 하나씩 나눈다. 빈칸과 'None' 은 버린다."""
    if not isinstance(value, str):
        return []
    return [x.strip() for x in value.split(',') if x.strip() and x.strip().lower() != 'none']


def _current_drawing_ids(sd: dict) -> "list[int]":
    """주문에 지금 적힌 도면 담당자의 직원 번호를 읽는다. 숫자가 아닌 것은 버린다."""
    assignments = sd.get('assignments') if isinstance(sd.get('assignments'), dict) else {}
    ids = assignments.get('drawing_assignee_user_ids')
    return [int(x) for x in ids if str(x).isdigit()] if isinstance(ids, list) else []


def _compensate_drawing_assignee(db: Any, sd: dict, payload: dict) -> dict:
    """도면 담당자를 바꾸기 전 사람으로 되돌린다. 고치는 칸은 여기 적힌 것뿐이고 요청이 고를 수 없다.

    Args:
        db: 요청의 DB 세션.
        sd: 고칠 주문 내용의 사본. 저장은 부른 쪽이 한다.
        payload: 되돌릴 일에 적힌 내용(before_ids · after_ids · before · after).

    Returns:
        되돌린 기록에 적을 값(target · reverted_value · event_before · event_after).

    Raises:
        CompensationRejected: 그 뒤에 담당자가 또 바뀌어 되돌릴 수 없을 때.
    """
    _refuse_if_changed_again(db, sorted(_current_drawing_ids(sd)), payload)
    before_ids = _people_before(db, payload)
    _write_drawing_people(db, sd, before_ids)
    return {
        'target': 'assignments.drawing_assignee_user_ids',
        'reverted_value': before_ids,
        'event_before': payload.get('after'),
        'event_after': payload.get('before'),
    }


def _refuse_if_changed_again(db: Any, current_ids: list[int], payload: dict) -> None:
    """지금 담당자가 그때 바꾼 사람과 다르면 거절한다. 번호가 없는 옛 기록은 이름으로 견준다."""
    after_ids = payload.get('after_ids')
    current: list[Any] = current_ids
    expected: list[Any]
    if isinstance(after_ids, list):
        expected = sorted(int(x) for x in after_ids if str(x).isdigit())
    else:
        expected = sorted(_split_names(payload.get('after')))
        if not expected:
            return
        current = sorted(u.name for u in users_by_ids(db, current_ids) if u.name)
    if current != expected:
        raise CompensationRejected(
            f'현재 값({current})이 예상 값({expected})과 다릅니다. '
            '이미 다른 변경이 발생했을 수 있습니다.'
        )


def _people_before(db: Any, payload: dict) -> list[int]:
    """바꾸기 전 담당자의 직원 번호를 찾는다. 번호가 없는 옛 기록은 이름으로 찾는다."""
    before_ids = payload.get('before_ids')
    if not isinstance(before_ids, list):
        before_ids = [u.id for u in working_users_by_names(db, _split_names(payload.get('before')))]
    return [int(x) for x in before_ids if str(x).isdigit()]


def _write_drawing_people(db: Any, sd: dict, user_ids: list[int]) -> None:
    """담당자 번호를 적고, 그 번호에서 나오는 이름 칸 둘도 함께 맞춘다."""
    assignments = sd.get('assignments') if isinstance(sd.get('assignments'), dict) else {}
    assignments['drawing_assignee_user_ids'] = user_ids
    sd['assignments'] = assignments

    people = working_users_by_ids(db, user_ids)
    sd['drawing_assignees'] = [{'id': u.id, 'name': u.name, 'team': u.team} for u in people]
    shipment = sd.get('shipment') if isinstance(sd.get('shipment'), dict) else {}
    shipment['drawing_managers'] = [u.name for u in people if u.name]
    sd['shipment'] = shipment
