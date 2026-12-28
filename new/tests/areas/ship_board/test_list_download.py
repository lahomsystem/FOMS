"""일정판을 엑셀로 내려받기: 새 코드가 옛 코드와 같은 파일을 만든다."""

from __future__ import annotations

import io
import zipfile
from types import SimpleNamespace

import pytest

from foms.areas.ship_board.service import list_download as new
from foms.core.company import current_company
from foms.services.shipment import ship_list_download as old


def _order(number: int | None, **fields: object) -> SimpleNamespace:
    base = {"id": number, "customer_name": "가짜손님", "phone": "010-0000-0001", "address": "가짜시 가짜로 1", "orderer_name": "가짜상점"}
    return SimpleNamespace(**{**base, **fields})


ORDERS = [
    _order(1), _order(2, orderer_name=""), _order(3, orderer_name=None, address="", phone=""), _order(1),
    _order(4, orderer_name="  ", customer_name="", phone=None), _order(None), _order(None),
]


def _parts(data: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(data)) as book:
        return {name: book.read(name) for name in book.namelist()}


def test_same_file_as_old() -> None:
    made = _parts(new.build_shipment_xlsx(ORDERS, lambda order: "2031-05-06"))
    assert made == _parts(old.build_shipment_xlsx(ORDERS, lambda order: "2031-05-06"))
    assert b"".join(made.values()).decode("utf-8", "ignore").count("05월 06일") == 6


def test_blank_orderer_is_our_company() -> None:
    assert new._row(ORDERS[1], "2031-05-06") == old._row(ORDERS[1], "2031-05-06")
    assert new._row(ORDERS[1], "2031-05-06")[1] == current_company().default_orderer == old.DEFAULT_ORDERER


@pytest.mark.parametrize(("start", "end"), [("2031-05-06", None), ("2031-05-06", "2031-05-06"), ("2031-05-06", "2031-05-09"), ("", "")])
def test_same_names_as_old(start: str, end: str | None) -> None:
    assert new.export_file_names(start, end) == old.export_file_names(start, end)
    assert new.day_label(start) == old.day_label(start)
