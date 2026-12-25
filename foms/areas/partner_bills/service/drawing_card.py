"""명세서 옆에 보일 도면 한 장의 값."""

from __future__ import annotations

from typing import Any

from foms.api.files.routes import build_file_view_url
from foms.services.files.list_thumb import list_thumb_url
from foms.services.orders.upload_ticket import _file_type as attachment_file_type


def drawing_card(no: int, f: dict) -> dict[str, Any]:
    """최종 도면 한 장 — 그림이면 썸네일로 보인다(협력사 주문 도면 탭과 같은 판정 · 같은 보기 주소).

    ``url`` = 원본(큰 그림 · 누르면 원본), ``thumb_url`` = 98x62 띠 칸 ``<img src>`` 전용 320px 작은 그림 길
    (SPEC 2026-11-19, 만들 수 없는 key 면 원본).
    """
    name = f.get("filename") or f.get("name") or str(f.get("key") or "").rsplit("/", 1)[-1] or f"{no}번 도면"
    url = build_file_view_url(f["key"])
    return {"name": f"{no}번 · {name}", "url": url, "thumb_url": list_thumb_url(f["key"]) or url,
            "is_image": attachment_file_type(name) == "image"}
