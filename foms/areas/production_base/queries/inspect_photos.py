"""저장소 파일이 최종 검수 사진인지 찾아본다."""

from __future__ import annotations

from typing import Any

from foms.services.files.list_thumb import list_thumb_source_key
from models import ProductionInspectPhoto


def is_inspect_photo_key(db: Any, key: str) -> bool:
    """저장 key 가 최종 검수 사진의 파일인지. 지운 사진과 작은 그림도 검수 사진으로 본다."""
    source = list_thumb_source_key(key) or key
    return db.query(ProductionInspectPhoto.id).filter(ProductionInspectPhoto.storage_key == source).first() is not None
