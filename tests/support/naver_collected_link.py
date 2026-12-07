"""네이버 COLLECTED 링크 만들기 — 두 시험 파일의 같은 복사본을 모았다(원본 `raw` 는 호출부가 정한다)."""

from __future__ import annotations

from db import db_session
from models import ExternalOrderLink


def collected_link(external_id: str, raw: dict) -> ExternalOrderLink:
    link = ExternalOrderLink(channel="NAVER", external_id=external_id,
                             sync_status="COLLECTED",
                             raw_snapshot=raw)
    db_session.add(link)
    db_session.commit()
    return link
