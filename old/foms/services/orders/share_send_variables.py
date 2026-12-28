"""공유 링크 알림톡 · 문자 발송에 쓰는 발신번호 결정과 템플릿 변수 조립.

원래 ``foms/api/share.py`` 의 비공개 함수였다. 지방 주문 자동 발송(워커)이 같은 규칙을 써야 해서
서비스 층으로 옮겼다 — 서비스가 API 를 import 하지 않는 규칙을 지키기 위해서다.
``foms/api/share.py`` 는 같은 이름으로 다시 가져다 쓴다(동작 변경 없음).
"""

from __future__ import annotations

import logging
import re
from typing import Any, Optional

from sqlalchemy import func

from db import db_session
from foms.services import kakao_alimtalk as ka
from foms.services import order_share as share_service
from foms.services import share_consult
from foms.services.erp_shipment_settings import load_erp_shipment_settings
from foms.services.orders.drawing_customer_send import share_doc_label
from models import Order, User

logger = logging.getLogger(__name__)

#: send-sms 멱등 시간버킷(초) — 같은 버킷 내 재요청은 outbox UNIQUE 가 DB 로 차단(플랜 §1).
_SMS_BUCKET_SECONDS = 5

def _manager_sender_phone(order: Order) -> Optional[str]:
    """주문 담당자(``manager_name``)와 이름이 일치하는 활성 사용자의 sender_phone.

    동명이인은 id 오름차순 첫 등록자. 담당자 없음·미등록이면 ``None``.

    Args:
        order: 대상 주문.

    Returns:
        등록 발신번호 또는 ``None``.
    """
    manager = (order.manager_name or '').strip()
    if not manager:
        return None
    matched = (
        db_session.query(User)
        .filter(func.trim(User.name) == manager, User.is_active.is_(True),
                User.sender_phone.isnot(None))
        .order_by(User.id.asc())
        .first()
    )
    phone = ((matched.sender_phone if matched else None) or '').strip()
    return phone or None


def _settings_manager_phone(order: Order) -> Optional[str]:
    """출고설정 실측담당자 목록(``measurement_manager``)에서 담당자 전화번호를 찾는다.

    ``users.sender_phone`` 은 솔라피에 등록된 **발신** 번호라 등록 절차를 거친 사람만
    갖는다. 반면 이 목록은 실무가 이미 이름·전화로 관리하고 있어 표시용 연락처의
    현실적인 정본이다 — 그래서 **표시 전용**이고 발신번호로는 쓰지 않는다
    (미등록 번호를 from 으로 쓰면 발송 자체가 실패한다).

    이름 비교는 양쪽 모두 공백을 걷어낸 뒤 한다 — 설정 입력과 주문 입력이 서로 다른
    화면이라 공백 하나로 조용히 어긋나는 걸 막는다.

    Args:
        order: 대상 주문.

    Returns:
        등록된 전화번호(표시 형식 그대로) 또는 ``None``.
    """
    manager = (order.manager_name or '').strip()
    if not manager:
        return None
    try:
        settings = load_erp_shipment_settings() or {}
    except Exception:  # pragma: no cover - 설정 조회 실패가 발송을 막지는 않는다
        logger.warning('출고설정 담당자 연락처 조회 실패', exc_info=True)
        return None
    for entry in settings.get('measurement_manager') or []:
        if not isinstance(entry, dict):
            continue
        if str(entry.get('name') or '').strip() != manager:
            continue
        phone = str(entry.get('phone') or '').strip()
        if phone:
            return phone
    return None


def _resolve_sender(order: Order, brand: str) -> tuple[Optional[str], Optional[str]]:
    """발신번호 3단 우선순위 결정(T8.1 — 원장 '문자 발신번호 확정' 섹션이 정본).

    지방 주문이면 그 앞에 본사 CS 번호가 온다(안내 연락처와 같은 번호 — 2026-08-25).
    ① 주문 담당자(``manager_name``)와 이름이 일치하는 활성 사용자의 ``sender_phone``
    (발송 버튼 누른 직원 기준 아님 — 동명이인은 id 오름차순 첫 등록자) ② 브랜드
    대표번호 ``SOLAPI_SENDER_PHONE_{brand}`` ③ 구 ``SOLAPI_SENDER_PHONE`` 최후 폴백.
    ② 벤더 실패 시 백업 재시도는 :func:`_send_sms_with_fallback` 가 담당한다.

    Args:
        order: 대상 주문(담당자명 조회).
        brand: :func:`ka.resolve_brand` 결과(``LAHOM``/``HAUD``).

    Returns:
        ``(발신번호, 출처)`` — 출처는 ``regional_cs``/``manager``/``brand``/``legacy``.
        결정 불가면 ``(None, None)`` (호출자가 503 처리).
    """
    if _is_regional_order(order):
        # 지방 주문은 안내 연락처가 본사 CS 다. 카톡이 실패해 문자로 대체발송될 때
        # 발신번호가 담당자 번호면 고객 화면에는 두 번호가 따로 뜬다 — 같은 번호로 맞춘다
        # (사용자 결정 2026-08-25). 벤더에는 숫자만 넘긴다.
        digits = re.sub(r'\D', '', _regional_contact_phone(brand))
        if digits:
            return digits, 'regional_cs'
    phone = _manager_sender_phone(order)
    if phone:
        return phone, 'manager'
    phone = ka._env(f'SOLAPI_SENDER_PHONE_{brand}')
    if phone:
        return phone, 'brand'
    phone = ka._env('SOLAPI_SENDER_PHONE')
    if phone:
        return phone, 'legacy'
    return None, None


#: 지방(협력사 시공) 주문의 안내 연락처 — 브랜드별 본사 CS 대표번호(사용자 결정 2026-08-25).
#: 발주사에 '라홈'이 들어가면 라홈, 그 외 전부 하우드다(:func:`ka.resolve_brand` 규칙).
_REGIONAL_CONTACT_PHONE_DEFAULTS = {
    'LAHOM': '1566-0792',
    'HAUD': '1566-0703',
}

#: 대표번호가 바뀌면 코드 재배포 없이 갈아끼우는 env 접두(뒤에 브랜드가 붙는다).
_REGIONAL_CONTACT_PHONE_ENV_PREFIX = 'FOMS_REGIONAL_CONTACT_PHONE_'


def _is_regional_order(order: Order) -> bool:
    """지방(협력사 시공) 주문인지 — 안내 문구·발신번호를 본사 CS 로 돌리는 기준."""
    return bool(getattr(order, 'is_regional', False))


def _regional_contact_phone(brand: str) -> str:
    """지방 주문 안내에 쓸 본사 CS 대표번호(표시 형식 그대로).

    Args:
        brand: :func:`ka.resolve_brand` 결과(``LAHOM``/``HAUD``).

    Returns:
        브랜드 대표번호. 모르는 브랜드는 하우드 쪽으로 떨어뜨린다(라홈 외 전부 하우드).
    """
    fallback = _REGIONAL_CONTACT_PHONE_DEFAULTS.get(
        brand, _REGIONAL_CONTACT_PHONE_DEFAULTS['HAUD'])
    return ka._env(_REGIONAL_CONTACT_PHONE_ENV_PREFIX + brand) or fallback


def _share_contact_name(order: Order) -> str:
    """고객에게 보여줄 담당자 표기.

    지방 주문은 번호가 본사 CS 인데 이름만 현장 담당자면 고객이 누구에게 연락하는지
    헷갈린다 — 이름도 '고객센터' 로 맞춘다(사용자 결정 2026-08-25).
    """
    if _is_regional_order(order):
        return '고객센터'
    return (order.manager_name or '').strip() or '고객센터'


def _share_contact_phone(order: Order, brand: str) -> str:
    """고객에게 **보여줄** 문의 연락처.

    지방 주문은 협력사가 시공하지만 도면 컨펌은 본사 CS 가 받는다. 현장 담당자 번호를
    안내하면 컨펌 문의가 CS 를 건너뛰므로, 지방 주문에는 본사 대표번호를 넣는다
    (사용자 결정 2026-08-25). 그 외에는 담당자 등록번호(``users.sender_phone``) →
    출고설정 실측담당자 목록의 전화번호 → 브랜드 대표 → 구 폴백 순이다.
    **발신번호와 달리** 표시용은 솔라피 등록 여부와 무관하므로 설정 목록을 함께 본다.

    Args:
        order: 대상 주문.
        brand: :func:`ka.resolve_brand` 결과(``LAHOM``/``HAUD``).

    Returns:
        표시용 연락처 문자열(빈값 금지 — 알림톡 변수는 비울 수 없다).
    """
    if _is_regional_order(order):
        return _regional_contact_phone(brand)
    return (
        _manager_sender_phone(order)
        or _settings_manager_phone(order)
        or ka._env(f'SOLAPI_SENDER_PHONE_{brand}')
        or ka._env('SOLAPI_SENDER_PHONE')
        or '고객센터'
    )


def _share_alimtalk_variables(order: Order, *, kind: str, token: str,
                              brand: str) -> dict[str, str]:
    """공유 알림톡 템플릿 변수(심사 승인 템플릿과 1:1 — 빈값 금지 폴백 포함).

    담당자/연락처 폴백 = "고객센터"/브랜드 대표번호(원장 결정 2026-08-13). 토큰은
    버튼 WL ``https://<운영 도메인>/s/#{토큰}`` 의 경로 변수다.

    Args:
        order: 대상 주문.
        kind: 공유 종류(drawing/estimate).
        token: 토큰 원문(재해시 검증 완료 전제).
        brand: :func:`ka.resolve_brand` 결과.

    Returns:
        ``{'#{고객명}': ..., ...}`` 치환 dict.
    """
    sd = order.structured_data or {}
    customer = str(ka._node(sd, 'parties', 'customer').get('name') or '').strip() or '고객'
    manager = _share_contact_name(order)
    manager_phone = _share_contact_phone(order, brand)
    return {
        '#{고객명}': customer,
        '#{문서종류}': share_doc_label(sd, kind),
        '#{유효기간}': str(share_service.token_days()),
        '#{담당자}': manager,
        '#{담당자연락처}': manager_phone,
        '#{토큰}': token,
    }


#: 버튼 2개짜리 통합 템플릿 env 접두(뒤에 브랜드가 붙는다). 심사 승인 뒤 이 env 를 넣으면
#: bundle 발송이 '링크 1개' 에서 '도면·계약서 버튼 2개' 로 갈아탄다 — 코드 변경 없이 env 스위치.
_BOTH_TEMPLATE_ENV_PREFIX = 'SOLAPI_TEMPLATE_SHARE_BOTH_ID_'


def _both_template_id(brand: str) -> str:
    """브랜드별 통합(버튼 2개) 템플릿 id. 미설정이면 빈 문자열(= 구 경로 유지)."""
    return ka._env(_BOTH_TEMPLATE_ENV_PREFIX + brand)


def _share_both_variables(order: Order, *, drawing_token: str, estimate_token: str,
                          brand: str) -> dict[str, str]:
    """버튼 2개 템플릿 변수(승인 템플릿과 1:1).

    문서종류는 본문에 고정 문구로 들어가므로 변수가 없고, 토큰이 둘이다.

    Args:
        order: 대상 주문.
        drawing_token: 도면 링크 토큰 원문.
        estimate_token: 계약서 링크 토큰 원문.
        brand: :func:`ka.resolve_brand` 결과.

    Returns:
        치환 dict — 빈값 금지 폴백은 :func:`_share_alimtalk_variables` 와 같은 규칙.
    """
    sd = order.structured_data or {}
    customer = str(ka._node(sd, 'parties', 'customer').get('name') or '').strip() or '고객'
    return {
        '#{고객명}': customer,
        '#{유효기간}': str(share_service.token_days()),
        '#{담당자}': _share_contact_name(order),
        '#{담당자연락처}': _share_contact_phone(order, brand),
        '#{도면토큰}': drawing_token,
        '#{계약서토큰}': estimate_token,
    }


def _share_consult_variables(order: Order, *, kind: str, code: str,
                             brand: str) -> dict[str, str]:
    """'상담 먼저' 템플릿 변수(승인 템플릿과 1:1 — 링크 토큰 없음).

    주문번호·확인코드는 고객이 [문서 받기]를 누르면 본문째 채널톡 상담에 올라오고,
    :func:`share_consult.handle_user_chat_message` 가 둘을 맞춰 본 뒤 링크를 보낸다.

    Args:
        order: 대상 주문.
        kind: 공유 링크 종류 — ``#{문서종류}`` 가 이것으로 정해진다.
        code: 이번 발송의 확인코드 원문.
        brand: :func:`ka.resolve_brand` 결과.

    Returns:
        치환 dict — 빈값 금지 폴백은 :func:`_share_alimtalk_variables` 와 같은 규칙.
    """
    sd = order.structured_data or {}
    customer = str(ka._node(sd, 'parties', 'customer').get('name') or '').strip() or '고객'
    return {
        '#{고객명}': customer,
        '#{문서종류}': share_consult.DOC_LABELS[share_consult.docs_for_kind(kind)],
        '#{주문번호}': str(order.id),
        '#{확인코드}': code,
        '#{담당자}': _share_contact_name(order),
        '#{담당자연락처}': _share_contact_phone(order, brand),
    }


def _issue_pair_tokens(order: Order, *, session: Any = None) -> tuple[Any, str, Any, str]:
    """버튼 2개 발송용 도면·계약서 링크를 새로 발급한다(커밋은 호출자 몫).

    계약서 링크는 발급 시점 동결 스냅샷을 동반한다 — 단독 발급과 같은 규칙(D6).

    Args:
        order: 대상 주문.
        session: DB 세션(생략하면 요청 세션).

    Returns:
        ``(도면 row, 도면 토큰, 계약서 row, 계약서 토큰)``.

    Raises:
        share_service.SnapshotTooLargeError: 견적 항목이 스냅샷 상한을 넘을 때.
    """
    db = session if session is not None else db_session  # 워커는 자기 세션을 넘긴다
    drawing_row, drawing_token = share_service.create_share_token(
        db, order.id, 'drawing')
    snapshot = share_service.build_estimate_snapshot(order)
    estimate_row, estimate_token = share_service.create_share_token(
        db, order.id, 'estimate', snapshot=snapshot)
    return drawing_row, drawing_token, estimate_row, estimate_token
