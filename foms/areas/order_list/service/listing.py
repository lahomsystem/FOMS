"""주문 목록 한 줄에 보일 값을 고른다."""

import json
import re

#: 목록 비고칸에 해피콜 상태(부재·콜백) 배지를 보이는 단계. 실측(MEASURE)부터는 숨긴다.
HAPPY_CALL_BADGE_STAGES = frozenset({'RECEIVED', 'HAPPYCALL'})


def _extract_orderer_from_options(options_str):
    """레거시 주문 options에서 발주사 추출. online_options_summary 내 '발주사 : X' 패턴."""
    if not options_str:
        return None
    try:
        data = json.loads(options_str) if isinstance(options_str, str) else options_str
        if not isinstance(data, dict):
            return None
        summary = data.get('online_options_summary') or ''
        if not summary:
            return None
        m = re.search(r'발주사\s*:\s*(.+?)(?:\n|$)', summary, re.MULTILINE)
        return m.group(1).strip() if m else None
    except Exception:
        return None
