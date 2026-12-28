"""주문 문서에서 화면용 값과 합계를 다시 셈한다."""

from __future__ import annotations

import copy
import logging
from typing import Any, Optional

from foms.areas.order_rules.service.balance_payment_method import normalize_balance_method
from foms.areas.order_rules.service.discount_items import normalize_payment_discounts
from foms.areas.order_rules.service.display_fields import (
    _erp_coerce_item_price_krw,
    erp_deposit_amount_from_structured,
)
from foms.services.auth.partner_scope import is_partner_sd
from foms.services.estimate_service import _extract_discount_amount, _extract_free_input_amount

logger = logging.getLogger("foms.services.orders.structured_form_projection")  # 운영 기록에 남는 이름을 옛것과 같게 둔다

#: 주문 내용의 출처(provenance)를 적는 최상위 키. 이미 저장된 값은 클라이언트 폼이 덮어쓸 수 없다(old-wins).
#: 글을 해석해 주문을 만들던 기능이 남기던 키다. 그 기능은 지웠지만 옛 주문에는 값이 있을 수 있다.
PROVENANCE_KEYS = frozenset({
    "entity_type",
    "schema_version",
    "parsed_at",
    "confidence",
    "raw",
    "header_raw",
})

#: 폼이 **새로 도입**할 수 있는 최상위 키(partial allowlist). old_sd 에 이미 존재하는 키는
#: (운영 상태·레거시 포함) 호출자가 별도 보존하므로 이 집합에 없어도 유지된다 — 이 집합은
#: "클라이언트가 처음 만들 수 있는 키"의 상한이다. 이 집합·old_sd 어디에도 없는 임의 키는
#: strip 된다.
FORM_INTRODUCED_KEYS = frozenset(PROVENANCE_KEYS | {
    "totals",
    "parties",
    "site",
    "schedule",
    "notes",
    "workflow",
    "flags",
    "payment",
    "payments",
    "items",
    "shipment",
    "meta",
})

#: 주문서 저장이 **일부러** 지우는 하나뿐인 맨 위 칸. 서버 값이 dict 가 아닐 때 폼이 보낸 옛 값을 버린다
#: (``_force_preserve_as_lifecycle``). :func:`preserve_non_form_keys` 가 이 칸을 되살리면 지운 것이
#: 헛일이 되므로 되살리기에서 뺀다.
SERVER_OWNED_REMOVABLE_KEYS = frozenset({"as_lifecycle"})

#: 폼이 **값을 보내도** 바꾸지 못하는 맨 위 칸. 도면 칸은 도면 주소(전달 · 수정 요청 · 반영 확인 · 고객컨펌
#: 완료)와 '단계 바꾸기'만 바꾼다. 폼은 화면을 연 때의 값을 되실어 보내므로, 그 사이 도면팀이 바꾼 상태와
#: 지금 도면이 저장 한 번에 옛것으로 돌아가고, 그 도면이 고객 링크와 생산 화면까지 간다. ``quests`` 와
#: ``blueprint``(고객 확인)도 같은 까닭으로 잠근다.
SERVER_LOCKED_KEYS = frozenset({
    "drawing",
    "drawing_status",
    "drawing_transferred",
    "drawing_confirmed_at",
    "drawing_confirmed_by",
    "drawing_current_files",
    "drawing_excluded_files",
    "drawing_transfer_history",
    "last_drawing_transfer",
    "drawing_assignees",
    "drawing_wizard",
    # 시공 체크리스트 — 마법사 저장과 기사님 확인만 쓴다.
    "install_checklist",
    # 도면 장의 공장 — 공장 지정 API(erp_orders_sheet_factory)만 쓴다.
    "drawing_factory",
    # 생산 넘어간 주문의 도면 수정(고치는 중 · 공장 요청 · 기록) — 도면 수정 API · 전달만 쓴다.
    "drawing_fix",
    # 완료 주문 AS 도면 차수 — 전용 API 만 쓴다.
    "as_drawing",
    "as_drawing_status",
    "blueprint",
    "quests",
    # 정산 묶음(차감 · 현금영수증 · 정산 상태)은 전용 API 만 쓴다(차감 넣기 · 취소, 현금영수증 발행).
    # 주문 화면은 이 칸을 보여 주지도 보내지도 않으므로, 저장할 때 늘 저장돼 있던 값을 지킨다.
    "settlement",
    # 채널톡 PUSH 기록은 보낼 때 서버만 쓴다. 주문 화면은 '보냈다'만 알고 어느 글로 · 어느 AS 건으로 나갔는지는
    # 모른다 — 화면이 든 옛 기록으로 덮으면 같은 AS 를 다시 보낼 때 [수정]이 아니라 새 AS 접수로 또 나간다.
    "channeltalk_push",
    "channeltalk_push_drawing",
    "channeltalk_push_estimate",
    "channeltalk_push_as",
    "channeltalk_push_measure_room",
    "channeltalk_push_drawing_room",
    "channeltalk_push_as_drawing_room",
    "channeltalk_push_urgent_measure",
})

#: 부모 키 안에서 잠그는 하위 키. 도면 배정은 도면 전달 권한의 기준값이고(도면 담당 지정 API 만
#: 쓴다), ``assignments`` 의 나머지 하위 키(영업 담당 등)는 지금처럼 폼 값이 들어간다. 공장 완료 표지도 같다(아래).
SERVER_LOCKED_SUBKEYS = {
    "assignments": ("drawing_assignee_user_ids", "drawing_assignees"),
    # 공장마다 제작 완료 표지 — 공장 완료 API · 제작 완료 · 완료 취소 · 재제작 · 제작 취소만
    # 쓴다. ``production`` 의 나머지 칸(공정 · 보류 · 불량)은 지금처럼 폼 값이 들어간다.
    "production": ("factory_done",),
    # 출고 패킹(줄 체크 · 출발 보고 departed_at/by_name · 공장 꼴 layout · 공장 상차 완료 factory_loaded) —
    # 패킹 API(/api/erp/shipment/packing/<id>)만 쓴다. ``shipment`` 의 나머지 칸(시공자 · 시공시간 · 현장 메모 등)은 지금처럼 폼 값.
    # 예전엔 폼이 연 순간의 shipment.packing 스냅샷을 되실어 보내 그사이 현장에서 한 체크 · 출발 보고를 옛 값으로 덮었다.
    "shipment": ("packing",),
}

#: ``payment`` 안에서 결제 확인 API(``POST /api/orders/<id>/payment-confirm``)만 쓰는 칸.
#: 예약금 · 잔금 금액 · 할인 · 자유입력 같은 나머지 ``payment`` 칸은 지금처럼 폼 값이 들어간다.
PAYMENT_CONFIRM_GROUPS = {
    "deposit": ("deposit_confirmed", "deposit_confirmed_at", "deposit_confirmed_by",
                "deposit_confirmed_by_user_id"),
    "balance": ("balance_confirmed", "balance_confirmed_at", "balance_confirmed_by",
                "balance_confirmed_by_user_id", "balance_method", "balance_method_text"),
}
PAYMENT_CONFIRM_SUBKEYS = tuple(key for keys in PAYMENT_CONFIRM_GROUPS.values() for key in keys)
_TRUTHY_STRINGS = frozenset({"true", "1", "yes", "on"})


def _lock_mapping(old: dict, new: dict, keys, prefix: str) -> list[str]:
    changed: list[str] = []
    for key in keys:
        client_has = key in new
        if key not in old:
            if client_has:
                changed.append(prefix + key)
                del new[key]
            continue
        if client_has and not new[key] != old[key]:
            continue
        if client_has:
            changed.append(prefix + key)
        new[key] = copy.deepcopy(old[key])
    return changed


def lock_server_owned_keys(old_sd: dict, structured_data: dict) -> list[str]:
    """서버 소유 키를 저장 순간의 서버값으로 고정한다(in-place). 폼 값이 무시된 키 경로를 반환한다.

    규칙: ``old_sd`` 에 있으면 그 값의 사본으로 덮고, 없으면 폼이 보낸 값을 버린다(하위 키도 같다).
    ``old_sd`` 는 저장 트랜잭션이 행 잠금 아래에서 읽은 값이다. 같은 저장이 서버에서 새로 붙이는
    도면 이력(주문 변경 알림)은 이 함수 **뒤**에 붙으므로 지워지지 않는다.

    Args:
        old_sd: 저장 전 서버 structured_data.
        structured_data: in-place 로 잠길 projection 대상 dict.

    Returns:
        폼이 다른 값을 보냈거나 새로 만들려 해서 무시된 키 경로 목록.
    """
    if not isinstance(structured_data, dict):
        return []
    existing = old_sd if isinstance(old_sd, dict) else {}
    ignored = _lock_mapping(existing, structured_data, sorted(SERVER_LOCKED_KEYS), "")
    for parent, subkeys in SERVER_LOCKED_SUBKEYS.items():
        old_parent = existing.get(parent) if isinstance(existing.get(parent), dict) else {}
        new_parent = structured_data.get(parent)
        if not isinstance(new_parent, dict):
            if not any(sub in old_parent for sub in subkeys):
                continue
            new_parent = {}
            structured_data[parent] = new_parent
        ignored.extend(_lock_mapping(old_parent, new_parent, subkeys, parent + "."))
    # 외부 협력사 주문은 발주사(협력사 이름) · 담당 · 출처 표식 · 등록 원문을 직원 폼이 못 바꾼다.
    # 권한 판정은 orders.partner_org_id 라 영향이 없지만, 발주사 이름은 화면 표식·브랜드 판정이 읽는다.
    if is_partner_sd(existing):
        ignored.extend(_lock_mapping(existing, structured_data, ["partner_intake", "source"], ""))
        old_parties = existing.get("parties") if isinstance(existing.get("parties"), dict) else {}
        new_parties = structured_data.get("parties")
        if not isinstance(new_parties, dict):
            new_parties = {}
            structured_data["parties"] = new_parties
        # 담당(협력사 직원 · 연락처)은 협력사 화면의 "담당 바꾸기"·연락처 저장만 바꾼다.
        ignored.extend(_lock_mapping(old_parties, new_parties, ["orderer", "manager"], "parties."))
    if ignored:
        logger.warning("[DATA-01] ignored client values for server-locked keys: %s", ignored)
    return ignored


def _confirmed(value: Any) -> bool:
    """결제 확인 값의 참 판정(화면 ``_erpBoolConfirmed`` · ``balance_payment_method`` 와 같은 규칙)."""
    if isinstance(value, str):
        return value.strip().lower() in _TRUTHY_STRINGS
    return value is True


def _stamp_draft_payment_confirmation(new_pay: dict, actor: tuple) -> None:
    """첫 등록: 확인했는지 · 잔금 수단만 폼 값으로 받고, 누가 · 언제는 서버 값으로 찍는다."""
    user_id, name, now_iso = actor
    for flag, at_key, by_key, uid_key in (keys[:4] for keys in PAYMENT_CONFIRM_GROUPS.values()):
        confirmed = _confirmed(new_pay.get(flag))
        new_pay[flag] = confirmed
        new_pay[at_key] = now_iso if confirmed else None
        new_pay[by_key] = name if confirmed else None
        new_pay[uid_key] = user_id if confirmed else None
    method, text = (None, None)
    if new_pay["balance_confirmed"]:
        method, text = normalize_balance_method(new_pay.get("balance_method"), new_pay.get("balance_method_text"))
    new_pay["balance_method"], new_pay["balance_method_text"] = method, text


def _keep_server_confirmation(old_pay: dict, new_pay: dict) -> list[str]:
    """결제 확인 칸을 서버값으로 고정한다(in-place). 폼이 다르게 보내 무시한 칸 경로를 반환한다."""
    ignored: list[str] = []
    for key in PAYMENT_CONFIRM_SUBKEYS:
        if key in old_pay:
            if key in new_pay and new_pay[key] != old_pay[key]:
                ignored.append("payment." + key)
            new_pay[key] = copy.deepcopy(old_pay[key])
        elif key in new_pay:
            # 폼은 확인 전 주문에도 빈 값(False · None)을 늘 싣는다 — 그건 바꾸려던 것이 아니다.
            if new_pay[key] not in (None, False, ""):
                ignored.append("payment." + key)
            del new_pay[key]
    return ignored


def lock_payment_confirmation(old_sd: dict, structured_data: dict, *, draft: bool = False,
                              actor: Optional[tuple] = None) -> list[str]:
    """결제 확인 칸(:data:`PAYMENT_CONFIRM_GROUPS`)을 서버 소유로 다룬다(in-place). 무시한 칸 경로를 반환한다.

    * 등록된 주문: 저장 순간의 서버값으로 고정한다(old-wins, 서버에 없으면 폼 값을 버린다). 폼은 페이지를 연 순간의
      값을 되실어 보내므로, 잠그지 않으면 확인 위조뿐 아니라 그 사이 다른 사람이 누른 확인을 낡은 탭이 되돌린다.
    * 첫 등록(``draft=True``): 새 주문 화면은 저장 전에 결제 확인을 누르고 첫 등록에 싣는다
      (``erpToggleLocalPaymentState``). 확인했는지 · 잔금 수단만 받고 누가 · 언제는 ``actor`` 로 다시 찍는다.
      ``actor`` 가 None 이면(결제 확인을 못 하는 사람) 등록된 주문처럼 잠근다.

    Args:
        old_sd: 저장 전 서버 structured_data.
        structured_data: in-place 로 고칠 projection 대상 dict.
        draft: 이 저장이 초안의 첫 등록인가.
        actor: 첫 등록 때 찍을 ``(user_id, 이름, 시각 ISO 문자열)``.

    Returns:
        폼이 서버와 다른 값을 보내 무시된 ``payment.*`` 경로 목록(첫 등록에서 다시 찍은 칸은 넣지 않는다).
    """
    if not isinstance(structured_data, dict):
        return []
    existing = old_sd if isinstance(old_sd, dict) else {}
    old_pay = existing.get("payment") if isinstance(existing.get("payment"), dict) else {}
    new_pay = structured_data.get("payment")
    if not isinstance(new_pay, dict):
        if not any(key in old_pay for key in PAYMENT_CONFIRM_SUBKEYS):
            return []
        new_pay = {}
        structured_data["payment"] = new_pay
    if draft and actor is not None:
        _stamp_draft_payment_confirmation(new_pay, actor)
        return []
    ignored = _keep_server_confirmation(old_pay, new_pay)
    if ignored:
        logger.warning("[DATA-01] ignored client values for payment confirmation: %s", ignored)
    return ignored


def preserve_non_form_keys(old_sd: dict, structured_data: dict) -> list[str]:
    """폼이 보내지 않은 서버 쪽 맨 위 칸을 옛 문서에서 되살린다. 되살린 칸 이름을 돌려준다.

    :func:`enforce_form_allowlist` 와 짝이다. 저쪽은 폼이 모르는 칸을 새로 만들지 못하게 하고, 이쪽은 폼이
    서버의 칸을 지우지 못하게 한다. 폼이 다루지 않는 칸은 폼이 보낸 문서에 없으니, 되살리지 않으면 저장 한 번에
    아무 기록도 없이 사라진다. 칸 이름을 하나하나 적어 두지 않아도 **폼에 없는 칸은 모두 남긴다**.

    되살리는 것: 옛 문서의 맨 위 칸 가운데 :data:`FORM_INTRODUCED_KEYS` 와
    :data:`SERVER_OWNED_REMOVABLE_KEYS` 에 없고 ``structured_data`` 에도 없는 것. 폼이 값을 보낸 칸은 건드리지
    않으므로 값을 비우는 저장도 그대로 된다.

    Args:
        old_sd: 저장하기 전 서버의 문서.
        structured_data: 폼이 보낸 문서. 이 자리에서 고친다.

    Returns:
        되살린 칸 이름 목록(없으면 빈 목록).
    """
    if not isinstance(structured_data, dict) or not isinstance(old_sd, dict):
        return []
    restored = [
        key
        for key in list(old_sd.keys())
        if key not in FORM_INTRODUCED_KEYS
        and key not in SERVER_OWNED_REMOVABLE_KEYS
        and key not in structured_data
    ]
    for key in restored:
        structured_data[key] = copy.deepcopy(old_sd[key])
    if restored:
        logger.warning(
            "[DATA-01] restored server-owned structured keys dropped by form payload: %s",
            restored,
        )
    return restored


def enforce_form_allowlist(structured_data: dict, old_sd: dict) -> list[str]:
    """임의 최상위 키를 strip 한다(partial allowlist). strip 된 키 목록을 반환한다.

    허용 규칙: 키가 :data:`FORM_INTRODUCED_KEYS` 에 있거나 old_sd 에 이미 존재하면 유지한다.
    그 외(클라이언트가 처음 도입한 미지의 키)는 제거한다. old_sd 의 레거시 키는 이미 존재하므로
    보존된다.

    Args:
        structured_data: in-place 로 strip 될 projection 대상 dict.
        old_sd: 저장 전 서버 structured_data(레거시 키 보존 판정용).

    Returns:
        strip 된 최상위 키 이름 목록(빈 목록이면 임의 키 없음).
    """
    if not isinstance(structured_data, dict):
        return []
    existing = old_sd if isinstance(old_sd, dict) else {}
    stripped = [
        key
        for key in list(structured_data.keys())
        if key not in FORM_INTRODUCED_KEYS and key not in existing
    ]
    for key in stripped:
        del structured_data[key]
    if stripped:
        logger.warning("[DATA-01] stripped non-allowlisted structured keys: %s", stripped)
    return stripped


def lock_provenance(old_sd: dict, structured_data: dict) -> None:
    """주문이 어디서 왔는지 적은 칸을 서버 값으로 되돌린다. 폼이 보낸 값은 쓰지 않는다.

    서버에 값이 없으면 폼이 보낸 값을 그대로 둔다(새 주문을 처음 저장할 때).

    Args:
        old_sd: 저장하기 전 서버의 문서.
        structured_data: 폼이 보낸 문서. 이 자리에서 고친다.
    """
    if not isinstance(structured_data, dict):
        return
    existing = old_sd if isinstance(old_sd, dict) else {}
    for key in PROVENANCE_KEYS:
        if key in existing:
            structured_data[key] = copy.deepcopy(existing[key])


def _coerce_item_price(item: Any) -> int:
    """items[].price 를 원화 정수로 정규화(erp_display 와 동일 규칙)."""

    return _erp_coerce_item_price_krw(item)


def recompute_totals(structured_data: dict) -> dict:
    """금액/합계를 서버 authoritative source 로 재계산한다(클라이언트 totals 무시, in-place).

    입력 소스: ``items[].price``(품목합), ``payment.free_input``(배송/자유입력),
    ``payment.discount``(할인), ``payment.deposit``(예약금). 클라이언트가 보낸 ``totals`` 는
    폐기하고 재계산한다. 출고가(shipping_price) = ``max(0, 품목합 + 배송 - 할인)``. 저장
    ``totals.items_total`` 은 품목 price 합만 담는다(재정의 금지).

    Args:
        structured_data: in-place 로 ``totals`` 가 재계산될 dict.

    Returns:
        재계산된 ``totals`` dict(호출자 편의).
    """
    if not isinstance(structured_data, dict):
        return {}
    # 클라이언트 totals 폐기 후 authoritative source(payment/items)만 읽게 한다.
    structured_data.pop("totals", None)

    items = structured_data.get("items")
    items_total = 0
    if isinstance(items, list):
        items_total = sum(
            _coerce_item_price(it) for it in items if isinstance(it, dict)
        )
    free_input = int(_extract_free_input_amount(structured_data) or 0)
    discount = int(_extract_discount_amount(structured_data) or 0)
    deposit = int(erp_deposit_amount_from_structured(structured_data) or 0)
    contract_total = int(items_total) + free_input
    balance = max(0, contract_total - deposit - discount)
    totals = {
        "items_total": int(items_total),
        "free_input_amount": free_input,
        "contract_total": contract_total,
        "deposit_amount": deposit,
        "discount_amount": discount,
        "balance_amount": balance,
        "final_amount": balance,
        "shipping_price": max(0, contract_total - discount),
    }
    structured_data["totals"] = totals
    return totals


def project_structured_form(old_sd: dict, structured_data: dict) -> list[str]:
    """폼이 보낸 문서를 저장할 문서로 다듬는다. 버린 칸 이름을 돌려준다.

    부르기 전에 ``_preserve_operational_structured_state`` 로 서버의 운영 상태를 합쳐 두어야 한다. 그 위에
    이 차례로 한다.

    0. 폼이 보내지 않은 칸 되살리기(:func:`preserve_non_form_keys`). 맨 먼저 해야 되살린 칸이 다음 단계에서
       버려지지 않는다.
    1. 폼이 만들 수 없는 칸 버리기.
    2. 주문이 어디서 왔는지 적은 칸과 서버만 바꾸는 칸(:func:`lock_server_owned_keys`: 도면 · 도면 담당 ·
       quest · 고객 확인)을 서버 값으로 되돌리기.
    3. 금액을 서버에서 다시 셈하기.

    Args:
        old_sd: 저장하기 전 서버의 문서.
        structured_data: 폼이 보낸 문서. 이 자리에서 고친다.

    Returns:
        1번에서 버린 맨 위 칸 이름 목록.
    """
    preserve_non_form_keys(old_sd, structured_data)
    stripped = enforce_form_allowlist(structured_data, old_sd)
    lock_provenance(old_sd, structured_data)
    lock_server_owned_keys(old_sd, structured_data)
    # 할인 줄 목록이 있으면 payment.discount 를 그 합계로 맞춘 뒤 합계를 다시 계산한다.
    normalize_payment_discounts(structured_data, old_sd)
    recompute_totals(structured_data)
    return stripped
