"""알림톡과 문자를 보내는 바깥 서비스에 묻고 보낸다."""

from __future__ import annotations

import os

from foms.areas.alimtalk.schemas.template import _node
from foms.services.outbound_msg_guard import BLOCKED_ERROR_CODE, OutboundMessageBlocked, ensure_recipient_allowed

#: 벤더 예외 → 이력 error 코드(스펙 §6.7). 위에서부터 먼저 맞는 것을 쓴다.
_ERROR_SIGNATURES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("auth", ("unauthorized", "invalidapikey", "apikey", "signature", "forbidden", "authenticat")),
    ("balance", ("balance", "잔액", "충전", "point")),
    ("template_mismatch", ("template", "variable", "치환", "pfid", "profile", "kakaooption")),
    ("invalid_phone", ("phone", "receiver", "recipient", "수신번호")),
    ("length_exceeded", ("length", "byte", "초과")),
    ("network", ("timeout", "connect", "network", "unavailable", "temporarily")),
)

#: handler 가 예외로 올려 워커 재시도할 오류. 그 외(템플릿 불일치 등)는 DONE 으로 닫아
#: 같은 본문을 10번 보내지 않는다. ``not_configured`` 는 SIDEFX env 누락일 수 있어 재시도.
_RETRYABLE_SEND_ERRORS = frozenset({"network", "unknown", "balance", "auth", "not_configured"})

#: 발신번호·발신프로필 env 접미사로 쓰는 브랜드 코드(:func:`resolve_brand` 반환값).
_BRANDS = ("LAHOM", "HAUD")


def _env(name: str) -> str:
    """환경변수를 strip 해서 읽는다(미설정이면 빈 문자열)."""
    return (os.getenv(name) or "").strip()


def _env_flag(name: str) -> bool:
    """env 플래그 truthy 판정(1/true/yes/on)."""
    return _env(name).lower() in {"1", "true", "yes", "on"}


def _mask_phone(digits: str) -> str:
    """로그용 전화번호 마스킹(``01024736730`` → ``010****6730``)."""
    return f"{digits[:3]}****{digits[-4:]}" if len(digits) >= 7 else "***"


def sender_phone(brand: str) -> str:
    """브랜드 발신번호를 결정한다(T14 — 라홈 1566-0792 / 하우드 1566-0703).

    Args:
        brand: :func:`resolve_brand` 결과(``LAHOM``/``HAUD``).

    Returns:
        ``SOLAPI_SENDER_PHONE_{brand}`` 우선, 없으면 구 단일 env ``SOLAPI_SENDER_PHONE``
        폴백(둘 다 없으면 빈 문자열). SMS/LMS 대체발송의 발신번호로 쓰인다.
        문자 공유(:mod:`foms.api.share`)는 담당자 개인번호가 ①순위라 규칙이 다르다.
    """
    return _env(f"SOLAPI_SENDER_PHONE_{brand}") or _env("SOLAPI_SENDER_PHONE")


def is_configured(brand: str | None = None) -> bool:
    """Solapi 공통 자격증명(API 키·시크릿·발신번호)이 설정됐는지 반환한다.

    Args:
        brand: 지정하면 그 브랜드로 실제 발신 가능한지까지 본다(브랜드 전용 번호 ∨
            구 폴백). 생략하면 브랜드 무관 공통 판정(구 env ∨ 브랜드 번호 중 하나).

    Returns:
        설정 완료 여부. 브랜드 발신프로필/템플릿은 여기서 보지 않는다 — 브랜드별
        단계 가동(D3)을 위해 :func:`brand_config` 가 따로 판정한다.
    """
    if not (_env("SOLAPI_API_KEY") and _env("SOLAPI_API_SECRET")):
        return False
    if brand:
        return bool(sender_phone(brand))
    return bool(_env("SOLAPI_SENDER_PHONE") or any(sender_phone(b) for b in _BRANDS))


def resolve_brand(sd: dict | None) -> str:
    """발주사명으로 브랜드를 판정한다.

    Args:
        sd: 주문 structured_data.

    Returns:
        ``parties.orderer.name`` 에 '라홈'이 있으면 ``'LAHOM'``, 그 외 전부 ``'HAUD'``
        (도면 로고 규칙 ``drawing_wizard_defaults._resolve_logo`` 와 동일 판정).
    """
    name = str(_node(sd, "parties", "orderer").get("name") or "")
    return "LAHOM" if "라홈" in name else "HAUD"


def brand_config(brand: str) -> dict[str, str] | None:
    """브랜드 발신프로필·템플릿 쌍을 env 에서 읽는다.

    Args:
        brand: :func:`resolve_brand` 결과(``LAHOM``/``HAUD``).

    Returns:
        ``{'pf_id': ..., 'template_id': ...}``. 쌍 중 하나라도 없으면 ``None``
        (해당 브랜드 건은 발송 스킵 — 템플릿 승인 전 안전 스킵).
    """
    pf_id = _env(f"SOLAPI_PF_ID_{brand}")
    template_id = _env(f"SOLAPI_TEMPLATE_MEASURE_ID_{brand}")
    if not (pf_id and template_id):
        return None
    return {"pf_id": pf_id, "template_id": template_id}


def _solapi_send(
    *,
    to: str,
    from_: str,
    pf_id: str,
    template_id: str,
    variables: dict[str, str],
    disable_sms: bool = False,
) -> str | None:
    """Solapi SDK 호출부(테스트 monkeypatch 격리 지점).

    Args:
        to: 수신 휴대폰(숫자만).
        from_: 사전 등록 발신번호 — SMS/LMS 대체발송(failover) 전제라 필수.
        pf_id: 브랜드 발신프로필 키.
        template_id: 심사 통과 템플릿 id.
        variables: ``{'#{고객명}': '임다슬', ...}`` 치환 변수.
        disable_sms: 카톡 실패 때 문자 대체발송을 끈다. 링크 없는 '상담 먼저' 템플릿은
            문자로 가면 누를 버튼이 없어 쓸모가 없으므로 끈다(설계서 2026-10-20 Q4).

    Returns:
        벤더 message id(없으면 group id). 실패는 예외로 올라온다(시험 서버에서 막은 번호 포함).
    """
    ensure_recipient_allowed(to)
    from solapi import SolapiMessageService
    from solapi.model import KakaoOption, RequestMessage

    service = SolapiMessageService(_env("SOLAPI_API_KEY"), _env("SOLAPI_API_SECRET"))
    # 끌 때만 넘긴다 — 기존 발송은 지금처럼 벤더 기본값(대체발송 켜짐)에 맡긴다.
    extra = {"disable_sms": True} if disable_sms else {}
    kakao_option = KakaoOption(pf_id=pf_id, template_id=template_id, variables=variables, **extra)
    response = service.send(
        RequestMessage(
            from_=from_,
            to=to,
            kakaoOptions=kakao_option,
        )
    )
    for item in getattr(response, "message_list", None) or []:
        if getattr(item, "message_id", None):
            return str(item.message_id)
    return str(getattr(getattr(response, "group_info", None), "group_id", "") or "") or None


def _solapi_send_text(*, to: str, from_: str, text: str) -> str | None:
    """Solapi 순수 문자(SMS/LMS) 호출부 — 공유 링크 발송(Phase A T8, 테스트 격리 지점).

    KakaoOption 없음. 발신번호는 Solapi 사전 등록 전제 — 미등록 번호는 벤더 예외로
    올라와 ``_classify_error`` 가 표면화한다(조용한 실패 없음).

    Args:
        to: 수신 휴대폰(숫자만).
        from_: 발신번호(개인 등록 번호 또는 회사 대표번호).
        text: 발송 본문(고정 문구 + 공유 URL — 단축 URL 금지).

    Returns:
        벤더 message id(없으면 group id). 실패는 예외로 올라온다(시험 서버에서 막은 번호 포함).
    """
    ensure_recipient_allowed(to)
    from solapi import SolapiMessageService
    from solapi.model import RequestMessage

    service = SolapiMessageService(_env("SOLAPI_API_KEY"), _env("SOLAPI_API_SECRET"))
    response = service.send(RequestMessage(from_=from_, to=to, text=text))
    for item in getattr(response, "message_list", None) or []:
        if getattr(item, "message_id", None):
            return str(item.message_id)
    return str(getattr(getattr(response, "group_info", None), "group_id", "") or "") or None


def _classify_error(exc: BaseException) -> str:
    """벤더 예외를 이력 error 코드로 분류한다(스펙 §6.7, 미분류는 ``unknown``)."""
    if isinstance(exc, OutboundMessageBlocked):  # 보내지 않았다 — 재시도 대상 아님
        return BLOCKED_ERROR_CODE
    if isinstance(exc, (TimeoutError, OSError)):  # ConnectionError 포함
        return "network"
    text = " ".join(str(a) for a in (getattr(exc, "args", None) or (exc,))).lower()
    for code, keywords in _ERROR_SIGNATURES:
        if any(keyword in text for keyword in keywords):
            return code
    return "unknown"


def is_alimtalk_retryable_error(error: str | None) -> bool:
    """SIDEFX handler 가 워커 재시도를 올려야 하는 발송 오류인지 반환한다."""
    return error in _RETRYABLE_SEND_ERRORS


#: Solapi 그룹 id 접두(메시지 id 는 ``M4V``). 이력의 ``message_id`` 칸에 그룹 id 가 들어 있으면
#: 조회도 그룹 기준으로 해야 한다.
_SOLAPI_GROUP_ID_PREFIX = "G4V"


def _solapi_lookup_channel(message_id: str) -> str | None:
    """벤더에 메시지 1건을 조회해 실제 나간 채널(``type``)을 돌려준다.

    격리된 호출부다 — 테스트는 이 함수를 monkeypatch 해 네트워크 없이 돈다
    (:func:`_solapi_send` 선례).

    Args:
        message_id: 발송 시 저장한 벤더 id. 발송 응답에 메시지 목록이 없으면
            ``_solapi_send`` 가 그룹 id(``G4V…``)를 대신 남기므로 둘 다 올 수 있다.

    Returns:
        ``'ATA'``(카톡) · ``'SMS'``/``'LMS'``(문자 대체발송) 등 벤더 type. 벤더가 그
        메시지를 모르면 ``None``. 호출 실패는 예외로 올라온다.
    """
    from solapi import SolapiMessageService
    from solapi.model.request.messages.get_messages import GetMessagesRequest

    service = SolapiMessageService(_env("SOLAPI_API_KEY"), _env("SOLAPI_API_SECRET"))
    # 그룹 id 를 messageId 로 물으면 벤더가 ValidationError 로 거절한다(2026-08-19~10-01
    # 운영 164건 전부 실패). 측정 알림톡은 그룹당 수신자 1명이라 그룹 조회 = 그 1건이다.
    if message_id.startswith(_SOLAPI_GROUP_ID_PREFIX):
        request = GetMessagesRequest(group_id=message_id)
    else:
        request = GetMessagesRequest(message_id=message_id)
    response = service.get_messages(request)
    for item in (getattr(response, "message_list", None) or {}).values():
        kind = getattr(item, "type", None)
        if kind:
            return str(kind).upper()
    return None


def _solapi_lookup_status(message_id: str) -> str | None:
    """벤더에 메시지 1건을 조회해 결과 코드(``statusCode``)를 돌려준다.

    '상담 먼저' 알림톡은 문자 대체발송을 끄고 보내므로, 카톡이 실패했는지는 이 코드로만
    안다 — ``4000`` 수신 완료, ``2000``/``3000`` 접수·전송 중, 그 밖은 실패.
    :func:`_solapi_lookup_channel` 과 같은 격리 지점이다(테스트 monkeypatch).

    Args:
        message_id: 발송 때 남긴 벤더 id(메시지 id 또는 그룹 id).

    Returns:
        결과 코드 문자열. 벤더가 그 메시지를 모르면 ``None``. 호출 실패는 예외로 올라온다.
    """
    from solapi import SolapiMessageService
    from solapi.model.request.messages.get_messages import GetMessagesRequest

    service = SolapiMessageService(_env("SOLAPI_API_KEY"), _env("SOLAPI_API_SECRET"))
    if message_id.startswith(_SOLAPI_GROUP_ID_PREFIX):
        request = GetMessagesRequest(group_id=message_id)
    else:
        request = GetMessagesRequest(message_id=message_id)
    response = service.get_messages(request)
    for item in (getattr(response, "message_list", None) or {}).values():
        code = getattr(item, "status_code", None)
        if code:
            return str(code)
    return None
