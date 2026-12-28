"""서버 기본 주소(``FOMS_BASE_URL``)를 읽는 유일한 곳.

서비스마다 환경변수가 달라서, 기본값을 코드에 두면 스테이징이 운영 주소로 링크를 보내는 사고가 난다.
값이 없으면 ``None`` 을 돌려준다. 부르는 쪽은 링크가 든 글을 보내지 말고 기록만 남긴다.
"""

from __future__ import annotations

import os

__all__ = ["BASE_URL_ENV", "get_base_url"]

BASE_URL_ENV = "FOMS_BASE_URL"


def get_base_url() -> str | None:
    """끝의 ``/`` 를 뗀 서버 주소. 환경변수가 없거나 비어 있으면 ``None``."""
    value = (os.environ.get(BASE_URL_ENV) or "").strip().rstrip("/")
    return value or None
