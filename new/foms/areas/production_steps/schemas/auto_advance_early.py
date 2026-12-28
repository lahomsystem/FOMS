"""도면 · 컨펌 단계에 남은 주문을 밤에 넘길 때 쓰는 값."""

from __future__ import annotations

#: 시공일이 되면 시공으로 옮길 앞 단계(``erp_stage_code`` 값 — 한글 옛 값 포함).
EARLY_STAGE_CODES = ("DRAWING", "CONFIRM", "도면", "컨펌")
DATE_PATTERN = r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
