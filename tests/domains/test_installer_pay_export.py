"""설치 시공비 엑셀(3-B) — 파일 구조 · 한글 · 숫자 칸 · 합계 · 금지 꾸러미 · API 권한 · 내려받기 머리글.

단가 · 금액은 둥근 가짜 값이다. 파일은 표준 ``zipfile`` + ``xml.etree`` 로만 되읽는다.
"""
from __future__ import annotations

import ast
import io
import zipfile
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree as ET

import pytest

from db import db_session
from foms.services.installer_pay import month_view as mv
from foms.services.installer_pay.export import build_export, export_file_names
from foms.services.installer_pay.workbook_writer import Cell, Sheet, build_workbook, clean_sheet_names
from models import Order
from tests.domains.test_auth_finance import _login, _make_user

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
MONTH = "2031-03"
DAY = "2031-03-05"
URL = "/api/installer-pay"
_REPO = Path(__file__).resolve().parents[2]


# --------------------------------------------------------------------------- #
# 가짜 자료 · 되읽기 도우미
# --------------------------------------------------------------------------- #
def _line(**kw):
    base = {"order_id": 7, "item_name": "붙박이장", "units": 10.0, "unit_price": 1_000, "auto_amount": 10_000,
            "amount": 10_000, "checks": [], "overridden": False, "date_fallback": False}
    base.update(kw)
    return base


def _view():
    day1 = {"day": DAY, "lines": [_line(), _line(order_id=8, item_name="수납장", amount=None, checks=["단가 없음"]),
                                  _line(order_id=9, overridden=True, amount=12_000, auto_amount=10_000)],
            "as_lines": [{"order_id": 20, "amount": 5_000, "confirmed": True, "absent": False, "checks": []}],
            "fill": 3_000, "fill_overridden": False, "fill_held": None, "freight": 4_000, "freight_overridden": False,
            "freight_held": None, "far_km": 60, "extras": [{"order_id": 7, "amount": 2_000}]}
    day2 = {"day": "2031-03-06", "lines": [], "as_lines": [], "fill": None, "fill_held": "금액을 모르는 줄이 있어 채움 보류",
            "freight": 0, "extras": []}
    kim = {"worker": "김기사", "worker_key": "김기사", "construction": 30_000, "extras": 2_000, "freight": 4_000,
           "adjustment": 0, "total": 36_000, "tax_type": "WITHHOLD_3_3",
           "tax": {"gross": 36_000, "tax_income": 1_080, "tax_local": 100, "vat": 0, "net": 34_820}, "pay": 34_820,
           "days": [day1, day2]}
    lee = {"worker": "이/기:사*?[1]", "worker_key": "이기사1", "construction": 20_000, "extras": 0, "freight": 0,
           "adjustment": 0, "total": 20_000, "tax_type": "VAT_10",
           "tax": {"gross": 20_000, "tax_income": 0, "tax_local": 0, "vat": 2_000, "net": 22_000}, "pay": 22_000,
           "days": []}
    none = {"worker": "이기사1", "worker_key": "x", "construction": 1_000, "extras": 0, "freight": 0, "adjustment": 0,
            "total": 1_000, "tax_type": None, "tax": None, "pay": None, "days": []}
    return {"month": MONTH, "closed": False, "people": [kim, lee, none]}


def _read(data: bytes) -> dict[str, list[list]]:
    """장 이름 → 줄마다 (칸 글자 또는 숫자) 목록."""
    zf = zipfile.ZipFile(io.BytesIO(data))
    wb = ET.fromstring(zf.read("xl/workbook.xml"))
    names = [s.get("name") for s in wb.find("m:sheets", NS)]
    out = {}
    for i, name in enumerate(names, 1):
        root = ET.fromstring(zf.read(f"xl/worksheets/sheet{i}.xml"))
        rows = []
        for row in root.find("m:sheetData", NS):
            cells: list = []
            for c in row:
                col = ord(c.get("r").rstrip("0123456789")) - 65   # 열 글자(시험 표는 26열 아래)
                cells += [None] * (col + 1 - len(cells))
                if c.get("t") == "inlineStr":
                    cells[col] = "".join(t.text or "" for t in c.iter(f"{{{NS['m']}}}t"))
                elif c.find("m:v", NS) is not None:
                    cells[col] = float(c.find("m:v", NS).text)
            rows.append(cells)
        out[name] = rows
    return out


def _find(rows, label):
    return next(r for r in rows if r and r[0] == label)


# --------------------------------------------------------------------------- #
# 파일 구조
# --------------------------------------------------------------------------- #
def test_result_is_a_valid_zip_with_required_parts():
    zf = zipfile.ZipFile(io.BytesIO(build_export(_view())))
    assert zf.testzip() is None
    names = set(zf.namelist())
    assert {"[Content_Types].xml", "_rels/.rels", "xl/workbook.xml", "xl/_rels/workbook.xml.rels",
            "xl/styles.xml"} <= names
    assert {f"xl/worksheets/sheet{i}.xml" for i in range(1, 5)} <= names   # 모두 + 세 사람
    for name in names:
        ET.fromstring(zf.read(name))   # 모든 조각이 올바른 XML


def test_one_sheet_per_person_after_all_sheet_with_clean_names():
    sheets = _read(build_export(_view()))
    assert list(sheets) == ["모두", "김기사", "이기사1", "이기사1(2)"]   # 금지 글자 지움 · 겹치면 (2)


def test_clean_sheet_names_rules():
    long = "가" * 40
    out = clean_sheet_names([long, long, "a[b]:c*d?e/f\\g", "", "ABC", "abc"])
    assert len(out[0]) == 31 and len(out[1]) == 31 and out[0] != out[1] and out[1].endswith("(2)")
    assert out[2] == "abcdefg" and out[3] == "이름 없음" and out[5] == "abc(2)"
    assert all(len(n) <= 31 for n in out)


# --------------------------------------------------------------------------- #
# 내용
# --------------------------------------------------------------------------- #
def test_person_sheet_numbers_are_number_cells_and_match_data():
    sheets = _read(build_export(_view()))
    rows = sheets["김기사"]
    assert _find(rows, "이름")[1] == "김기사" and _find(rows, "달")[1] == MONTH
    assert _find(rows, "지급 방식")[1] == "3.3% 떼고 드림"
    assert _find(rows, "시공비 합")[6] == 30_000.0 and _find(rows, "운임 합")[6] == 4_000.0
    assert _find(rows, "추가 합")[6] == 2_000.0 and _find(rows, "합계")[6] == 36_000.0
    assert _find(rows, "소득세")[6] == 1_080.0 and _find(rows, "지방세")[6] == 100.0
    assert _find(rows, "실지급액")[6] == 34_820.0
    plain = [r for r in rows if r and r[0] == "시공" and r[2] == "#7"][0]
    assert plain[1] == DAY and plain[3] == "붙박이장" and plain[4] == 10.0 and plain[5] == 1_000.0 and plain[6] == 10_000.0
    assert _find(rows, "AS")[6] == 5_000.0 and _find(rows, "하루 채움")[6] == 3_000.0
    assert _find(rows, "운임")[7] == "60km" and _find(rows, "추가 금액")[6] == 2_000.0


def test_edited_and_excluded_lines_are_marked():
    rows = _read(build_export(_view()))["김기사"]
    edited = [r for r in rows if r and r[0] == "시공" and r[2] == "#9"][0]
    assert edited[6] == 12_000.0 and "직접 고침" in edited[7] and "10,000" in edited[7]
    excluded = [r for r in rows if r and r[0] == "시공" and r[2] == "#8"][0]
    assert excluded[6] is None and "확인 필요(합계 제외)" in excluded[7] and "단가 없음" in excluded[7]
    held = [r for r in rows if r and r[0] == "하루 채움" and r[1] == "2031-03-06"][0]
    assert held[6] is None and "확인 필요(합계 제외)" in held[7]


def test_vat_and_missing_tax_type_sheets():
    sheets = _read(build_export(_view()))
    vat = sheets["이기사1"]
    assert _find(vat, "부가세")[6] == 2_000.0 and _find(vat, "실지급액")[6] == 22_000.0
    assert all(r[0] != "소득세" for r in vat if r)
    none = sheets["이기사1(2)"]
    assert _find(none, "지급 방식")[1] == "지급 방식 없음"
    assert _find(none, "실지급액")[6] is None and "지급 방식 없음" in _find(none, "실지급액")[7]


def test_all_sheet_has_one_row_per_person_and_sums():
    rows = _read(build_export(_view()))["모두"]
    body = [r for r in rows if r and r[0] in ("김기사", "이/기:사*?[1]", "이기사1")]
    assert len(body) == 3
    total = _find(rows, "합계")
    assert total[6] == 57_000.0 and total[7] == 3_080.0 and total[8] == 100.0 and total[9] == 56_820.0


def test_korean_survives_and_no_formulas():
    data = build_export(_view())
    zf = zipfile.ZipFile(io.BytesIO(data))
    sheet = zf.read("xl/worksheets/sheet2.xml").decode("utf-8")
    assert "김기사" in sheet and "<f>" not in sheet
    assert zf.read("xl/workbook.xml").decode("utf-8").startswith("<?xml")


def test_empty_month_still_builds_all_sheet():
    sheets = _read(build_export({"month": MONTH, "people": []}))
    assert list(sheets) == ["모두"]


def test_closed_snapshot_without_day_lines_writes_totals_only():
    closed = {"month": MONTH, "closed": True, "people": [{
        "worker": "박기사", "total": 50_000, "tax_type": "WITHHOLD_3_3", "lines": [],
        "tax": {"income": 1_500, "local": 150, "vat": 0, "net": 48_350}, "pay": 48_350}]}
    rows = _read(build_export(closed))["박기사"]
    assert _find(rows, "소득세")[6] == 1_500.0 and _find(rows, "실지급액")[6] == 48_350.0


def test_writer_escapes_xml_and_keeps_numbers_numeric():
    data = build_workbook([Sheet(name="s", rows=[["<&>\"'", 3, 1.5, None, Cell(7, "money")]])])
    row = _read(data)["s"][0]
    assert row[0] == "<&>\"'" and row[1] == 3.0 and row[2] == 1.5 and row[4] == 7.0


def test_file_names():
    korean, ascii_name = export_file_names(MONTH, "김/기사")
    assert korean == f"설치시공비_{MONTH}_김기사.xlsx" and ascii_name == f"installer-pay-{MONTH}.xlsx"


# --------------------------------------------------------------------------- #
# 금지 꾸러미 계약
# --------------------------------------------------------------------------- #
def test_no_spreadsheet_library_imported_under_foms():
    forbidden = {"pandas", "openpyxl", "xlsxwriter", "xlrd", "xlwt"}
    found = []
    for path in (_REPO / "foms").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = ([a.name for a in node.names] if isinstance(node, ast.Import)
                     else [node.module or ""] if isinstance(node, ast.ImportFrom) else [])
            found += [f"{path.name}: {n}" for n in names if n.split(".")[0].lower() in forbidden]
    assert not found, found


# --------------------------------------------------------------------------- #
# API
# --------------------------------------------------------------------------- #
PAY_SETTINGS = {
    "price_versions": [{"effective_date": "2031-01-01", "rates": {"붙박이장": 1_111}}],
    "category_rules": [{"contains": "붙박이", "category": "붙박이장"}],
    "workers": [{"name": "가가", "aliases": [], "tax_type": "NONE"}],
}


@pytest.fixture
def fakes(monkeypatch):
    class _Reading:
        def __init__(self, meters):
            self.meters, self.source, self.reason, self.previous_m = meters, "MEMORY", "", None

    monkeypatch.setattr(mv, "_default_shipment_settings",
                        lambda: {"construction_workers": ["가가", "나나"], "as_technicians": []})
    monkeypatch.setattr(mv, "_default_distance_reader", lambda db, orders, key: {o.id: _Reading(5_000) for o in orders})


def _client(app, role="ADMIN", team=None):
    user = _make_user(role, team)
    client = app.test_client()
    _login(client, user)
    return client


def _seed(client):
    assert client.put(f"{URL}/settings", json={"base_version": 0, "settings": PAY_SETTINGS}).status_code == 200
    db_session.add(Order(received_date="2031-02-01", customer_name="손님", phone="010-0000-0000", address="서울 1",
                         product="붙박이장", status="COMPLETED", is_erp_order=True, structured_data={
                             "items": [{"product_name": "붙박이장", "spec_width": "3000"}],
                             "schedule": {"construction": {"date": DAY}},
                             "shipment": {"construction_workers": ["가가"]}}))
    db_session.commit()


def test_api_downloads_xlsx_with_headers(app, fakes):
    client = _client(app)
    _seed(client)
    resp = client.get(f"{URL}/export?month={MONTH}")
    assert resp.status_code == 200
    assert resp.mimetype == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    disposition = resp.headers["Content-Disposition"]
    assert disposition.startswith("attachment;") and f'filename="installer-pay-{MONTH}.xlsx"' in disposition
    star = disposition.split("filename*=UTF-8''")[1]
    assert unquote(star) == f"설치시공비_{MONTH}.xlsx"
    assert "가가" in _read(resp.data)
    one = client.get(f"{URL}/export?month={MONTH}&worker=가가")
    assert list(_read(one.data)) == ["모두", "가가"]
    assert unquote(one.headers["Content-Disposition"].split("filename*=UTF-8''")[1]) == f"설치시공비_{MONTH}_가가.xlsx"


def test_api_unknown_worker_404_and_bad_month_400(app, fakes):
    client = _client(app)
    assert client.get(f"{URL}/export?month={MONTH}&worker=없는사람").status_code == 404
    assert client.get(f"{URL}/export?month=2031-13").status_code == 400


@pytest.mark.parametrize("role, team, status", [("ADMIN", None, 200), ("MANAGER", "ACCOUNTING", 200),
                                                ("STAFF", "ACCOUNTING", 200), ("VIEWER", None, 403),
                                                ("MANAGER", "CS", 403), ("STAFF", "SALES", 403)])
def test_api_permission_same_as_month_view(app, fakes, role, team, status):
    assert _client(app, role, team).get(f"{URL}/export?month={MONTH}").status_code == status


def test_api_anonymous_refused(app):
    assert app.test_client().get(f"{URL}/export?month={MONTH}").status_code in (401, 302)
