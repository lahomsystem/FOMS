"""주문 이미지 섹션 'AS' 에 보여 줄 도면팀 AS 도면(순수 계산 — 조회 · 쓰기 없음).

설계서 ``docs/specs/2026-12-24-as-request-drawer-flow_SPEC.md`` §4. 파일을 첨부로 복사하지 않고 차수에 적힌 것을 읽기만 한다.
첨부 목록 API(주문 화면)와 폰 주문 상세가 함께 쓴다.
"""
from __future__ import annotations

import os
from typing import Any, Mapping, Optional

from foms.services.auth.partner_scope import is_partner_user
from foms.services.datetime_kst import md_hm
from foms.services.files.list_thumb import mid_thumb_url
from foms.services.orders.as_drawing_sent import sent_rounds
from foms.services.production.part_mark_rules import subject_particle


def _file_view(entry: Mapping[str, Any]) -> dict:
    """화면에 필요한 값만 고른다. 주소는 저장된 값을 믿지 않고 늘 ``key`` 에서 만든다."""
    key = str(entry["key"]).strip()
    filename = str(entry.get("filename") or key.rsplit("/", 1)[-1])
    thumb = mid_thumb_url(key)
    ext = (os.path.splitext(filename)[1] or os.path.splitext(key)[1]).lstrip(".").lower()
    return {
        "key": key,
        "name": str(entry.get("name") or filename),
        "filename": filename,
        "view_url": f"/api/files/view/{key}",
        "download_url": f"/api/files/download/{key}",
        "thumbnail_url": thumb,
        "is_image": thumb is not None,
        "is_pdf": ext == "pdf" or key.lower().endswith(("_pdf", ".pdf")),
    }


def _sent_label(rnd: Mapping[str, Any]) -> str:
    """소제목 옆 작은 글 — "12/24 14:10 · 이도면이 보냄". 모르는 값은 뺀다."""
    who = subject_particle(rnd["sent_by_name"])
    return " · ".join(part for part in (md_hm(rnd["sent_at"]), f"{who} 보냄" if who else "") if part)


def as_round_images(sd: Any, user: Optional[Any]) -> list[dict]:
    """보낸 AS 도면을 차수별로 돌려준다(최근 차수부터). 보내지 않은 파일 · 그만둔 차수는 없다.

    Args:
        sd: 주문 structured_data(읽기만 한다).
        user: 보는 사람. AS 도면 API(``GET /drawing/as``)가 막는 협력사 계정이면 빈 목록이다.
    """
    if user is None or is_partner_user(user) or not isinstance(sd, dict):
        return []
    return [
        {
            "no": rnd["no"],
            "sent_at": rnd["sent_at"],
            "sent_by_name": rnd["sent_by_name"],
            "sent_label": _sent_label(rnd),
            "files": [_file_view(f) for f in rnd["files"]],
        }
        for rnd in sent_rounds(sd)
    ]


def add_as_rounds(categories: list[dict[str, Any]], as_rounds: list[dict]) -> None:
    """폰 주문 상세의 첨부 분류 목록에 AS 도면을 싣는다(제자리에서 고침). AS 분류가 없으면 맨 뒤에 만든다."""
    if not as_rounds:
        return
    cat = next((c for c in categories if c["key"] == "as"), None)
    if cat is None:
        cat = {"key": "as", "label": "AS", "items": [], "count": 0}
        categories.append(cat)
    cat["as_rounds"] = as_rounds
    cat["count"] += sum(len(r["files"]) for r in as_rounds)


__all__ = ["add_as_rounds", "as_round_images"]
