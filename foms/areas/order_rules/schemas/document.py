"""JSONB 칸에 든 주문 문서를 dict 로 읽는다."""

import json


def _ensure_dict(data):
    """JSONB 필드가 문자열로 오인될 경우를 대비해 딕셔너리로 확실히 변환"""
    if not data:
        return {}
    if isinstance(data, dict):
        return data
    if isinstance(data, str):
        try:
            return json.loads(data)
        except Exception:  # noqa: BLE001 — 깨진 문서 한 건 때문에 화면이 멈추면 안 된다
            return {}
    return {}
