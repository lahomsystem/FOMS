"""단가표를 고치지 않고 돌려보내는 까닭."""
from __future__ import annotations


class CatalogRefusedError(Exception):
    """보낸 값이 모자라거나 고칠 것이 없다. 글은 화면에 그대로 보인다."""
