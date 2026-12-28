"""주문에서 바뀐 자리를 "무엇이 무엇에서 무엇으로" 꼴로 적는다."""

from __future__ import annotations

import re
from typing import Any, Iterable, Mapping

from foms.core.records.words import _EMPTY_BEFORE_DISPLAY, _EMPTY_DISPLAY, format_value
from foms.services.notifications.drawing_order_change import is_unset_display_value
from foms.services.orders.structured_diff import CONTENT_MODIFIED_MARK, NUMERIC_PATH_SUFFIXES

#: 주문 내용(``structured_data``) 안의 자리 → 화면에 적는 이름. 품목은 번호가 바뀌므로 ``items.*.<칸>`` 으로 적는다.
#: 기록에는 자리만 남고 이름은 읽을 때 붙이므로, 여기를 고치면 지난 기록도 함께 바뀌어 보인다.
PATH_LABELS: dict[str, str] = {
    # --- 일정 ---
    "schedule.measurement.date": "실측일",
    "schedule.measurement.time": "실측시간",
    "schedule.construction.date": "시공일",
    "schedule.construction.time": "시공시간",
    "schedule.as_visit.date": "AS 방문일",
    "schedule.as_visit.time": "AS 방문시간",
    "schedule.as_visit.availability": "AS 방문 가능시간",
    # --- 당사자 ---
    "parties.customer.name": "고객명",
    "parties.customer.phone": "전화번호",
    "parties.customer.phone2": "보조 연락처",
    # orderer 는 발주한 회사이고, 주문한 사람은 buyer 다.
    "parties.orderer.name": "발주사",
    "parties.orderer.phone": "발주사 연락처",
    "parties.buyer.name": "주문자명",
    "parties.buyer.phone": "주문자 연락처",
    "parties.manager.name": "담당자",
    "parties.manager.names": "담당자 명단",
    # --- 현장 ---
    "site.address_full": "주소",
    "site.address_detail": "상세주소",
    # --- 단계/플래그/배정 ---
    "workflow.stage": "단계",
    "flags.urgent": "긴급",
    "flags.urgent_reason": "긴급 사유",
    "flags.factory2": "라홈시스템 계약",
    "flags.happy_call": "해피콜 상태",
    # 주문 내용이 아니라 주문 표의 칸이라 칸 이름이 그대로 남는다.
    "is_regional": "지방 주문",
    "construction_type": "지방주문 구분",
    "assignments.owner_team": "담당 팀",
    "assignments.drawing_assignee_user_ids": "도면 배정자",
    # --- 금액 ---
    "totals.items_total": "품목 합계",
    "totals.deposit_amount": "예약금",
    "totals.balance_amount": "잔금",
    "totals.final_amount": "최종 금액",
    "totals.discount_amount": "할인",
    "totals.free_input_amount": "자유입력 금액",
    "totals.contract_total": "계약 총액",
    "totals.shipping_price": "출고가",
    # --- 결제 입력 ---
    "payment.deposit": "예약금 입력",
    "payment.discount": "할인 입력",
    "payment.free_input": "자유입력",
    "payment.cash_receipt": "현금영수증",
    "payment.balance_note": "잔금 비고",
    # --- 출고/시공 ---
    "shipment.sales_delivery": "영업 배송",
    "shipment.construction_time": "시공 시간",
    "shipment.construction_workers": "시공 인원",
    "shipment.trip": "출장",
    "shipment.as_billing": "AS 비용 구분",
    "shipment.as_pending": "AS 보류",
    "shipment.as_content": "AS 내용",
    # 글 전체가 아니라 몇 건인지만 남는다.
    "shipment.site_extra": "현장 특이사항",
    # --- 비고 ---
    # 주소 · 실측 · 시공 특이사항을 묶은 것이다. 주문 표의 비고는 아래 order_notes 다.
    "notes": "비고",
    # --- 품목(번호는 path_label 이 붙인다) ---
    "items.*.product_name": "품목명",
    "items.*.price": "단가",
    "items.*.spec": "규격",
    "items.*.spec_width": "규격(가로)",
    "items.*.spec_height": "규격(세로)",
    "items.*.spec_depth": "규격(깊이)",
    "items.*.color": "색상",
    "items.*.handle": "손잡이",
    "items.*.option_detail": "옵션 상세",
    "items.*.extra_input": "추가 입력",
    "items.*.misc": "기타",
    "items.*.internal": "내부 메모",
    "items.*.measurement_date": "실측일",
    "items.*.construction_date": "시공일",
    "items.*.no_drawing": "도면 없음",
    "items.*.spec_rows": "규격표",
    "items.*.workers": "시공자",
    "items.*.load": "상차지",
    # --- 주문 표의 칸(칸 이름이 그대로 남는다) ---
    "is_self_measurement": "자가실측",
    "is_cabinet": "수납장",
    "cabinet_status": "수납장 상태",
    "order_notes": "주문 비고",
    "received_date": "접수일",
    "received_time": "접수시간",
    "shipping_fee": "배송비",
    "payment_amount": "결제금액",
    "completion_date": "설치완료일",
    "as_received_date": "AS 접수일",
    "as_completed_date": "AS 완료일",
    "shipping_scheduled_date": "상차 예정일",
    "options": "옵션 상세",
    "status": "상태",
    # 줄 앞에 '지방 주문'이 붙지 않는 표라 어느 메모인지 이름에 적는다.
    "regional_memo": "지방 메모",
    # 주문 내용이 없는 옛 주문만 쓴다. 주문 내용 쪽의 같은 칸과 같은 이름으로 적는다.
    "manager_name": "담당자",
    "measurement_date": "실측일",
    "scheduled_date": "시공일",
    # 지방 주문에서 확인하는 여섯 가지
    "regional_sales_order_upload": "영업발주 업로드",
    "regional_blueprint_sent": "도면 발송",
    "regional_order_upload": "발주 업로드",
    "regional_cargo_sent": "화물 발송",
    "regional_construction_info_sent": "시공정보 발송",
    "measurement_completed": "실측완료",
}

#: ``items.2`` (품목이 늘거나 준 것)와 ``items.2.price`` 를 모두 읽는다.
_ITEM_PATH_RE = re.compile(r"^items\.(?P<index>\d+)(?:\.(?P<field>[A-Za-z0-9_]+))?$")

#: 값을 적을 때 :func:`format_value` 에 넘길 칸 이름. 여기에 없으면 '완료' 대신 '예', 단계 이름 대신 영문이 나온다.
_PATH_VALUE_FIELD: dict[str, str] = {
    "schedule.as_visit.availability": "as_visit_availability",
    "workflow.stage": "status",
    "status": "status",
    "is_self_measurement": "is_self_measurement",
    "is_cabinet": "is_cabinet",
    "cabinet_status": "cabinet_status",
    "measurement_completed": "measurement_completed",
    "regional_sales_order_upload": "regional_sales_order_upload",
    "regional_blueprint_sent": "regional_blueprint_sent",
    "regional_order_upload": "regional_order_upload",
    "regional_cargo_sent": "regional_cargo_sent",
    "regional_construction_info_sent": "regional_construction_info_sent",
}


def path_label(path: str | None) -> str:
    """주문 내용 안의 자리를 화면 이름으로 바꾼다. ``items.1.price`` 는 ``2번 품목 단가`` 가 된다.

    모르는 자리는 그대로 보여 준다. 이름을 빠뜨려도 바뀐 사실은 보여야 한다.
    """
    if not path:
        return ""
    known = PATH_LABELS.get(path)
    if known:
        return known

    match = _ITEM_PATH_RE.match(path)
    if not match:
        return path
    head = f"{int(match.group('index')) + 1}번 품목"
    field = match.group("field")
    if not field:
        return head
    return f"{head} {PATH_LABELS.get(f'items.*.{field}', field)}"


#: 셈해서 나온 합계 → 직원이 넣은 칸. 예약금을 한 번 고치면 같은 말이 두 줄로 남아, 화면에서는 하나로 접는다.
MIRROR_DERIVED_TO_INPUT: dict[str, str] = {
    "totals.deposit_amount": "payment.deposit",
    "totals.discount_amount": "payment.discount",
    "totals.free_input_amount": "payment.free_input",
}


def resolve_mirror_rows(rows: Iterable[Mapping[str, Any]]) -> tuple[set[Any], dict[Any, str]]:
    """한 번 저장할 때 같은 말을 하는 두 줄(합계와 넣은 값)을 찾아 숨길 줄과 바꿔 적을 이름을 돌려준다.

    직원이 넣은 줄을 남기고 이름은 짧은 합계 쪽을 쓴다. 두 값이 다르면 셈이 어긋난 것이라 둘 다 보여 준다.
    """
    by_path: dict[str, Mapping[str, Any]] = {}
    for row in rows:
        path = str(row.get("path") or "")
        if path:
            by_path.setdefault(path, row)

    dropped: set[Any] = set()
    labels: dict[Any, str] = {}
    for derived_path, input_path in MIRROR_DERIVED_TO_INPUT.items():
        derived = by_path.get(derived_path)
        source = by_path.get(input_path)
        if derived is None or source is None:
            continue
        same = (
            str(derived.get("before") or "").strip() == str(source.get("before") or "").strip()
            and str(derived.get("after") or "").strip() == str(source.get("after") or "").strip()
        )
        if not same:
            continue
        dropped.add(derived.get("id"))
        labels[source.get("id")] = path_label(derived_path)
    return dropped, labels


def is_first_fill_row(op: Any, before: Any) -> bool:
    """비어 있던 칸을 처음 채운 줄인가. 화면은 이런 줄을 접어 진짜 고친 것이 묻히지 않게 한다.

    품목이 늘거나 준 것은 그 자체가 알릴 일이라 넣지 않는다.
    """
    if str(op or "").strip().lower() != "set":
        return False
    return is_unset_display_value(before)


def _format_money_text(path: str, text: str) -> str:
    """금액이 든 자리면 천 단위마다 쉼표를 넣는다."""
    if not any(path.endswith(suffix) for suffix in NUMERIC_PATH_SUFFIXES):
        return text
    probe = text.replace(",", "").strip()
    if not probe or not probe.lstrip("-").isdigit():
        return text
    return f"{int(probe):,}"


def describe_change(change: Mapping[str, Any], *, label_override: str | None = None) -> str:
    """바뀐 것 하나를 ``실측일 (없음) → 8월 14일`` 꼴로 적는다. 품목이 늘거나 줄면 '추가' · '삭제'로 적는다.

    긴 글은 앞부분만 보여 주므로 뒤쪽만 바뀌면 앞뒤가 같아 보인다. 그때는 내용이 바뀌었다는 표시를 붙인다.
    """
    path = str(change.get("path") or "")
    label = label_override or path_label(path)
    op = change.get("op")

    item_match = _ITEM_PATH_RE.match(path)
    if item_match and not item_match.group("field"):
        name = change.get("after") if op == "add" else change.get("before")
        verb = "추가" if op == "add" else "삭제"
        return f"{label} {verb}({name})" if name else f"{label} {verb}"

    value_field = _PATH_VALUE_FIELD.get(path)
    before_text = _format_money_text(path, format_value(value_field, change.get("before")))
    after_text = _format_money_text(path, format_value(value_field, change.get("after")))
    if before_text == _EMPTY_DISPLAY:
        before_text = _EMPTY_BEFORE_DISPLAY
    if before_text == after_text:
        after_text = f"{after_text}{CONTENT_MODIFIED_MARK}"
    return f"{label} {before_text} → {after_text}"


def summarize_changes(
    changes: Iterable[Mapping[str, Any]],
    *,
    total: int | None = None,
    head_count: int = 1,
) -> str:
    """바뀐 것 가운데 앞의 ``head_count`` 건만 적고 나머지는 '외 3건'으로 줄인다.

    ``total`` 은 목록을 줄이기 전의 실제 건수다. 바뀐 것이 없으면 빈 글.
    """
    listed = list(changes)
    if not listed:
        return ""
    real_total = total if total is not None else len(listed)
    head = " · ".join(describe_change(change) for change in listed[:head_count])
    rest = real_total - min(head_count, len(listed))
    return f"{head} 외 {rest}건" if rest > 0 else head
