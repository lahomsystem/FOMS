"""주문 문서의 값을 견주기 좋게 다듬는다."""

from __future__ import annotations

import json
import re
from typing import Any, NamedTuple

#: 바뀐 것을 기록할 칸. 여기 없는 칸은 기록하지 않는다. 따로 기록하는 값(``shipment.as_log`` 는 AS 진행 기록,
#: ``payment.*_confirmed*`` 는 ``PAYMENT_CONFIRMED``, 도면은 ``drawing_revisions``)은 뺐고, ``totals`` 는
#: 금액이라 넣었다. 값이 긴 현장 특이사항(:data:`SITE_EXTRA_PATH`)과 품목 ``spec_rows`` 는 그대로 실으면
#: 잘리므로, 요약하는 함수가 견줄 값과 보일 값을 따로 만든다.
SCALAR_PATHS: tuple[str, ...] = (
    # --- 일정 ---
    "schedule.measurement.date",
    "schedule.measurement.time",
    "schedule.construction.date",
    "schedule.construction.time",
    "schedule.as_visit.date",
    "schedule.as_visit.time",
    # 고객과 약속한 AS 방문 가능 시간대(평일 · 주말, 오전 · 오후).
    "schedule.as_visit.availability",
    # --- 당사자 ---
    "parties.customer.name",
    "parties.customer.phone",
    # 보조 연락처. 주문을 가져올 때 채우고 폼에는 없다. 기록하지 않으면 사라져도 누가 언제 지웠는지 모른다.
    "parties.customer.phone2",
    # 발주사. 주문한 사람은 아래 buyer 다.
    "parties.orderer.name",
    "parties.orderer.phone",
    "parties.buyer.name",
    "parties.buyer.phone",
    "parties.manager.name",
    # 담당자 여러 명(대표까지 모두). 대표 아닌 사람만 바뀌어도 남는다.
    "parties.manager.names",
    # --- 현장 ---
    "site.address_full",
    "site.address_detail",
    # --- 단계/플래그/배정 ---
    "workflow.stage",
    "flags.urgent",
    "flags.urgent_reason",
    # 다른 회사 시스템으로 맺는 계약(flags.factory2, 실제 2공장과는 다르다). 견적서의 공급자와 입금 계좌를 가르는
    # 값이라 누가 언제 바꿨는지 남긴다.
    "flags.factory2",
    # 해피콜 상태(부재·콜백) — 비고 옆 드롭다운.
    "flags.happy_call",
    "assignments.owner_team",
    "assignments.drawing_assignee_user_ids",
    # --- 금액 ---
    "totals.items_total",
    "totals.deposit_amount",
    "totals.balance_amount",
    "totals.final_amount",
    "totals.discount_amount",
    "totals.free_input_amount",
    "totals.contract_total",
    "totals.shipping_price",
    # --- 결제(확인 행위는 PAYMENT_CONFIRMED action 이 따로 남긴다) ---
    "payment.deposit",
    "payment.discount",
    "payment.free_input",
    "payment.cash_receipt",
    # 잔금 조건을 적는 자유 칸. ``설치 후 현금`` 같은 약속이 적혀 다툼이 나면 자주 찾아보므로 남긴다.
    "payment.balance_note",
    # --- 출고/시공 ---
    "shipment.sales_delivery",
    "shipment.construction_time",
    "shipment.construction_workers",
    "shipment.trip",
    "shipment.as_billing",
    "shipment.as_pending",
    # AS 접수 본문(HTML). ``shipment.as_log`` 는 줄을 더하기만 해서 본문을 **통째로 바꾼** 것은 여기에만 남는다.
    # 바뀌었는지는 HTML 그대로 보고, 기록에 **보일 값**만 태그를 벗긴다(:data:`_MARKUP_TEXT_PATHS`).
    "shipment.as_content",
    # --- 비고(dict 가 아니라 글) ---
    "notes",
)

#: 품목 1건에서 기록할 칸. ``spec_rows`` 는 목록 속 목록이라 칸마다가 아니라 줄 수로 요약한다.
ITEM_FIELDS: tuple[str, ...] = (
    "product_name",
    "price",
    "spec",
    "spec_width",
    "spec_height",
    "spec_depth",
    "color",
    "handle",
    "option_detail",
    "extra_input",
    "misc",
    "internal",
    "measurement_date",
    "construction_date",
    "no_drawing",  # 도면 없음 표시 — True 일 때만 실린다
)

#: 숫자로 맞춰 견줄 칸(``"1,300"`` 과 ``1300`` 을 같게 본다). 모든 칸에 하면 ``"0900"`` 의 앞자리 0 이
#: 없어지므로 금액에만 한다.
NUMERIC_PATH_SUFFIXES: tuple[str, ...] = (".price", ".amount", ".deposit", ".discount")

#: 저장 한 번에 남길 변경 수의 상한. 넘친 것은 버리지 않고 개수(:attr:`DiffResult.truncated`)로 남긴다.
MAX_CHANGES = 40

#: 바꾼 까닭을 물어야 하는 **제품 세부 내역** 칸. 품목 번호와 상관없이 ``path_template_of`` 로 맞춰 견준다.
#:
#: 까닭은 시공일 · 금액 · 제품 세부 · 단계만 묻는다. 모든 칸에 물으면 귀찮아서 아무 값이나 고르게 되고 기록이
#: 쓸모없어진다. 실측일 · AS 방문일 · 연락처 · 주소 · 비고는 묻지 않는다. ``internal`` 은 내부 메모라 뺐고,
#: ``price`` 는 :data:`AMOUNT_PATH_TEMPLATES` 가 금액 크기와 함께 따로 본다.
ITEM_DETAIL_TEMPLATES: frozenset[str] = frozenset({
    "items.*.product_name",
    "items.*.spec",
    "items.*.spec_rows",
    "items.*.spec_width",
    "items.*.spec_height",
    "items.*.spec_depth",
    "items.*.color",
    "items.*.handle",
    "items.*.option_detail",
    "items.*.extra_input",
    "items.*.misc",
})

#: 단계 바꾸기(취소 · 보류 포함). "왜 취소했나"는 다툼이 나면 가장 자주 묻는 것이라 까닭을 묻는다.
#:
#: **주의**: 이 프로그램의 "주문 취소"는 주문서 저장이 아니라 **휴지통으로 보내기**(``ORDER_SOFT_DELETED``)다.
#: 여기서 잡는 것은 주문서 저장으로 바뀐 단계뿐이다.
STAGE_TEMPLATES: frozenset[str] = frozenset({"workflow.stage"})

#: 시공 일정 칸. 다른 일정과 달리 **고객컨펌(CONFIRM) 뒤**에만 까닭을 묻는다. 접수 · 실측 · 도면 단계의 시공일은
#: 아직 잡는 중이라 바뀌는 것이 보통이다.
CONSTRUCTION_SCHEDULE_TEMPLATES: frozenset[str] = frozenset({
    "schedule.construction.date",
    "schedule.construction.time",
    "items.*.construction_date",
})

#: 시공일 변경에 까닭을 묻기 시작하는 단계(고객컨펌 뒤라 고객과 약속한 날짜다).
CONFIRMED_STAGES: frozenset[str] = frozenset({
    "CONFIRM", "PRODUCTION", "CONSTRUCTION", "CS", "COMPLETED",
})

#: 금액을 **적는** 칸. 여기만 금액 크기도 함께 봐서 잔돈이 바뀐 것은 까닭을 묻지 않는다.
AMOUNT_PATH_TEMPLATES: frozenset[str] = frozenset({
    "payment.deposit",
    "payment.discount",
    "payment.free_input",
    "items.*.price",
})

#: 품목을 더하거나 뺀 것도 까닭을 묻는다. 품목 하나가 통째로 들고 나면 ``add`` · ``remove`` 한 건으로만 남아
#: ``items.*.price`` 에 걸리지 않는다.
SENSITIVE_ITEM_TEMPLATE = "items.*"

#: 위 칸에서 까닭을 묻는 바꿈 종류.
SENSITIVE_ITEM_OPS: frozenset[str] = frozenset({"add", "remove"})

#: 현장 특이사항 칸. 값을 그대로 실으면 잘려서 바뀐 것이 안 보이므로 :data:`SCALAR_PATHS` 에 **일부러 넣지
#: 않았다**(:func:`_site_extra_summary` 참조). ``spec_rows`` 처럼 요약한다.
SITE_EXTRA_PATH = "shipment.site_extra"

#: 현장 특이사항을 요약해 보일 때의 단위(``3건``). 앞의 이름(``현장 특이사항``)은 읽을 때 붙으므로 여기에
#: 이름까지 적으면 화면에 두 번 나온다.
SITE_EXTRA_UNIT = "건"

#: 보일 값이 앞뒤로 똑같은 변경의 ``after`` 에 붙이는 표시.
#:
#: 긴 값은 :data:`_VALUE_LIMIT` 에서 잘리고 요약한 칸은 건수만 실리므로, 정말 바뀌었는데도 화면에 ``3건 → 3건``
#: 이나 ``A… → A…`` 로 나와 오류처럼 보인다. 이 표시로 "내용은 바뀌었다"를 알린다. 표시가 두 종류가 되지
#: 않게 여러 파일이 이 하나를 쓴다.
CONTENT_MODIFIED_MARK = "(내용 수정)"
_EMPTY_TOKENS = frozenset({"", "none", "null", "-"})
_VALUE_LIMIT = 120

#: HTML 태그와 이어진 빈칸을 지운다(:func:`strip_markup`). 읽는 쪽(:mod:`foms.services.audit_message_display`)도
#: 같은 함수를 써야 기록에 담은 글과 화면의 글이 같다.
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")

#: 값이 **HTML** 인 칸. 보일 값에서 태그를 먼저 벗긴다(:func:`_display_for_ledger`).
_MARKUP_TEXT_PATHS: frozenset[str] = frozenset({"shipment.as_content"})

#: 값이 **JSON 글**인 칸. 빈 칸을 빼고 늘 같은 차례로 다시 적는다.
_JSON_TEXT_PATHS: frozenset[str] = frozenset({"options"})


class DiffResult(NamedTuple):
    """변경 비교 결과.

    Attributes:
        changes: 상한까지 잘라낸 변경 목록(``{'path','before','after','op'}``,
            품목 변경은 ``'item'`` 에 저장 시점 품목명이 붙는다).
        total: 상한과 무관한 실제 변경 건수.
        truncated: 상한 때문에 목록에서 빠진 건수(``total - len(changes)``).
    """

    changes: list[dict[str, Any]]
    total: int
    truncated: int


def is_numeric_path(path: str) -> bool:
    """경로가 금액류인지(숫자 정규화 대상인지) 판정한다.

    :param path: 점 경로.
    :return: 숫자 정규화를 적용할 경로면 ``True``.
    """
    if path.startswith("totals."):
        return True
    return any(path.endswith(suffix) for suffix in NUMERIC_PATH_SUFFIXES)


def _prune_empty(value: Any) -> Any:
    """내용이 없는 열쇠를 뺀 값을 돌려준다. 남는 것이 없으면 ``None``.

    ``{"address_note": "", "construction_note": ""}`` 처럼 **열쇠만 있고 내용이 없는** 값은 폼이 빈칸을 저장한
    것이다. 빼지 않으면 저장 단추만 눌러도 비고가 바뀐 것으로 기록된다.

    :param value: 원래 값(dict · list 가 겹쳐 있어도 된다).
    :return: 내용이 남으면 그 값, 모두 비었으면 ``None``. ``False`` 와 ``0`` 은 값으로 본다
        (정하지 않은 값인지는 :func:`is_unset` 이 본다).
    """
    if isinstance(value, dict):
        pruned_map = {key: pruned for key, item in value.items()
                      if (pruned := _prune_empty(item)) is not None}
        return pruned_map or None
    if isinstance(value, list):
        pruned_list = [pruned for item in value if (pruned := _prune_empty(item)) is not None]
        return pruned_list or None
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        text = value.strip()
        return None if text.lower() in _EMPTY_TOKENS else text
    return value


def is_unset(normalized: Any, *, numeric: bool) -> bool:
    """맞춘 값이 "정하지 않음"과 같은 뜻인지 본다.

    폼을 처음 저장하면 정하지 않은 칸이 기본값으로 채워진다(체크 안 한 칸은 ``False``, 빈 금액은 ``0``, 빈 목록은
    ``[]``). 이것까지 기록하면 **진짜 바뀐 것이 묻히므로**, 앞뒤가 모두 이 상태일 때만 기록에서 뺀다. 값이 0 이 된
    것은 진짜 변경이라 남긴다.

    :param normalized: :func:`normalize_value` 를 거친 값.
    :param numeric: 금액 칸이면 ``True``. 이때만 ``0`` 을 정하지 않은 것으로 본다.
    :return: 정하지 않은 것과 같으면 ``True``.
    """
    if normalized is None or normalized is False:
        return True
    return bool(numeric and normalized == "0")


def normalize_value(value: Any, *, numeric: bool) -> Any:
    """비교용 정규 값으로 옮긴다(빈값 동치 + 금액 숫자 동치).

    :param value: 원시 값.
    :param numeric: 금액류 경로면 ``True`` — ``"1,300"`` 과 ``1300`` 을 같게 본다.
    :return: 비교 가능한 값(빈값은 ``None``).
    """
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (list, dict)):
        # 목록과 dict(도면 담당자 등)는 늘 같은 차례의 글로 바꿔 견준다. 열쇠 차례만 다른 것은 바뀐 것이 아니다.
        # 내용 없는 열쇠는 먼저 뺀다. 빈칸을 저장한 것이 변경으로 남지 않는다.
        pruned = _prune_empty(value)
        if pruned is None:
            return None
        try:
            return json.dumps(pruned, sort_keys=True, ensure_ascii=False)
        except (TypeError, ValueError):
            return repr(pruned)
    if isinstance(value, (int, float)):
        number = float(value)
        return str(int(number)) if number.is_integer() else str(number)

    text = str(value).strip()
    if text.lower() in _EMPTY_TOKENS:
        return None
    if numeric:
        probe = text.replace(",", "")
        try:
            number = float(probe)
        except ValueError:
            return text
        return str(int(number)) if number.is_integer() else str(number)
    return text


def value_at(source: Any, path: str) -> Any:
    """점 경로로 값을 꺼낸다(중간이 dict 가 아니면 ``None``).

    :param source: ``structured_data`` dict.
    :param path: ``schedule.measurement.date`` 형태 경로.
    :return: 값 또는 ``None``.
    """
    node: Any = source
    for part in path.split("."):
        if not isinstance(node, dict):
            return None
        node = node.get(part)
    return node


def get_path(source: Any, path: str) -> Any:
    """점 경로로 값을 꺼낸다(공개 진입점 — 복원 경로가 같은 규칙으로 읽게 한다).

    :param source: ``structured_data`` dict.
    :param path: ``schedule.measurement.date`` 형태 경로.
    :return: 값 또는 ``None``.
    """
    return value_at(source, path)


def normalize_for_ledger(value: Any, path: str) -> Any:
    """바뀐 기록에 실을 값을 만든다(칸마다 다듬고 길면 자른다).

    기록할 때와 **같은 규칙**이어야 한다. 되돌리기는 "지금 값이 기록의 after 와 같은가"를 보므로 이 함수를 거쳐
    견준다. 다른 저장 길도 모두 이 함수를 쓴다.

    **바뀌었는지 볼 때는 쓰지 않는다.** 이미 잘린 값이라 120자 뒤만 바뀐 저장이 바뀌지 않은 것으로 보인다. 그때는
    자르기 전 값으로 견준다.

    :param value: 주문 문서에서 읽은 값 그대로.
    :param path: 그 값의 자리(점으로 이은 이름). 금액 · HTML · JSON 인지 가른다.
    :return: 다듬고 자른 값(빈값은 ``None``).
    """
    return _display_for_ledger(path, normalize_value(value, numeric=is_numeric_path(path)))


def strip_markup(text: str) -> str:
    """HTML 태그를 지우고 이어진 빈칸을 하나로 줄여 한 줄 글로 만든다.

    기록할 때와 읽을 때(:func:`~foms.services.audit_message_display.format_value`) **같은 함수**를 써야 기록에 담은
    글과 화면에 나오는 글이 같다.

    :param text: HTML 이 섞여 있을 수 있는 글.
    :return: 태그 없는 한 줄 글.
    """
    return _WS_RE.sub(" ", _TAG_RE.sub(" ", text)).strip()


def _compact_json_text(text: str) -> str | None:
    """JSON 글을 **빈 칸을 빼고** 늘 같은 차례로 다시 적는다.

    ``options`` 칸은 값이 JSON 글이라 원래 글 그대로 실린다. 그런데 빈 칸만으로도 :data:`_VALUE_LIMIT` 를 넘어,
    뒤쪽 칸은 무엇을 고쳐도 ``A… → A…`` 로 남는다. 빈 칸을 빼면 짧아져 **바뀐 칸이 보인다**.

    칸 이름을 우리말로 바꾸지는 않는다. 그 일은 읽을 때 ``audit_message_display._format_structured_text`` 가 한다.

    :param text: 값 글.
    :return: 다시 적은 JSON. 내용이 없으면 ``None``, JSON 이 아니면 원래 글 그대로.
    """
    if not (text.startswith("{") or text.startswith("[")):
        return text
    try:
        parsed = json.loads(text)
    except (TypeError, ValueError):
        return text
    compact = normalize_value(parsed, numeric=False)
    if compact is None:
        return None
    return compact if isinstance(compact, str) else text


def _display_for_ledger(path: str, value: Any) -> Any:
    """기록에 **보일 값**을 만든다. 칸마다 군더더기를 빼고 길면 자른다.

    기록 칸의 길이(:data:`_VALUE_LIMIT`)는 늘릴 수 없으므로 내용이 아닌 것부터 뺀다.

    * ``shipment.as_content``: HTML 이라 태그만으로 자리를 많이 쓴다. 태그를 벗기면 본문이 훨씬 많이 들어간다.
    * ``options``: JSON 글이다. :func:`_compact_json_text` 를 본다.

    바뀌었는지는 부르는 쪽이 자르기 전 값으로 이미 정했다. 태그만 바뀐 저장도 변경으로 남고, 보일 값이 같아지면
    :func:`~foms.services.audit_message_display.describe_change` 가 :data:`CONTENT_MODIFIED_MARK` 를 붙인다.

    :param path: 바뀐 자리.
    :param value: :func:`normalize_value` 를 거친 값.
    :return: 잘라 낸 보일 값.
    """
    if isinstance(value, str):
        if path in _MARKUP_TEXT_PATHS:
            # 태그만 있는 본문(``<br>`` 등)을 빈값으로 바꾸지 않는다. 벗겨서 남는 것이 없으면 원래 글을 그대로 싣고,
            # 값이 없는지는 부르는 쪽(_op_of)이 원래 글로 본다.
            value = strip_markup(value) or value
        elif path in _JSON_TEXT_PATHS:
            value = _compact_json_text(value)
    return _clip(value)


def _clip(value: Any) -> Any:
    """기록에 담을 값을 만든다(긴 글은 자르고 끝에 ``…`` 를 붙인다).

    :param value: 정규화된 값.
    :return: 원래 값, 또는 잘라서 ``…`` 를 붙인 글.
    """
    if isinstance(value, str) and len(value) > _VALUE_LIMIT:
        return f"{value[:_VALUE_LIMIT]}…"
    return value


def _op_of(before: Any, after: Any) -> str:
    """변경 종류를 판정한다.

    :param before: 이전 정규 값.
    :param after: 이후 정규 값.
    :return: ``'add'``(빈값→값) · ``'clear'``(값→빈값) · ``'set'``(값→값).
    """
    if before is None:
        return "add"
    if after is None:
        return "clear"
    return "set"


def change_line(
    path: str,
    before: Any,
    after: Any,
    *,
    item: str | None = None,
    op: str | None = None,
    uid: str | None = None,
) -> dict[str, Any]:
    """변경 하나를 dict 로 만든다.

    :param path: 바뀐 자리(점으로 이은 이름).
    :param before: 맞춘 이전 값.
    :param after: 맞춘 새 값.
    :param item: 품목이 바뀐 것이면 저장할 때의 품목 이름. 번호만으로는 어느 품목인지 알기 어렵다.
    :param op: 바꿈 종류를 직접 정할 때. 품목을 통째로 더하고 뺀 것(``add`` · ``remove``)은 값을 채우고 비운
        것(``add`` · ``clear``)과 뜻이 달라 부르는 쪽이 적는다.
    :param uid: 품목의 바뀌지 않는 번호. 품목 차례는 저장할 때마다 바뀔 수 있어, 한 품목의 기록을 모으려면
        이것으로 찾는다.
    :return: ``security_logs.detail['changes']`` 에 들어갈 dict.
    """
    entry: dict[str, Any] = {
        "path": path,
        # 보일 값은 칸마다 정한 대로 다듬고 자른다. ``op`` 는 **자르기 전** 값으로 정한다. 자른 값으로 정하면
        # 120자 뒤만 바뀐 저장이 통째로 빠진다.
        "before": _display_for_ledger(path, before),
        "after": _display_for_ledger(path, after),
        "op": op or _op_of(before, after),
    }
    if item:
        entry["item"] = _clip(item)
    if uid:
        entry["uid"] = uid
    return entry
