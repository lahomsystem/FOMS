"""auto_advance_early.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

#: 시공일이 되면 시공으로 옮길 앞 단계(``erp_stage_code`` 값 — 한글 옛 값 포함).
EARLY_STAGE_CODES = ("DRAWING", "CONFIRM", "도면", "컨펌")
DATE_PATTERN = r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
