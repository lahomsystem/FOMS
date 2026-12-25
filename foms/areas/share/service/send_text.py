"""공유 링크 문자의 글을 짓고, 보내다 안 되면 다른 번호로 한 번 더 보낸다."""

from __future__ import annotations

import logging
from typing import Any, Optional

from foms.areas.share.service.send_variables import share_alimtalk_variables
from foms.core.company import current_company
from foms.services import kakao_alimtalk as ka
from models import Order

logger = logging.getLogger("foms.api.share")


def _brand_label(brand: str) -> str:
    """문자 본문 첫 줄의 발주사 표기. 모르는 브랜드는 회사의 대표 브랜드 이름으로 적는다."""
    company = current_company()
    labels = {item.code: item.label for item in company.brands}
    return labels.get(brand, company.brand_label)


def send_sms_with_fallback(
    share_id: int,
    *,
    to_phone: str,
    text: str,
    from_phone: str,
    sender_source: str,
    brand: str,
) -> tuple[Optional[str], list[dict[str, Any]]]:
    """벤더 발송 실행 — ② 브랜드 대표번호 실패 시에만 백업번호로 1회 재시도.

    재시도는 같은 요청 내 동기 수행이며 멱등 앵커(선점 insert)는 호출자의 1개를
    공유한다 — 시도 이력은 attempts 로 반환해 이벤트 payload 에 기록한다.
    ``manager``/``legacy`` 출처 실패는 재시도하지 않는다(백업번호는 브랜드 전용).

    Args:
        share_id: 로그용 공유 row id.
        to_phone: 수신 휴대폰(숫자만).
        text: 발송 본문.
        from_phone: 1차 발신번호(:func:`resolve_sender` 결과).
        sender_source: 1차 발신 출처(``regional_cs``/``manager``/``brand``/``legacy``).
            백업 재시도는 ``brand`` 일 때만 — 본사 CS·담당자 번호는 대체 후보가 없다.
        brand: 브랜드 판정(백업 env 키 ``SOLAPI_SENDER_FALLBACK_{brand}`` 결정).

    Returns:
        ``(최종 error, attempts)`` — attempts 는 시도별(최대 2건)
        ``{'from': 마스킹 번호, 'source': ..., 'error': ...}``.
    """
    attempts: list[dict[str, Any]] = []

    def _attempt(phone: str, source: str) -> Optional[str]:
        try:
            ka._solapi_send_text(to=to_phone, from_=phone, text=text)
            code: Optional[str] = None
        except Exception as exc:  # noqa: BLE001 — 벤더/네트워크 실패 분류 — 조용한 실패 금지
            code = ka._classify_error(exc)
            logger.warning('공유 문자 발송 실패: share_id=%s source=%s error=%s (%s)',
                           share_id, source, code, exc)
        attempts.append({'from': ka._mask_phone(phone), 'source': source, 'error': code})
        return code

    error = _attempt(from_phone, sender_source)
    if error is not None and sender_source == 'brand':
        backup = ka._env(f'SOLAPI_SENDER_FALLBACK_{brand}')
        if backup:
            error = _attempt(backup, 'brand_fallback')
    return error, attempts


def share_link_message(order: Order, *, kind: str, url: str, brand: str) -> str:
    """공유 링크 안내 문자 본문 — 승인 알림톡 템플릿과 같은 문구(버튼 대신 링크 인라인).

    알림톡은 WL 버튼이 링크를 들고 있지만 문자에는 버튼이 없어 본문에 URL 을 넣는다.
    담당자/연락처 폴백은 :func:`share_alimtalk_variables` 와 같은 규칙이다.

    Args:
        order: 대상 주문.
        kind: 공유 종류(drawing/estimate).
        url: 열람 링크 절대 URL.
        brand: :func:`ka.resolve_brand` 결과(``LAHOM``/``HAUD``).

    Returns:
        문자앱에 채울 본문 문자열.
    """
    variables = share_alimtalk_variables(order, kind=kind, token='', brand=brand)
    customer = variables['#{고객명}']
    kind_label = variables['#{문서종류}']
    days = variables['#{유효기간}']
    manager = variables['#{담당자}']
    manager_phone = variables['#{담당자연락처}']
    brand_label = _brand_label(brand)
    lines = [
        '안녕하세요 ' + customer + ' 고객님, ' + brand_label + '입니다.',
        '요청하신 ' + kind_label + ' 열람 링크를 보내드립니다.',
        '',
        '아래 링크를 누르시면 로그인 없이 도면·계약서 등 문서를 확인하고 다운로드하실 수 있습니다.',
        url,
        '',
        '유효기간 : ' + days + '일',
        '담당자 : ' + manager,
        '담당자 연락처 : ' + manager_phone,
    ]
    return '\n'.join(lines)
