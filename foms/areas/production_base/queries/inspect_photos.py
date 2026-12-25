"""inspect_photos.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any

from foms.services.files.list_thumb import list_thumb_source_key
from models import ProductionInspectPhoto


def is_inspect_photo_key(db: Any, key: str) -> bool:
    """저장 key 가 최종 검수 사진(지운 것 · 작은 그림 포함)의 파일인지."""
    source = list_thumb_source_key(key) or key
    return db.query(ProductionInspectPhoto.id).filter(ProductionInspectPhoto.storage_key == source).first() is not None
