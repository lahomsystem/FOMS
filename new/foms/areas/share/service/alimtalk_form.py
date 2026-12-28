"""공유 알림톡의 서식을 고르고, 값을 채우고, 보낸다."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from foms.areas.share.service.consult import build_consult_record, consult_template_id, new_code
from foms.areas.share.service.send_variables import (
    both_template_id,
    issue_pair_tokens,
    resolve_sender,
    share_alimtalk_variables,
    share_both_variables,
    share_consult_variables,
)
from foms.services import kakao_alimtalk as ka
from models import Order, OrderEvent

#: 서식 이름. 감사 기록의 ``template`` 에 그대로 남는다.
_CONSULT = "share_consult"
_BOTH = "share_both"
_LINK = "share"


@dataclass(frozen=True)
class AlimtalkForm:
    """이번에 쓸 서식과 보내는 번호."""

    name: str
    brand: str
    pf_id: str
    template_id: str
    from_phone: str
    sender_source: Optional[str]


@dataclass(frozen=True)
class AlimtalkContent:
    """서식에 채울 값과 이벤트에 함께 남길 값."""

    variables: dict[str, str]
    pair_ids: dict[str, int] = field(default_factory=dict)
    consult_tags: dict[str, Any] = field(default_factory=dict)


def _pick_template(brand: str, kind: str, allow_consult: bool) -> tuple[str, str]:
    """쓸 서식의 이름과 번호. 등록된 것 가운데 '상담 먼저', '버튼 둘', '링크 하나' 차례로 고른다."""
    if allow_consult:
        template_id = consult_template_id(brand)
        if template_id:
            return _CONSULT, template_id
    if kind == "bundle":
        template_id = both_template_id(brand)
        if template_id:
            return _BOTH, template_id
    return _LINK, ka._env(f"SOLAPI_TEMPLATE_SHARE_ID_{brand}")


def choose_form(order: Order, kind: str, *, allow_consult: bool = True) -> Optional[AlimtalkForm]:
    """주문의 브랜드와 링크 종류에 맞는 서식을 고른다.

    Args:
        order: 보낼 주문.
        kind: 공유 링크 종류.
        allow_consult: 거짓이면 '상담 먼저' 서식을 건너뛴다.

    Returns:
        고른 서식. 채널 · 서식 · 보내는 번호 가운데 하나라도 없으면 ``None``.
    """
    brand = ka.resolve_brand(order.structured_data or {})
    pf_id = ka._env(f"SOLAPI_PF_ID_{brand}")
    name, template_id = _pick_template(brand, kind, allow_consult)
    from_phone, sender_source = resolve_sender(order, brand)
    if not (pf_id and template_id and from_phone):
        return None
    return AlimtalkForm(name, brand, pf_id, template_id, from_phone, sender_source)


def fill_form(db: Any, form: AlimtalkForm, order: Order, *, kind: str, token: str,
              split: bool = False) -> AlimtalkContent:
    """서식에 넣을 값을 만든다. '버튼 둘' 서식이면 도면과 계약서 링크를 새로 만든다.

    Args:
        db: DB 세션. commit 은 부르는 쪽이 한다.
        form: :func:`choose_form` 이 고른 서식.
        order: 보낼 주문.
        kind: 공유 링크 종류.
        token: 링크 열쇠 원문.
        split: 상담에서 도면과 계약서를 따로 보낼지.

    Raises:
        SnapshotTooLargeError: 계약서 사본이 너무 클 때.
    """
    if form.name == _CONSULT:
        code = new_code()
        return AlimtalkContent(
            variables=share_consult_variables(order, kind=kind, code=code, brand=form.brand),
            consult_tags={"consult": build_consult_record(
                order_id=order.id, code=code, kind=kind, split=split)})
    if form.name == _BOTH:
        drawing_row, drawing_token, estimate_row, estimate_token = issue_pair_tokens(order, session=db)
        return AlimtalkContent(
            variables=share_both_variables(order, drawing_token=drawing_token,
                                           estimate_token=estimate_token, brand=form.brand),
            pair_ids={"drawing_share_id": drawing_row.id, "estimate_share_id": estimate_row.id})
    return AlimtalkContent(
        variables=share_alimtalk_variables(order, kind=kind, token=token, brand=form.brand))


def dispatch(form: AlimtalkForm, content: AlimtalkContent, to_phone: str) -> Optional[str]:
    """알림톡을 보내고 업체가 준 메시지 번호를 돌려준다. 실패하면 업체 예외가 그대로 난다.

    '상담 먼저' 글에는 링크가 없어 문자로 대신 가도 쓸모가 없다. 그래서 대신 보내기를 끄고,
    워커가 이 메시지 번호로 결과를 물어 실패했으면 링크 문자를 보낸다.
    """
    extra = {"disable_sms": True} if form.name == _CONSULT else {}
    return ka._solapi_send(to=to_phone, from_=form.from_phone, pf_id=form.pf_id,
                           template_id=form.template_id, variables=content.variables, **extra)


def result_fields(form: AlimtalkForm, event: OrderEvent, message_id: Optional[str]) -> dict[str, Any]:
    """보낸 뒤 이벤트에 더 적을 값. '상담 먼저' 면 결과를 물을 메시지 번호도 적는다."""
    fields: dict[str, Any] = {"sender_source": form.sender_source}
    if form.name == _CONSULT and message_id:
        fields["consult"] = {**event.payload["consult"], "message_id": message_id}
    return fields
