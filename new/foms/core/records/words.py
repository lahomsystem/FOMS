"""기록 한 줄을 사람이 읽는 글로 바꾼다."""

from __future__ import annotations

import ast
import json
import re
from typing import Any, Iterable, Mapping

from foms.core.records.labels import action_label, field_label
from foms.services.notifications.drawing_order_change import format_value_for_display
from foms.services.orders.as_availability import AS_AVAILABILITY_DAY_LABELS, AS_AVAILABILITY_TIME_LABELS
from foms.services.orders.status_constants import CABINET_STATUS, STATUS
from foms.services.orders.structured_diff import strip_markup

#: 값이 ``SHIPPED`` 같은 영문 이름으로 저장되는 칸과 그 한글 이름표. 업무 코드가 쓰는 표를 그대로 쓴다.
#: 표에 없는 값은 저장된 그대로 보여 준다.
_CODE_LABEL_MAPS: dict[str, Mapping[str, str]] = {
    "status": STATUS,
    "cabinet_status": CABINET_STATUS,
}

#: 직원이 켜고 끄는 칸. '예 · 아니오' 대신 '완료 · 해제'로 적는다.
#: ``is_regional`` 은 끝낸 일이 아니라 주문의 갈래라 넣지 않는다.
_CHECKLIST_FIELDS = frozenset({
    "measurement_completed",
    "regional_sales_order_upload",
    "regional_blueprint_sent",
    "regional_order_upload",
    "regional_cargo_sent",
    "regional_construction_info_sent",
    "is_self_measurement",
    "is_cabinet",
})

#: 비어 있다고 보는 값(소문자로 견준다).
_EMPTY_TOKENS = frozenset({"", "none", "null", "-"})

#: 있던 값을 비웠을 때 적는 글.
_EMPTY_DISPLAY = "(지움)"

#: 바뀌기 전부터 값이 없었을 때 적는 글.
_EMPTY_BEFORE_DISPLAY = "(없음)"

#: 빈 칸만 든 묶음이 저장돼 있을 때 적는 글. JSON 이 화면에 그대로 뜨지 않게 한다.
_EMPTY_CONTENT_DISPLAY = "(내용 없음)"

#: AS 내용처럼 긴 글은 이 글자 수까지만 보여 준다.
_LONG_TEXT_LIMIT = 60

#: 예전에 문장으로만 남긴 기록에서 칸과 값을 다시 읽는다.
#: 예) ``지방 주문 #4336의 'regional_blueprint_sent' 상태를 'True'(으)로 변경``
_LEGACY_FIELD_CHANGE_RE = re.compile(
    r"^(?P<prefix>지방 주문|자가실측 주문|자가실측|주문)\s*#(?P<order_id>\d+)의\s*"
    r"'(?P<field>[^']+)'\s*(?:필드|상태)를\s*'(?P<value>.*)'\(으\)로 변경$",
    re.S,
)

#: 예전에 문장으로만 남긴 상태 변경. 예) ``자가실측 주문 #4679 상태 변경: 'MEASURE' → 'SHIPPED_PENDING'``
#: · ``주문 #4183 휴지통 이동 (bulk): MEASURE → DELETED``
_LEGACY_STATUS_CHANGE_RE = re.compile(
    r"^(?P<prefix>지방 주문|자가실측 주문|자가실측|주문)\s*#(?P<order_id>\d+)\s*"
    r"(?P<verb>상태 변경|휴지통 이동(?:\s*\(bulk\))?)\s*:\s*"
    r"'?(?P<before>[^'→]*?)'?\s*→\s*'?(?P<after>[^']*?)'?$"
)

#: 문장 안의 주문 번호. ``사용자 #58 삭제`` 의 58 을 주문으로 잘못 읽지 않게 앞에 '주문'이 있어야 한다.
_ORDER_MENTION_RE = re.compile(r"(?P<label>지방 주문|자가실측 주문|자가실측|주문)\s*#(?P<order_id>\d+)")


def _summarize_text(value: Any) -> str:
    """태그를 걷고, 길면 앞부분만 남긴다."""
    text = str(value).strip()
    if "<" in text and ">" in text:
        text = strip_markup(text)
    if len(text) > _LONG_TEXT_LIMIT:
        return f"{text[:_LONG_TEXT_LIMIT]}…"
    return text


def _format_availability(value: Any) -> str | None:
    """AS 방문 가능 시간 묶음(또는 그것을 글로 적은 것)을 ``평일 · 오전`` 꼴로 적는다. 읽지 못하면 ``None``."""
    data = value
    if isinstance(data, str):
        text = data.strip()
        if not (text.startswith("{") and text.endswith("}")):
            return None
        try:
            data = ast.literal_eval(text)
        except (ValueError, SyntaxError):
            return None
    if not isinstance(data, Mapping):
        return None

    parts = [
        AS_AVAILABILITY_DAY_LABELS.get(str(data.get("days")), None),
        AS_AVAILABILITY_TIME_LABELS.get(str(data.get("time")), None),
    ]
    shown = [p for p in parts if p]
    note = str(data.get("note") or "").strip()
    if note:
        shown.append(note)
    return " · ".join(shown) if shown else None


def _format_structured_text(text: str) -> str:
    """JSON 으로 저장된 묶음과 목록을 사람이 읽는 글로 바꾼다. JSON 이 아니면 빈 글.

    저장할 때 길이 제한에 걸려 뒤가 잘린 것은 온전한 데까지만 읽고, 잘렸다는 뜻으로 ``…`` 를 붙인다.
    """
    if not (text.startswith("{") or text.startswith("[")):
        return ""
    try:
        parsed = json.loads(text)
    except (TypeError, ValueError):
        salvaged = _salvage_clipped_json(text)
        if salvaged is None:
            return ""
        rendered = format_value_for_display(salvaged).strip()
        return f"{rendered} …" if rendered else _EMPTY_CONTENT_DISPLAY
    return format_value_for_display(parsed).strip() or _EMPTY_CONTENT_DISPLAY


def _salvage_clipped_json(text: str) -> Any | None:
    """뒤가 잘린 JSON 을 온전한 마지막 항목까지만 읽는다. 하나도 읽지 못하면 ``None``."""
    closer = "}" if text.startswith("{") else "]"
    body = text.rstrip("…").rstrip()
    cut = body.rfind(",")
    while cut > 0:
        try:
            return json.loads(body[:cut] + closer)
        except (TypeError, ValueError):
            cut = body.rfind(",", 0, cut)
    return None


def _yes_or_no(value: Any) -> bool | None:
    """참 · 거짓이거나 그것을 글로 적은 값이면 참 · 거짓을, 아니면 ``None`` 을 돌려준다."""
    if isinstance(value, bool):
        return value
    word = str(value).strip().lower()
    return word == "true" if word in ("true", "false") else None


def format_value(field: str | None, value: Any) -> str:
    """저장된 값을 사람이 읽는 글로 바꾼다. ``field`` 는 그 값이 든 칸이고, 모르면 ``None``."""
    if value is None:
        return _EMPTY_DISPLAY

    truthy = _yes_or_no(value)
    if truthy is not None:
        if field in _CHECKLIST_FIELDS:
            return "완료" if truthy else "해제"
        return "예" if truthy else "아니오"

    text = str(value).strip()
    if text.lower() in _EMPTY_TOKENS:
        return _EMPTY_DISPLAY

    if field == "as_visit_availability":
        formatted = _format_availability(value)
        if formatted:
            return formatted

    codes = _CODE_LABEL_MAPS.get(field or "")
    if codes is not None:
        return codes.get(text, text)

    structured = _format_structured_text(text)
    if structured:
        return _summarize_text(structured)

    return _summarize_text(text) or _EMPTY_DISPLAY


def order_label(
    order_id: int | str,
    *,
    customer_name: str | None = None,
    order_type: str | None = None,
) -> str:
    """``지방 주문 #4183 (홍길동)`` 처럼 어느 주문인지 적는다.

    이름을 모르면 번호만 적는다. ``order_type`` 은 맨 앞에 적는 말이고, 없으면 '주문'이다.
    """
    head = (order_type or "주문").strip() or "주문"
    name = (customer_name or "").strip()
    return f"{head} #{order_id} ({name})" if name else f"{head} #{order_id}"


def describe_field_change(
    *,
    order_id: int | str,
    field: str,
    after: Any,
    before: Any = None,
    has_before: bool = False,
    customer_name: str | None = None,
    order_type: str | None = None,
) -> str:
    """주문의 칸 하나가 바뀐 것을 ``지방 주문 #4183 (홍길동) — 시공정보 발송: 완료로 표시`` 꼴로 적는다.

    바뀌기 전 값을 알면(``has_before``) ``이전 → 이후`` 로 적는다.
    """
    head = order_label(order_id, customer_name=customer_name, order_type=order_type)
    label = field_label(field)
    after_text = format_value(field, after)

    if has_before:
        before_text = format_value(field, before)
        # 없던 값을 지운 것은 바뀐 것이 아니므로 화살표를 넣지 않는다.
        both_empty = before_text == _EMPTY_DISPLAY and after_text == _EMPTY_DISPLAY
        if before_text == _EMPTY_DISPLAY:
            before_text = _EMPTY_BEFORE_DISPLAY
        if not both_empty and before_text != after_text:
            return f"{head} — {label}: {before_text} → {after_text}"
    if field in _CHECKLIST_FIELDS:
        return f"{head} — {label}: {after_text}로 표시"
    return f"{head} — {label}: {after_text}"


def describe_action(
    action: str,
    *,
    target_label: str | None = None,
    note: str | None = None,
) -> str:
    """주문이 아닌 것(채팅방 · 단가표 · 견적)에 한 일을 ``단가표 '상판' — 단가표 항목 저장`` 꼴로 적는다.

    주문에 한 일은 :func:`describe_order_action` 이 적는다.
    """
    label = action_label(action)
    head = (target_label or "").strip()
    line = f"{head} — {label}" if head else label
    tail = _summarize_text(note) if note else ""
    return f"{line}: {tail}" if tail else line


def describe_order_action(
    *,
    order_id: int | str,
    action: str,
    customer_name: str | None = None,
    order_type: str | None = None,
    note: str | None = None,
) -> str:
    """주문에 한 일을 ``주문 #4109 (홍길동) — 시공 완료`` 꼴로 적는다.

    값이 바뀐 것은 :func:`describe_field_change` 가 적는다. ``note`` 는 뒤에 붙이는 짧은 덧붙임이다.
    """
    head = order_label(order_id, customer_name=customer_name, order_type=order_type)
    label = action_label(action)
    tail = _summarize_text(note) if note else ""
    return f"{head} — {label}: {tail}" if tail else f"{head} — {label}"


def extract_order_ids(message: str | None) -> list[int]:
    """문장에 나온 주문 번호를 나온 차례대로, 겹치지 않게 뽑는다."""
    if not message:
        return []
    seen: dict[int, None] = {}
    for match in _ORDER_MENTION_RE.finditer(message):
        seen.setdefault(int(match.group("order_id")), None)
    return list(seen)


def _annotate_order_mentions(message: str, customer_names: Mapping[int, str]) -> str:
    """문장 속 주문 번호 뒤에 고객 이름을 붙인다. 이미 괄호가 붙어 있으면 그대로 둔다."""

    def _repl(match: re.Match[str]) -> str:
        order_id = int(match.group("order_id"))
        name = (customer_names.get(order_id) or "").strip()
        if not name:
            return match.group(0)
        tail = message[match.end():]
        if tail.lstrip().startswith("("):
            return match.group(0)
        return f"{match.group(0)} ({name})"

    return _ORDER_MENTION_RE.sub(_repl, message)


def humanize_message(message: str | None, customer_names: Mapping[int, str] | None = None) -> str:
    """저장된 기록 문장을 화면에 보일 글로 바꾼다.

    예전에 문장으로만 남긴 기록은 다시 적을 수 없어, 읽을 때 지금의 꼴로 바꾼다. 알아보지 못한 문장은
    주문 번호 뒤에 고객 이름만 붙인다. ``customer_names`` 는 주문 번호마다의 고객 이름이다.
    """
    if not message:
        return ""
    names = customer_names or {}

    text = message.strip()

    status_match = _LEGACY_STATUS_CHANGE_RE.match(text)
    if status_match:
        order_id = int(status_match.group("order_id"))
        head = order_label(
            order_id,
            customer_name=names.get(order_id),
            order_type=status_match.group("prefix"),
        )
        verb = "휴지통으로 이동" if "휴지통" in status_match.group("verb") else "상태"
        after = format_value("status", status_match.group("after"))
        raw_before = status_match.group("before").strip()
        if not raw_before:
            # 바뀌기 전 상태를 남기지 않은 기록이다. '(지움)'으로 적으면 사실과 다르다.
            return f"{head} — {verb}: {after}"
        return f"{head} — {verb}: {format_value('status', raw_before)} → {after}"

    match = _LEGACY_FIELD_CHANGE_RE.match(text)
    if match:
        order_id = int(match.group("order_id"))
        return describe_field_change(
            order_id=order_id,
            field=match.group("field"),
            after=match.group("value"),
            customer_name=names.get(order_id),
            order_type=match.group("prefix"),
        )

    return _annotate_order_mentions(message, names)


def collect_order_ids(messages: Iterable[str | None]) -> list[int]:
    """여러 문장에 나온 주문 번호를 겹치지 않게 모은다. 고객 이름을 한 번에 찾을 때 쓴다."""
    seen: dict[int, None] = {}
    for message in messages:
        for order_id in extract_order_ids(message):
            seen.setdefault(order_id, None)
    return list(seen)
