"""상담 먼저 알림톡이 쓰는 문서 이름표."""

from __future__ import annotations

#: 공유 링크 종류 → 상담으로 보낼 문서.
_KIND_TO_DOCS = {"drawing": "drawing", "estimate": "estimate", "bundle": "both"}

#: 알림톡 ``#{문서종류}`` 와 상담 안내 글에 쓰는 이름.
DOC_LABELS = {"drawing": "도면", "estimate": "계약서", "both": "도면·계약서"}


def docs_for_kind(kind: str) -> str:
    """공유 링크 종류를 상담으로 보낼 문서(``drawing``/``estimate``/``both``)로 바꾼다."""
    return _KIND_TO_DOCS.get(kind, "drawing")
