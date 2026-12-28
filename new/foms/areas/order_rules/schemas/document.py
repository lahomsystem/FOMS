"""JSONB 칸에 든 주문 문서를 dict 로 읽는다."""

import json
import logging

logger = logging.getLogger(__name__)


def ensure_dict(data):
    """JSONB 필드가 문자열로 오인될 경우를 대비해 딕셔너리로 확실히 변환"""
    if not data:
        return {}
    if isinstance(data, dict):
        return data
    if isinstance(data, str):
        try:
            return json.loads(data)
        except Exception:  # noqa: BLE001 — 깨진 문서 한 건 때문에 화면이 멈추면 안 된다
            logger.info("주문 문서 글을 풀지 못해 빈 문서로 본다", exc_info=True)  # 깨진 문서는 목록 줄마다 올 수 있다
            return {}
    return {}
