"""기록 창의 회차 한 칸을 만든다."""

from __future__ import annotations

import datetime
from typing import Any, Callable

from foms.areas.as_visits.service.content import as_content_html_to_text
from foms.areas.as_visits.service.log_view import decorate_entry
from foms.services.datetime_kst import parse_iso_date

# system 문구 접두어 → 상태 카드 필드 분류. 생성 지점 리터럴과 동일해야 한다
# (tests/domains/test_as_round_chart.py 가 원본 소스에 핀).
_VISIT_PREFIXES = ("방문일 확정:", "방문일 취소")
_AVAILABILITY_PREFIXES = ("가능시간:", "가능시간 초기화")
_BILLING_MARKERS = ("무상 확정", "유상 확정", "미정 처리", "전환")

# 진행 회차 슬롯 순서(ver7/v6 확정): 방안→자재→일정→컨택→방문→판정.
_SLOT_DEFS = (
    ("plan", "방안"), ("material", "자재"), ("schedule", "일정"),
    ("contact", "컨택"), ("visit", "방문"), ("verdict", "판정"),
)
_PREVIEW_MAX = 60
_SUMMARY_MAX = 25

# 회차당 기록 표 상한. as_log 는 append-only + 항목당 10,000자라 상한이 없으면 오래된
# 주문 하나가 수 MB fragment 가 된다(구 타임라인 '더보기' 200 캡의 회차판 등가).
_ROUND_ENTRY_LIMIT = 60


def _preview_text(raw: Any, *, limit: int = _PREVIEW_MAX) -> str:
    """sanitize 완료 HTML → 개행 접은 1줄 plain text, limit 초과는 말줄임."""
    text = as_content_html_to_text(raw, already_sanitized=True).replace("\n", " ").strip()
    if len(text) > limit:
        return text[:limit].rstrip() + "…"
    return text


def _classify_system_entry(text: str) -> str:
    """system 문구를 상태 카드 필드로 분류. 방문일/가능시간/비용 외는 'other'."""
    stripped = (text or "").strip()
    if stripped.startswith(_VISIT_PREFIXES):
        return "visit"
    if stripped.startswith(_AVAILABILITY_PREFIXES):
        return "availability"
    if any(marker in stripped for marker in _BILLING_MARKERS):
        return "billing"
    return "other"


def _short_md(value: Any) -> str:
    """'YYYY-MM-DD' → 'M/D'(0 패딩 없음). 파싱 실패면 빈 문자열."""
    parsed = parse_iso_date(value)
    return f"{parsed.month}/{parsed.day}" if parsed else ""


def _dday_fields(visit_date: Any, today: datetime.date) -> dict[str, Any]:
    """방문일 D-day 파생(dday·label·overdue). 미설정이면 전부 공값."""
    visit = parse_iso_date(visit_date)
    if visit is None:
        return {"dday": None, "dday_label": "", "overdue": False}
    dday = (visit - today).days
    if dday < 0:
        label = f"{-dday}일 지남"  # 지난 방문일 = 빨강
    elif dday == 0:
        label = "오늘"
    else:
        label = f"D-{dday}"
    return {"dday": dday, "dday_label": label, "overdue": dday < 0}


def _entry_round(entry: dict) -> int:
    """항목 소속 회차. round 없는 구항목은 1회차다."""
    raw = entry.get("round")
    return raw if isinstance(raw, int) and raw >= 1 else 1


def _entry_cycle(entry: dict) -> str:
    """항목 소속 AS 건(cycle) 표식. 스탬프 전 구항목은 ``''``(= 분류 안 됨).

    **시각으로 추정하지 않는다**: 표식 없는 옛 기록을 날짜로 어느 건에
    끼워 넣으면 완료 뒤 늦게 달린 기록이 엉뚱한 건으로 들어가고, 화면은 그걸 단정해서
    보여준다. 모르는 것은 ``''`` 로 두고 '예전 기록' 블록에 모은다.
    """
    raw = entry.get("cycle_id")
    return str(raw) if raw else ""


def _absorb_cycle_key(sd: dict) -> str:
    """표식 없는 옛 기록을 귀속시킬 **유일해** 건 표식. 조건 미충족이면 ``''``.

    건이 **정확히 1개**뿐이고 그게 현재 건이면, 표식 없는 기록이 속할 수 있는 건은 그
    하나밖에 없다 — 시각으로 고르는 추정이 아니라 유일해다. 이 보정이 없으면 스탬프 도입
    **이전부터 진행 중이던 AS**(배포 당일 실운영 모집단 전체)가 현재 건 '기록 없음' +
    '예전 기록' 블록으로 쪼개져, 같은 회차 번호가 화면에 두 번 뜬다.

    건이 2개 이상이면 어느 건인지 알 수 없으므로 ``''`` 를 돌려 '예전 기록' 블록에 남긴다
    (완료 뒤 늦게 달린 기록을 엉뚱한 건에 끼워 넣지 않는다 — ``_entry_cycle`` 참조).

    Args:
        sd: 주문 structured_data.

    Returns:
        귀속시킬 ``cycle_id`` 또는 ``''``.
    """
    lifecycle = sd.get("as_lifecycle")
    if not isinstance(lifecycle, dict):
        return ""
    cycles = [c for c in (lifecycle.get("cycles") or []) if isinstance(c, dict)]
    if len(cycles) != 1:
        return ""
    only = str(cycles[0].get("cycle_id") or "")
    return only if only and only == str(lifecycle.get("current_cycle_id") or "") else ""


def _scoped(bucket: dict[tuple[str, int], Any], cycle_key: str | None) -> dict[int, Any]:
    """``(cycle_id, round)`` 버킷에서 한 건 몫만 회차 키로 뽑는다.

    ``cycle_key=None`` 은 건 구분 없이 합치는 **기존 동작 보존 경로**다(건 기록이 아예
    없는 개편 전 주문). 건이 하나라도 있으면 항상 건 단위로 뽑아야 6월 건 1차와 8월 건
    1차가 한 통에 섞이지 않는다.
    """
    if cycle_key is not None:
        return {no: value for (cid, no), value in bucket.items() if cid == cycle_key}
    merged: dict[int, Any] = {}
    for (_cid, no), value in bucket.items():
        if isinstance(value, list):
            merged.setdefault(no, []).extend(value)
        else:
            merged[no] = value
    return merged


def _round_visit_date(round_systems: list[dict]) -> str:
    """그 회차의 마지막 '방문일 확정' system 문구에서 방문일(ISO)을 뽑는다. 없으면 ''."""
    for e in reversed(round_systems):
        text = str(e.get("text") or "").strip()
        if text.startswith("방문일 확정:"):
            return text.split(":", 1)[1].strip()
    return ""


def _effective_round_visit(
    round_visit: str, current_visit: str, today: datetime.date,
) -> str:
    """진행 회차 슬롯 판정용 방문일 — 그 회차에 확정된 날짜 우선.

    회차에 확정 로그가 없는데 현재 방문일이 이미 지났다면 그 날짜는 **이전 회차의
    방문**이다(미결 후 새 회차가 자동으로 '방문 완료'로 보이는 오판 방지). 미래/오늘
    날짜는 현재 회차 몫으로 인정한다(회차가 생기기 전 기록은 전부 1회차라 회차 로그로 잡힌다).
    """
    if round_visit:
        return round_visit
    parsed = parse_iso_date(current_visit)
    if parsed is not None and parsed >= today:
        return current_visit
    return ""


def _round_summary(entries: list[dict], visit_md: str) -> str:
    """접힌 회차 1줄 요약: '방안: <첫 방안 25자>'(없으면 첫 기록) + ' → 방문 M/D'."""
    plan = next((e for e in entries if e.get("type") == "plan"), None)
    base = plan or (entries[0] if entries else None)
    parts: list[str] = []
    if base is not None:
        prefix = "방안: " if base.get("type") == "plan" else ""
        parts.append(prefix + _preview_text(base.get("text"), limit=_SUMMARY_MAX))
    if visit_md:
        parts.append(f"방문 {visit_md}")
    return " → ".join(parts)


def _build_slots(
    *, entries: list[dict], has_verdict: bool, visit_date: Any, today: datetime.date,
) -> list[dict[str, str]]:
    """진행 회차 슬롯 칩 상태(done/next/wait) — 첫 미완 슬롯이 next 다.

    일정=현재 방문일 존재, 방문=방문일 경과(당일 포함), 판정=verdict 존재.
    방안/자재/컨택은 그 회차 사람 기록 유형 존재 여부.
    """
    types = {e.get("type") for e in entries}
    visit = parse_iso_date(visit_date)
    done = {
        "plan": "plan" in types,
        "material": "material" in types,
        "schedule": visit is not None,
        "contact": "call" in types,
        "visit": visit is not None and visit <= today,
        "verdict": has_verdict,
    }
    slots: list[dict[str, str]] = []
    next_taken = False
    for key, label in _SLOT_DEFS:
        if done[key]:
            state = "done"
        elif not next_taken:
            state, next_taken = "next", True
        else:
            state = "wait"
        slots.append({"key": key, "label": label, "state": state})
    return slots


def _decorated_verdict(entry: dict) -> dict[str, Any]:
    """회차 verdict 표시 dict(decorate 파생 포함) — 템플릿이 그대로 배치."""
    d = decorate_entry(entry)
    d["reason_preview"] = _preview_text(entry.get("text"), limit=_SUMMARY_MAX)
    return d


def _sort_desc(entries: list[tuple[str, int, dict]]) -> list[dict]:
    """(ts, idx) 역순 정렬 — ts 동률은 삽입 역순(타임라인 뷰와 동일 tie-break)."""
    return [e for _, _, e in sorted(entries, key=lambda t: (t[0], t[1]), reverse=True)]


def _build_round(
    no: int,
    *,
    people: list[tuple[str, int, dict]],
    systems: list[dict],
    verdict: dict | None,
    is_current: bool,
    current_completed: bool,
    visit_date: str,
    today: datetime.date,
    decorate: Callable[[dict], dict[str, Any]],
) -> dict[str, Any]:
    """회차 한 칸. 방문일도 그 건의 기록에서만 찾는다(지난 건 방문일이 새 건에 찍히지 않게)."""
    entries = _sort_desc(people)
    # 지금 건이 끝났으면(사무실이든 기사님이든) 판정이 없어도 진행 회차로 그리지 않는다(표시 전용).
    is_open = is_current and verdict is None and not current_completed
    round_visit = _round_visit_date(systems)
    visit_md = _short_md(round_visit)
    return {
        "no": no,
        "open": is_open,
        "completed": is_current and current_completed and verdict is None,
        "verdict": _decorated_verdict(verdict) if verdict else None,
        "summary": _round_summary(list(reversed(entries)), visit_md),
        "visit_md": visit_md,
        "slots": _build_slots(
            entries=entries, has_verdict=False, today=today,
            visit_date=_effective_round_visit(round_visit, visit_date, today),
        ) if is_open else [],
        "entries": [decorate(e) for e in entries[:_ROUND_ENTRY_LIMIT]],
        "hidden_count": max(len(entries) - _ROUND_ENTRY_LIMIT, 0),
    }


def _build_rounds(
    *,
    people: dict[int, list[tuple[str, int, dict]]],
    systems: dict[int, list[dict]],
    verdicts: dict[int, dict],
    is_current: bool,
    current_round: int,
    current_completed: bool = False,
    visit_date: str,
    today: datetime.date,
    decorate: Callable[[dict], dict[str, Any]],
) -> list[dict[str, Any]]:
    """한 건 몫의 회차 목록(최신 회차 먼저). 항목 모양은 기존 ``rounds`` 와 동일.

    Args:
        people/systems/verdicts: **그 건으로 이미 좁혀진** 회차별 버킷.
        is_current: 현재 건인가. 현재 건에서만 빈 진행 회차를 채우고 슬롯을 판정한다 —
            종결된 건·분류 안 된 옛 기록에 '다음: 방문' 슬롯을 그리면 거짓말이 된다.
        current_round: ``current_as_round`` 값(번호 규칙은 이번 범위에서 안 바꾼다).
        visit_date: 현재 방문일(flat) — 현재 건 진행 회차 슬롯 판정에만 쓴다.
        today: 기준일(KST). decorate: 항목 표시 dict 변환기.
    """
    # systems 도 회차 출처다. 이것을 빼면 사람 기록 없이 시스템 이벤트만 남은 **종결 건**이
    # 회차 0개가 되어 지난 건 블록이 통째로 '이 건 기록 없음'이 된다.
    nos = set(people) | set(verdicts) | set(systems)
    if is_current:
        nos.add(current_round)
    return [
        _build_round(
            no, people=people.get(no, []), systems=systems.get(no, []), verdict=verdicts.get(no),
            is_current=is_current, current_completed=current_completed,
            visit_date=visit_date, today=today, decorate=decorate)
        for no in sorted(nos, reverse=True)
    ]
