"""설치 시공비 — 엑셀 파일(.xlsx) 쓰기. 표준 ``zipfile`` 과 XML 문자열만 쓴다(새 꾸러미 없음, 수식 없음).

쓰임: :func:`build_workbook` 이 장(시트) 목록을 받아 파일 바이트를 돌려준다. 한글은 ``inlineStr`` 로 넣어
UTF-8 XML 그대로 읽힌다. 숫자는 숫자 칸이다. 순수 함수 — DB · 요청을 모른다.

칸 값: ``None`` 은 빈 칸, ``int`` · ``float`` 은 숫자 칸, 그 밖은 글. 모양을 주려면 ``Cell(값, 모양이름)`` 으로 감싼다.
"""
from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass, field
from typing import Any, Optional, Sequence
from xml.sax.saxutils import escape

__all__ = ["Cell", "Sheet", "STYLES", "build_workbook", "clean_sheet_names"]

#: 엑셀 장 이름에 못 쓰는 글자와 길이 한도.
SHEET_NAME_FORBIDDEN = re.compile(r"[\[\]:*?/\\]")
SHEET_NAME_MAX = 31
_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")

#: 모양 이름 → ``cellXfs`` 번호. 0 은 기본.
STYLES = {"plain": 0, "bold": 1, "money": 2, "money_bold": 3, "head": 4, "units": 5, "warn": 6, "title": 7, "wrap": 8}

_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
_HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'


@dataclass(frozen=True)
class Cell:
    """모양이 있는 칸."""

    value: Any
    style: str = "plain"


@dataclass
class Sheet:
    """장 하나 — 이름 · 줄들 · 칸 너비(글자 수)."""

    name: str
    rows: list[Sequence[Any]] = field(default_factory=list)
    widths: Sequence[float] = ()


def clean_sheet_names(names: Sequence[str]) -> list[str]:
    """엑셀 장 이름 규칙으로 고친다 — 금지 글자 지우고 31자로 자르고, 겹치면(대소문자 무시) 뒤에 ``(2)``."""
    used: set[str] = set()
    out: list[str] = []
    for raw in names:
        base = SHEET_NAME_FORBIDDEN.sub("", _CTRL_RE.sub("", str(raw or ""))).strip().strip("'")
        base = base[:SHEET_NAME_MAX].strip() or "이름 없음"
        name, n = base, 1
        while name.lower() in used:
            n += 1
            suffix = f"({n})"
            name = base[: SHEET_NAME_MAX - len(suffix)] + suffix
        used.add(name.lower())
        out.append(name)
    return out


def _col(index: int) -> str:
    """0 → A, 25 → Z, 26 → AA."""
    letters = ""
    index += 1
    while index:
        index, rem = divmod(index - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def _cell_xml(ref: str, raw: Any) -> str:
    cell = raw if isinstance(raw, Cell) else Cell(raw)
    value, style = cell.value, STYLES.get(cell.style, 0)
    if value is None or value == "":
        return f'<c r="{ref}" s="{style}"/>' if style else ""
    if isinstance(value, bool):
        value = "예" if value else "아니오"
    if isinstance(value, (int, float)):
        if value != value or value in (float("inf"), float("-inf")):
            return ""
        return f'<c r="{ref}" s="{style}"><v>{value!r}</v></c>'
    text = escape(_CTRL_RE.sub("", str(value)))
    return f'<c r="{ref}" s="{style}" t="inlineStr"><is><t xml:space="preserve">{text}</t></is></c>'


def _sheet_xml(sheet: Sheet) -> str:
    cols = "".join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>' for i, w in enumerate(sheet.widths, 1))
    rows = []
    for r, row in enumerate(sheet.rows, 1):
        cells = "".join(_cell_xml(f"{_col(c)}{r}", v) for c, v in enumerate(row))
        rows.append(f'<row r="{r}">{cells}</row>')
    return (f'{_HEAD}<worksheet xmlns="{_NS}">' + (f"<cols>{cols}</cols>" if cols else "")
            + f'<sheetData>{"".join(rows)}</sheetData></worksheet>')


def _styles_xml() -> str:
    fonts = ('<fonts count="3"><font><sz val="11"/><name val="맑은 고딕"/></font>'
             '<font><b/><sz val="11"/><name val="맑은 고딕"/></font>'
             '<font><b/><sz val="11"/><color rgb="FFC00000"/><name val="맑은 고딕"/></font></fonts>')
    fills = ('<fills count="3"><fill><patternFill patternType="none"/></fill>'
             '<fill><patternFill patternType="gray125"/></fill>'
             '<fill><patternFill patternType="solid"><fgColor rgb="FFDDEBF7"/><bgColor indexed="64"/></patternFill></fill>'
             '</fills>')
    borders = '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
    xf = '<xf numFmtId="{n}" fontId="{f}" fillId="{fill}" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1"/>'
    xfs = [xf.format(n=0, f=0, fill=0), xf.format(n=0, f=1, fill=0), xf.format(n=3, f=0, fill=0),
           xf.format(n=3, f=1, fill=0), xf.format(n=0, f=1, fill=2), xf.format(n=164, f=0, fill=0),
           xf.format(n=0, f=2, fill=0), xf.format(n=0, f=1, fill=0),
           # 8 = 줄 바꿈(칸 안 "\n" 을 두 줄로 — 출고 엑셀 고객 연락처)
           '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1">'
           '<alignment wrapText="1" vertical="center"/></xf>']
    return (f'{_HEAD}<styleSheet xmlns="{_NS}"><numFmts count="1"><numFmt numFmtId="164" formatCode="0.0#"/></numFmts>'
            f'{fonts}{fills}{borders}<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>'
            f'</cellStyleXfs><cellXfs count="{len(xfs)}">{"".join(xfs)}</cellXfs>'
            '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')


def _workbook_parts(names: list[str]) -> dict[str, str]:
    n = len(names)
    sheets = "".join(f'<sheet name="{escape(nm, {chr(34): "&quot;"})}" sheetId="{i}" r:id="rId{i}"/>'
                     for i, nm in enumerate(names, 1))
    rels = "".join(f'<Relationship Id="rId{i}" Type="{_REL_NS}/worksheet" Target="worksheets/sheet{i}.xml"/>'
                   for i in range(1, n + 1))
    rels += f'<Relationship Id="rId{n + 1}" Type="{_REL_NS}/styles" Target="styles.xml"/>'
    overrides = "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-'
                        'officedocument.spreadsheetml.worksheet+xml"/>' for i in range(1, n + 1))
    ct = (f'{_HEAD}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.'
          'spreadsheetml.sheet.main+xml"/>'
          '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.'
          f'spreadsheetml.styles+xml"/>{overrides}</Types>')
    root_rels = (f'{_HEAD}<Relationships xmlns="{_PKG_REL_NS}"><Relationship Id="rId1" Type="{_REL_NS}/officeDocument" '
                 'Target="xl/workbook.xml"/></Relationships>')
    return {
        "[Content_Types].xml": ct,
        "_rels/.rels": root_rels,
        "xl/workbook.xml": (f'{_HEAD}<workbook xmlns="{_NS}" xmlns:r="{_REL_NS}"><sheets>{sheets}</sheets></workbook>'),
        "xl/_rels/workbook.xml.rels": f'{_HEAD}<Relationships xmlns="{_PKG_REL_NS}">{rels}</Relationships>',
        "xl/styles.xml": _styles_xml(),
    }


def build_workbook(sheets: Sequence[Sheet], *, names: Optional[Sequence[str]] = None) -> bytes:
    """장 목록 → .xlsx 바이트. 장 이름은 :func:`clean_sheet_names` 로 고친다(장이 없으면 빈 장 하나)."""
    use = list(sheets) or [Sheet(name="내용 없음")]
    final = clean_sheet_names(names if names is not None else [s.name for s in use])
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for path, body in _workbook_parts(final).items():
            zf.writestr(path, body.encode("utf-8"))
        for i, sheet in enumerate(use, 1):
            zf.writestr(f"xl/worksheets/sheet{i}.xml", _sheet_xml(sheet).encode("utf-8"))
    return buf.getvalue()
