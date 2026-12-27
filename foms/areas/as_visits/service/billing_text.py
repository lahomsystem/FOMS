"""유상 · 무상 표시에 쓸 글과 기록 칸의 글을 만든다."""

from __future__ import annotations

from typing import Any

from foms.areas.as_visits.service.content import as_content_html_to_text

_AS_BILLING_TYPE_LABELS = {'free': '무상', 'paid': '유상', 'undecided': '미정'}


def as_billing_badge_kind(billing: Any) -> str | None:
    """상태 셀 billing 배지 종류. 무상(확정 여부 무관)은 None(무배지).

    목록 렌더와 판정 변경 API 응답이 같은 배지를 그리도록 공개 SSOT다.

    Args:
        billing: ``structured_data.shipment.as_billing`` 값(비 dict면 무상 취급).

    Returns:
        'paid' | 'paid_unconfirmed' | 'undecided' | None.
    """
    b = billing if isinstance(billing, dict) else {}
    btype = str(b.get('type') or 'free').lower()
    if btype == 'paid':
        return 'paid' if b.get('confirmed') is True else 'paid_unconfirmed'
    if btype == 'undecided':
        return 'undecided'
    return None


def as_billing_state_text(billing: Any) -> str:
    """타임라인 헤더의 현재 판정 1줄 표기(서버 렌더와 판정 변경 응답 공용 SSOT).

    Args:
        billing: ``structured_data.shipment.as_billing`` 값(비 dict면 무상 추정).

    Returns:
        '유상 확정 · 150,000원' / '무상 추정' / '미정' 형태의 표기.
    """
    b = billing if isinstance(billing, dict) else {}
    btype = str(b.get('type') or 'free').lower()
    if btype == 'undecided':
        return '미정'
    text = "%s %s" % (
        _AS_BILLING_TYPE_LABELS.get(btype, btype),
        '확정' if b.get('confirmed') is True else '추정',
    )
    amount = b.get('amount')
    if btype == 'paid' and isinstance(amount, int) and amount > 0:
        text = f"{text} · {amount:,}원"
    return text


def _timeline_cell_text(entry: dict[str, Any] | None) -> str:
    """타임라인 항목 → PC 셀 요약용 1줄 plain text.

    템플릿 `striptags`는 태그를 지우기만 해 블록 경계를 잃는다 —
    `<div>1줄</div><div>2줄</div>`이 "1줄2줄"로 붙어 서로 다른 기록이 한 단어가 됐다.
    항목 `text`는 저장 시점에 이미 sanitize를 통과했으므로 재-sanitize 없이 텍스트화한다.

    Args:
        entry: decorate_entry를 통과한 타임라인 항목 dict. None이면 빈 문자열.

    Returns:
        블록 경계가 공백으로 보존된 1줄 텍스트(셀은 text-truncate 1줄 표시).
    """
    if not entry:
        return ''
    return as_content_html_to_text(entry.get('text'), already_sanitized=True).replace('\n', ' ')


def apply_timeline_cell_text(view: dict[str, Any]) -> None:
    """타임라인 뷰에 PC 셀 요약 텍스트 2종(앵커·최근 1건)을 in-place로 채운다.

    행 루프에서 1회만 계산해 템플릿이 그대로 소비한다(hot path 재파싱 금지).

    Args:
        view: build_as_timeline_view 결과 dict.
    """
    anchor = view['reception'] or (view['legacy'][0] if view['legacy'] else None)
    view['cell_anchor_text'] = _timeline_cell_text(anchor)
    view['cell_recent_text'] = _timeline_cell_text(view['stream'][0] if view['stream'] else None)
