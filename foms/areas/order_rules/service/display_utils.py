"""주문을 화면에 보일 때 쓰는 작은 도구."""

from __future__ import annotations

import json
from typing import Any

from foms.services.error_logging import log_handled_exception

_KEY_TO_KOREAN = {
    'product_name': '제품명', 'standard': '규격', 'internal': '내부',
    'color': '색상', 'option_detail': '상세옵션', 'handle': '손잡이',
    'misc': '기타', 'quote': '견적내용'
}
_KOREAN_TO_KEY = {v: k for k, v in _KEY_TO_KOREAN.items()}


def _joined(parts: list[str], empty: Any) -> Any:
    """'이름: 값' 조각을 쉼표로 잇는다. 조각이 없으면 empty 를 돌려준다."""
    return ", ".join(parts) if parts else empty


def _direct_text(details: Any, original: Any) -> Any:
    """직접 입력한 옵션을 정한 칸 차례대로 적는다. 칸 묶음이 아니면 받은 글을 그대로 보인다."""
    if not isinstance(details, dict):
        return original
    parts = [f"{name}: {details.get(key)}" for key, name in _KEY_TO_KOREAN.items() if details.get(key)]
    return _joined(parts, "옵션 정보 없음")


def _online_text(summary: Any, original: Any) -> Any:
    """온라인 옵션 요약의 줄바꿈을 화면용으로 바꾼다. 요약이 글이 아니면 받은 글을 그대로 보인다."""
    if not summary:
        return "온라인 옵션 요약 없음"
    return summary.replace('\n', '<br>') if isinstance(summary, str) else original


def _dict_text(data: dict, original: Any) -> Any:
    """사전 모양 옵션을 종류(직접 · 온라인 · 옛 모양)에 맞게 적는다."""
    if data.get("option_type") == "direct" and "details" in data:
        return _direct_text(data["details"], original)
    if data.get("option_type") == "online" and "online_options_summary" in data:
        return _online_text(data["online_options_summary"], original)
    if any(key in data for key in _KEY_TO_KOREAN):
        parts = [f"{_KEY_TO_KOREAN[key]}: {value}" for key, value in data.items() if value and key in _KEY_TO_KOREAN]
        return _joined(parts, "옵션 정보 없음 (구)")
    if any(key in data for key in _KOREAN_TO_KEY):
        parts = [f"{key}: {value}" for key, value in data.items() if value and key in _KOREAN_TO_KEY]
        return _joined(parts, "옵션 정보 없음 (구-한글)")
    parts = [f"{key}: {value}" for key, value in data.items() if isinstance(value, (str, int, float))]
    return _joined(parts, original)


def format_options_for_display(options_json_str: Any) -> str:
    """옵션 JSON을 한글 표시용 문자열로 변환."""
    if not options_json_str:
        return ""
    try:
        options_data = json.loads(options_json_str)
        if isinstance(options_data, dict):
            return _dict_text(options_data, options_json_str)
        return str(options_data)
    except json.JSONDecodeError:
        return options_json_str if options_json_str else "옵션 정보 없음"
    except Exception:  # noqa: BLE001 — 옵션을 못 읽어도 화면은 연다
        log_handled_exception("옵션을 화면 글로 바꾸다가 실패했다")
        return options_json_str if options_json_str else "옵션 처리 오류"
