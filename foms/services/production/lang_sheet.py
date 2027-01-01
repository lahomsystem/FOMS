"""작업 시트 영어 글 — 영어 계정이 태블릿으로 연 작업 시트만(설계서 ``docs/specs/2026-12-03-production-english_SPEC.md`` §4-3 · §5 1단계).

``build_production_sheet_view(lang='en')`` 끝에서 한 번 부른다 — 시트 dict 는 그 요청만 쓰는 새 값이라 제자리에서 바꾼다(쿼리 0, 판정에 쓰는 값
``stage`` · ``steps[].key`` · 공장 번호는 그대로). 한글 계정 · PC 꼴은 부르지 않는다(늘 한글).

바꾸는 칸: 시공일 표 요일 · '미정' · 품목 취소 표 · 바뀐 것 뒤 글 조각 · 공정 보기 줄 · 칸 옆 글(도면 n/m 완료 · n장 미완료) · 잠금 글 ·
공장 줄 · 공장 단추 · 도면 배지 · 제작 시작 막힘 글 · [제작 완료] 까닭 · [수정 제작] 고르기 창의 남의 공장 글. 사람이 적은 글(손님 · 주소 ·
품목 · 규격 · 색 · 특이사항 · 보류/수정 사유 · 작업자 이름)과 공장 이름(칩)은 그대로다(§2-2). 단계 · 공정 이름은 틀이 ``T()`` 로.
"""

from __future__ import annotations

import re
from typing import Any

from foms.services.production.item_cancel_tag import cancel_names, cancel_tag
from foms.services.production.lang import EN, t
from foms.services.production.lang_reply import detail_words, reply_text

#: 'M/D (요일)' 끝의 요일 한 글자.
_WEEKDAY = re.compile(r"\(([월화수목금토일])\)$")
_STAMP = r"(\d{1,2}/\d{1,2} \d{1,2}:\d{2}|\d{1,2}:\d{2})"
#: 공정 보기 줄 · 칸 옆 글 조각(``sheet_step_lines`` · ``sheet_parts.step_note`` 가 만든 꼴) → 표 열쇠 · 자리.
_LINE_RULES: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(rf"{_STAMP}부터 작업 중"), "{when}부터 작업 중"),
    (re.compile(r"(?<= )작업 중$"), "작업 중"),
    (re.compile(r"도면 (\d+)/(\d+) · (\d+)장 미완료"), "도면 {x}/{n} · {left}장 미완료"),
    (re.compile(r"도면 (\d+)/(\d+) 완료"), "도면 {x}/{n} 완료"),
    (re.compile(r"^(\d+)/(\d+) 완료"), "{x}/{n} 완료"),
    (re.compile(r"^완료"), "완료"),
    (re.compile(r"(^|· )미정$"), "미정"),
    (re.compile(r"외 (\d+)"), "외 {n}"),
    (re.compile(r"바뀜 (\d+)"), "바뀜 {n}"),
    (re.compile(r"기본 (\d+)장"), "기본 {n}장"),
    (re.compile(r"조립 없음 (\d+)장"), "조립 없음 {n}장"),
    (re.compile(r"작업 시트에서 완료"), "작업 시트에서 완료"),
    (re.compile(r"다른 사람"), "다른 사람"),
    (re.compile(r"^시공 끝$"), "시공 끝"),
)
_SLOTS = {"{when}부터 작업 중": ("when",), "도면 {x}/{n} · {left}장 미완료": ("x", "n", "left"), "도면 {x}/{n} 완료": ("x", "n"),
          "{x}/{n} 완료": ("x", "n"), "외 {n}": ("n",), "바뀜 {n}": ("n",), "기본 {n}장": ("n",), "조립 없음 {n}장": ("n",)}


def line_words(text: str) -> str:
    """공정 보기 줄 뒤 글 · 칸 옆 글 → 영어("2/3 완료 · 김재단 11/27 09:30부터 작업 중" → "2/3 done · 김재단 · In progress since 11/27 09:30").
    사람 이름 · 때(숫자)는 그대로."""
    for pattern, key in _LINE_RULES:
        def _sub(m: re.Match[str], key: str = key) -> str:
            groups = [g for g in m.groups()]
            if key == "미정":
                return (groups[0] or "") + t("미정", EN)
            names = _SLOTS.get(key, ())
            slots = {name: (int(v) if v.isdigit() else t(v, EN)) for name, v in zip(names, groups)}
            return t(key, EN, **slots)
        text = pattern.sub(_sub, text)
    return text


_ALERT_DAY = re.compile(r"\(([월화수목금토일])\)")
_ALERT_SLOT = re.compile(r"(아침|저녁) (\d{1,2}:\d{2})")
_ALERT_HEAD = "알림 보냄 "


def alert_words(text: Any) -> Any:
    """도면 마감 알림 줄('알림 보냄 11/23 (월) 아침 8:02 · 저녁 6:01') → 영어('Alert sent 11/23 (Mon) Morning 8:02 · Evening 6:01'). 숫자 그대로."""
    if not isinstance(text, str) or not text.startswith(_ALERT_HEAD):
        return text
    body = _ALERT_DAY.sub(lambda m: f"({t(m.group(1), EN)})", text[len(_ALERT_HEAD):])
    body = _ALERT_SLOT.sub(lambda m: t(m.group(1) + " {hm}", EN, hm=m.group(2)), body)
    return f"{t('알림 보냄', EN)} {body}"


def _md_words(label: Any) -> Any:
    """'12/5 (토)' → '12/5 (Sat)' · '미정' → 영어 낱말(숫자는 그대로 — 답 256)."""
    if not isinstance(label, str):
        return label
    if label == "미정":
        return t(label, EN)
    return _WEEKDAY.sub(lambda m: f"({t(m.group(1), EN)})", label)


def localize_sheet(sheet: dict[str, Any], sd: dict[str, Any]) -> None:
    """작업 시트 뷰 모델의 화면 글을 영어로(제자리). 영어 계정 · 태블릿 꼴만 부른다."""
    # 시공일 없음 — 머리 · 주소 칸 글을 "시공 미정"('Install' + 'To do')이 아니라 'Install: not set' 한 덩이로(사장님 답 261)
    sheet["construction_none"] = sheet.get("construction_label") == "미정"
    sheet["construction_label"] = _md_words(sheet.get("construction_label"))
    if sheet.get("item_cancel_tag"):
        sheet["item_cancel_tag"] = cancel_tag(cancel_names(sd), EN)
    sheet["change_alerts"] = [{**a, "detail": detail_words(a["detail"], a.get("kind")) if a.get("detail") else a.get("detail")}
                              for a in sheet.get("change_alerts") or []]
    for part, line in (sheet.get("step_lines") or {}).items():
        sheet["step_lines"][part] = _line_en(line)
    for note in (sheet.get("step_notes") or {}).values():
        note["text"] = line_words(note["text"])
    for field in ("steps_locked_note", "production_start_block_reason", "complete_why", "per_sheet_note"):
        if sheet.get(field):
            sheet[field] = reply_text(sheet[field], EN)
    if sheet.get("drawing_badge"):
        badge = sheet["drawing_badge"]
        sheet["drawing_badge"] = {**badge, "label": reply_text(badge.get("label"), EN), "title": reply_text(badge.get("title"), EN)}
    factory = sheet.get("factory_sheet")
    if factory:
        factory["line"] = " · ".join(str(reply_text(part, EN)) for part in str(factory.get("line") or "").split(" · "))
        factory["buttons"] = [{**b, "label": reply_text(b.get("label"), EN), "why": reply_text(b.get("why"), EN)} for b in factory["buttons"]]
        factory["reopen"] = [{**b, "label": reply_text(b.get("label"), EN)} for b in factory.get("reopen") or []]
    if (sheet.get("dw_wait") or {}).get("alert_line"):
        sheet["dw_wait"] = {**sheet["dw_wait"], "alert_line": alert_words(sheet["dw_wait"]["alert_line"])}
    pick = sheet.get("rework_pick")
    if pick:
        pick["rows"] = [{**r, "locked": reply_text(r.get("locked"), EN)} if r.get("locked") else r for r in pick.get("rows") or []]


def _line_en(line: dict[str, Any]) -> dict[str, Any]:
    out = {**line, "rest": line_words(line.get("rest") or "")}
    if line.get("off"):
        out["off"] = _line_en(line["off"])
    return out


__all__ = ["alert_words", "line_words", "localize_sheet"]
