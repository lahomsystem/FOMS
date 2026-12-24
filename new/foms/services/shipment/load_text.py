"""상차지 값(1 · 2 · 12)을 사람이 읽는 글로 — 본체는 ``item_load`` 에 있고 여기서는 다시 내놓기만 한다."""
from __future__ import annotations

from foms.services.shipment.item_load import BOTH_TEXT, LOAD_BOTH, is_both, load_label

__all__ = ["BOTH_TEXT", "LOAD_BOTH", "is_both", "load_label"]
