"""거래명세서 초안에서 사람이 고친 값을 다시 셈한 줄에 옮겨 붙인다."""

from __future__ import annotations

from collections import Counter
from decimal import Decimal
from typing import Any, Optional, TYPE_CHECKING

from foms.areas.partner_bills.service.statement_calc import apply_width_minus, line_width, round_half_up

if TYPE_CHECKING:
    from models import PartnerStatement


def _line_id(group: dict[str, Any], line: dict[str, Any]) -> tuple:
    return (group.get("item_uid"), line.get("source") if line.get("source") != "edited" else "auto",
            line.get("key"), line.get("name"), line.get("spec"))


def _line_label(line: dict[str, Any]) -> str:
    return f"{line.get('name') or '줄'} {line.get('spec') or ''}".strip()


def _width_text(line: dict[str, Any]) -> str:
    reason = f"({line['width_reason']})" if line.get("width_reason") else ""
    return f"가로 −{int(line.get('width_minus') or 0):,}{reason}"


def _pick(cands: list[dict[str, Any]], row: Any, crowded: bool) -> Optional[dict[str, Any]]:
    """원래 짝 하나를 고른다. 규격 글이 같은 줄이 둘 이상일 때(새 줄이 여럿이거나 옛 줄이 여럿)만 줄 번호로 가른다."""
    if crowded or len(cands) > 1:
        cands = [old for old in cands if old.get("row") in (None, row)]
    return cands[0] if cands else None


def _loose_id(group: dict[str, Any], line: dict[str, Any]) -> tuple:
    return (group.get("item_uid"), line.get("key"), line.get("name"), line.get("row"))


def _put_width(line: dict[str, Any], prev: dict[str, Any], rules: Optional[dict[str, Any]], lost: dict[int, list[str]],
               moved: bool) -> None:
    """옛 줄의 뺀 폭을 새 줄에 붙인다. 못 붙였거나 다른 규격 줄로 옮겼으면 ``lost`` 에 적는다."""
    try:
        apply_width_minus(line, int(prev["width_minus"]), prev.get("width_reason"), rules)
    except ValueError:
        lost.setdefault(id(prev), []).append(_width_text(prev))
    else:
        if moved:
            lost.setdefault(id(prev), []).append(f"{_width_text(prev)} 그대로 {line.get('spec') or '새'} 줄에 옮겨 붙였습니다")


def _loose_target(prev: dict[str, Any], loose: tuple, targets: list[tuple], taken: set[int],
                  old_ids: set[tuple]) -> Optional[dict[str, Any]]:
    """느슨한 짝이 꼭 하나일 때만 그 새 줄을 돌려준다."""
    if prev.get("row") is None:
        return None
    cands = [line for g, line in targets
             if id(line) not in taken and _line_id(g, line) not in old_ids and _loose_id(g, line) == loose]
    return cands[0] if len(cands) == 1 else None


def _carry_width(fresh: list[dict[str, Any]], old: list[dict[str, Any]], rules: Optional[dict[str, Any]],
                 lost: dict[int, list[str]]) -> None:
    """뺀 폭이 있던 줄을 다시 센 줄에 붙인다(새 가로로 다시 셈). 못 붙인 것 · 옮겨 붙인 것은 ``lost`` 에 적는다.

    1차 = 모든 줄을 원래 짝(품목 · 종류 · 열쇠 · 이름 · 규격 글)으로 먼저 맞춘다. 줄 번호는 규격 글이 같은 줄끼리 가를 때만 쓴다.
    2차 = 1차에서 남은 옛 줄을 느슨한 짝(같은 품목 · 열쇠 · 이름 · 줄 번호 — 도면 치수만 바뀐 경우)으로, 후보가 하나일 때만 붙인다.
    규격 글이 옛 줄 어디와도 같은 새 줄(원래 있던 줄)은 느슨한 짝 후보가 아니다.
    """
    left = [(g, line) for g in old for line in g.get("lines") or [] if line.get("width_minus")]
    if not left:
        return
    targets = [(g, line) for g in fresh for line in g.get("lines") or [] if line_width(line) is not None]
    crowd = Counter(_line_id(g, line) for g, line in targets)
    taken: set[int] = set()
    for group, line in targets:
        line_id = _line_id(group, line)
        prev = _pick([o for og, o in left if _line_id(og, o) == line_id], line.get("row"), crowd[line_id] > 1)
        if prev is not None:
            left = [pair for pair in left if pair[1] is not prev]
            taken.add(id(line))
            _put_width(line, prev, rules, lost, False)
    old_ids = {_line_id(g, line) for g in old for line in g.get("lines") or []}
    owners = Counter(_loose_id(g, line) for g, line in left)
    for old_group, prev in left:
        loose = _loose_id(old_group, prev)
        line = _loose_target(prev, loose, targets, taken, old_ids) if owners[loose] == 1 else None
        if line is None:  # 끝내 짝을 못 찾은 줄(제품이 바뀜 · 품목 취소 · 규격 줄이 줄어듦)
            lost.setdefault(id(prev), []).append(_width_text(prev))
            continue
        taken.add(id(line))
        _put_width(line, prev, rules, lost, True)


def _carry_edits(fresh: list[dict[str, Any]], old: list[dict[str, Any]],
                 rules: Optional[dict[str, Any]] = None) -> list[str]:
    """다시 계산 — CS 가 넣은 뺀 폭 · 커스텀 금액 · 고친 단가를 같은 줄에 다시 붙인다(in-place).

    차례는 가로 → 단가. 다시 붙이지 못해 사라지는 값은 말없이 버리지 않고 글로 돌려준다(``lost_edits``).
    단가 · 금액은 실제로 고친 옛 줄(고친 단가 · 넣은 금액)만 짝을 찾고, 짝이 끝내 안 맞은 것만 싣는다.
    """
    lost: dict[int, list[str]] = {}
    _carry_width(fresh, old, rules, lost)
    kept = [(g, line) for g in old for line in g.get("lines") or []
            if line.get("source") == "edited" or (line.get("source") == "custom" and line.get("amount") is not None)]
    crowd = Counter(_line_id(g, line) for g in fresh for line in g.get("lines") or [])
    used: set[int] = set()
    for group in fresh:
        for line in group.get("lines") or []:
            key = _line_id(group, line)
            prev = _pick([o for og, o in kept if id(o) not in used and _line_id(og, o) == key], line.get("row"),
                         crowd[key] > 1)
            if prev is None:
                continue
            used.add(id(prev))
            if line.get("source") == "custom":
                line.update(amount=prev.get("amount"), unit_price=prev.get("unit_price"), reason=prev.get("reason"))
            else:
                _set_price(line, prev.get("unit_price"), prev.get("reason"))
        _subtotal(group)
    for _group, line in kept:
        if id(line) not in used:
            custom = line.get("source") == "custom"
            value = int((line.get("amount") if custom else line.get("unit_price")) or 0)
            lost.setdefault(id(line), []).append(f"{'넣은 금액' if custom else '고친 단가'} {value:,}원")
    return [f"{_line_label(line)}: {' · '.join(lost[id(line)])}"
            for group in old for line in group.get("lines") or [] if id(line) in lost]


def _subtotal(group: dict[str, Any]) -> None:
    group["subtotal"] = sum(line["amount"] for line in group.get("lines") or [] if line.get("amount") is not None)


def _set_price(line: dict[str, Any], unit_price: Any, reason: Any) -> None:
    original = line.get("orig_unit_price", line.get("unit_price"))
    line["unit_price"] = unit_price
    line["amount"] = int(round_half_up(Decimal(str(line.get("qty") or 1)) * unit_price)) if unit_price is not None else None
    if unit_price == original:
        line.pop("orig_unit_price", None)
        line.pop("reason", None)
        line["source"] = "auto"
    else:
        line.update(orig_unit_price=original, reason=reason, source="edited")


def _notes(stmt: PartnerStatement) -> dict[str, Any]:
    """이번 요청에서만 쓰는 덧붙임(저장하지 않음) — ``lost_edits``(다시 계산하며 풀린 값) · ``width_edits``(가로 고친 줄)."""
    return stmt.__dict__.setdefault("_edit_notes", {})


def take_notes(stmt: PartnerStatement) -> dict[str, list]:
    """부른 쪽(API)이 응답 · 감사 기록에 쓸 덧붙임을 꺼낸다. 없으면 빈 목록."""
    notes = _notes(stmt)
    return {"lost_edits": list(notes.get("lost_edits") or []), "width_edits": list(notes.get("width_edits") or [])}
