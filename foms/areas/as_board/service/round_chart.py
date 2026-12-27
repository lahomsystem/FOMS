"""기록 창 한 벌(건마다 · 회차마다)을 만든다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.as_board.service.round_card import state_card, symptom_text, visit_values
from foms.areas.as_board.service.round_entries import Decorate, decorate_with_files, sort_round_entries
from foms.areas.as_board.service.round_parts import build_rounds, rounds_of_cycle
from foms.areas.as_visits.service.cycle_view import closed_cycle_summaries, cycle_summary, is_history_unknown
from foms.areas.as_visits.service.log import current_as_round
from foms.areas.as_visits.service.status import AS_COMPLETED, current_cycle, cycle_status
from foms.services.erp_display import get_today_kst


def _assign_display_numbers(
    cycle_groups: list[dict[str, Any]], unassigned_rounds: list[dict[str, Any]],
    start: int = 0,
) -> None:
    """회차 dict 에 **표시 전용** 통합 번호(``display_no``)를 붙인다(제자리 변경).

    사용자는 화면의 ``N차`` 를 "이 주문의 몇 번째 AS 처리인가"로 읽는다. 그런데 스탬프
    번호(``as_log[].round`` = ``current_as_round``)는 **한 건 안의 판정 회차**라, 재접수로
    새 건이 열려도 미결 판정이 없으면 그대로 1이다 — 지난 건도 1차, 새 건도 1차로 보인다
    (``current_cycle_ordinal == 2`` 인데 배지는 ``1차``).
    건 순번과 판정 회차가 같은 단어(``차``)를 쓰는 게 원인이다.

    그래서 **스탬프는 그대로 두고**(``data-round`` 계약·서버 규약 불변) 표시용 번호만
    오래된 건 → 그 건 안의 오래된 회차 순으로 1부터 다시 매긴다. 종결 건 회차에는
    ``closed_cycle`` 을 세워 템플릿이 ``· 종결`` 을 붙일 수 있게 한다.

    Args:
        cycle_groups: ``[현재 건, 종결 건 최신순]`` — 각 그룹의 ``rounds`` 는 최신 회차 먼저.
        unassigned_rounds: 건 표식이 없는 옛 기록 회차. 어느 건인지 모르므로 **번호를
            주지 않고** ``unassigned`` 를 세운다 — 여기에 번호를 붙이면 통합 순번과 나란히
            또 다른 "1차"가 떠서 방금 고친 혼동이 되살아난다(템플릿이 '옛 기록'으로 낸다).
        start: 건 기록 이전에 끝난 AS 처리 수(:func:`_pre_cycle_offset`). 번호를 그만큼 밀어서 센다.
    """
    counter = start
    # 오래된 건부터(= groups 역순), 건 안에서는 오래된 회차부터(= rounds 역순).
    for group in reversed(cycle_groups):
        closed = not group.get("is_current")
        rounds = group.get("rounds") or []
        for r in reversed(rounds):
            counter += 1
            r["display_no"] = counter
            r["closed_cycle"] = closed
        if not rounds:
            # 기록이 한 줄도 없는 건도 번호 한 칸을 먹는다 — 안 그러면 "접수만 하고 아직
            # 아무것도 안 쓴 건" 뒤에 열린 재접수가 다시 1차로 보인다.
            counter += 1
    for r in unassigned_rounds:
        r["closed_cycle"] = False
        r["unassigned"] = True


def _pre_cycle_offset(sd: dict) -> int:
    """건(cycle) 기록이 생기기 전에 이미 끝난 AS 가 있으면 1, 아니면 0.

    개편 전 주문은 지난 AS 가 ``as_content`` 글(→ legacy 항목)로만 남아 있다. 그 뒤 재접수로
    첫 건이 열리면 건 순번이 1이라 화면이 "1차"로 보인다(지난 AS
    처리 후 재접수인데 1차). 첫 건이 레거시 전환 건이면 legacy 글은 그 건 자신의 원문이고,
    무편집 재접수면 legacy 글이 첫 건 원문과 같으므로 둘 다 밀지 않는다.
    """

    cycles = ((sd.get("as_lifecycle") or {}).get("cycles") or []) if isinstance(sd.get("as_lifecycle"), dict) else []
    first = next((c for c in cycles if isinstance(c, dict)), None)
    if first is None or is_history_unknown(first):
        return 0
    first_text = str(first.get("initial_content") or "").strip()
    shipment = sd.get("shipment") or {}
    entries = shipment.get("as_log") if isinstance(shipment.get("as_log"), list) else []
    for e in entries:
        if (isinstance(e, dict) and e.get("legacy") is True and e.get("deleted") is not True
                and str(e.get("text") or "").strip() and str(e.get("text") or "").strip() != first_text):
            return 1
    return 0


def _build_cycle_groups(
    sd: dict,
    *,
    buckets: tuple[dict, dict, dict],
    current_round: int,
    visit_date: str,
    today: datetime.date,
    decorate: Decorate,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """건(cycle) 단위 묶음 조립. 반환 ``(cycle_groups, rounds, unassigned_rounds)``.

    현재 건이 맨 앞이고 그다음이 종결 건 최신순이다. 건 요약은 투영 SSOT
    (``as_cycle_view.cycle_summary``)를 그대로 실어 ``history_unknown``(이력 시작 전)
    까지 템플릿이 그릴 수 있게 한다.
    """

    people, systems, verdicts = buckets
    completed = _current_cycle_completed(sd)

    def _rounds(cycle_key: str | None, is_current: bool) -> list[dict[str, Any]]:
        return build_rounds(
            people=rounds_of_cycle(people, cycle_key), systems=rounds_of_cycle(systems, cycle_key),
            verdicts=rounds_of_cycle(verdicts, cycle_key), is_current=is_current,
            current_round=current_round, visit_date=visit_date, today=today,
            decorate=decorate, current_completed=is_current and completed)

    current = cycle_summary(sd, current_cycle(sd))
    if current is None:
        # 건 기록이 없는 주문: 건 구분 없이 전체를 세던 기존 계산 그대로(회귀 0).
        return [], _rounds(None, True), []
    groups = [{
        "summary": current, "is_current": True,
        "rounds": _rounds(str(current.get("cycle_id") or ""), True),
    }]
    for summary in closed_cycle_summaries(sd):
        groups.append({
            "summary": summary, "is_current": False,
            "rounds": _rounds(str(summary.get("cycle_id") or ""), False),
        })
    unassigned = _rounds("", False)
    # 표시 전용 통합 번호는 그룹이 다 모인 뒤에 매긴다. rounds 객체는 groups[0]["rounds"]
    # 와 **같은 객체**라 제자리 변경이면 최상위 rounds 에도 그대로 보인다.
    _assign_display_numbers(groups, unassigned, start=_pre_cycle_offset(sd))
    return groups, groups[0]["rounds"], unassigned


def _place_receptions(
    sd: dict,
    first_receptions: dict[str, tuple[int, int, dict]],
    round_people: dict[tuple[str, int], list[tuple[str, int, dict]]],
) -> tuple[dict | None, dict[str, dict]]:
    """건마다 첫 접수 원문을 **그 건 자리**에 놓는다. 반환 ``(맨 아래 접수 줄, {지난 건 id: 접수})``.

    예전에는 주문 전체의 첫 접수 하나만 맨 아래 '접수' 줄에 냈다. 재접수로 새 건이 열리면 그
    줄이 지난 건 접수인데 현재 건 아래 붙어 보이고, 지난 건 블록에는 접수 글 · 접수 사진이
    빠졌다(재접수하면 앞 자료가 사라진 것처럼 보였다).

    * 현재 건의 접수 → 맨 아래 접수 줄. 지난 건의 접수 → 그 건 블록.
    * 현재 건에 접수 글이 없고 건 표식 없는 옛 접수가 있으면 그 글을 접수 줄에 둔다(예전 동작).
    * 건 기록이 없는 주문은 전체 첫 접수가 접수 줄이다(예전 동작).
    * 자리를 못 찾은 접수는 버리지 않고 회차 기록 표(``round_people``)로 돌려보낸다.

    Args:
        sd: 주문 structured_data.
        first_receptions: ``{건 표식: (as_log 순번, 회차, 항목)}`` — 건마다 첫 접수.
        round_people: 회차 기록 버킷(제자리 변경 — 자리 없는 접수가 여기로 간다).
    """

    left = dict(first_receptions)
    cur = current_cycle(sd)
    past: dict[str, dict] = {}
    if cur is None:
        first_key = min(left, key=lambda k: left[k][0], default=None)
        anchor = left.pop(first_key)[2] if first_key is not None else None
    else:
        cur_id = str(cur.get("cycle_id") or "")
        picked = left.pop(cur_id, None) or left.pop("", None)
        anchor = picked[2] if picked else None
        for summary in closed_cycle_summaries(sd):
            found = left.pop(str(summary.get("cycle_id") or ""), None)
            if found:
                past[str(summary.get("cycle_id") or "")] = found[2]
    for cycle_key, (idx, round_no, entry) in left.items():
        round_people.setdefault((cycle_key, round_no), []).append((entry.get("ts") or "", idx, entry))
    return anchor, past


def _current_cycle_completed(sd: dict) -> bool:
    """지금 건(cycle)이 COMPLETED 인가. 건이 없는 옛 주문은 False."""

    cycle = current_cycle(sd)
    return cycle is not None and cycle_status(cycle) == AS_COMPLETED


def _current_display_round(rounds: list[dict[str, Any]], fallback: int) -> int:
    """헤드/입력창이 쓸 **표시용 현재 회차**. 진행 중 회차의 ``display_no`` 가 정답이다.

    진행 회차가 없으면(=현재 건이 완결) 마지막으로 매긴 번호, 재번호 자체가 없는
    개편 전 주문이면 스탬프 값(``fallback`` = ``current_as_round``)을 그대로 쓴다.
    """
    open_round = next((r for r in rounds if r.get("open") and r.get("display_no")), None)
    if open_round is not None:
        return int(open_round["display_no"])
    numbers = [r["display_no"] for r in rounds if r.get("display_no")]
    return max(numbers) if numbers else fallback


def _fill_groups(
    cycle_groups: list[dict[str, Any]],
    past_receptions: dict[str, dict],
    completions: dict[str, dict],
    decorate: Decorate,
) -> None:
    """건마다 접수 원문(지난 건만)과 기사님 완료 줄을 붙인다(제자리 변경)."""
    for group in cycle_groups:
        cycle_id = str(group["summary"].get("cycle_id") or "")
        past = past_receptions.get(cycle_id)
        group["reception"] = decorate(past) if past and not group["is_current"] else None
        group["completion"] = completions.get(cycle_id)


def _asks_verdict(rounds: list[dict[str, Any]]) -> bool:
    """방문이 끝난 진행 회차가 있어 판정을 물어야 하는가."""
    open_round = next((r for r in rounds if r["open"]), None)
    return bool(open_round) and any(
        s["key"] == "visit" and s["state"] == "done" for s in open_round["slots"])


def build_as_round_chart_view(
    sd: dict | None,
    *,
    today: datetime.date | None = None,
    attachments_by_log_id: dict[str, list[dict]] | None = None,
) -> dict[str, Any]:
    """기록 창 한 벌을 만든다(sd 를 바꾸지 않는다).

    ``attachments_by_log_id`` 는 as_log 항목 id → 첨부 목록이다. 여기서 조회하면 항목마다 쿼리가
    돌아 느려지므로 부르는 쪽이 한 번에 읽어 넘긴다. 없으면 기록 줄에 썸네일이 붙지 않는다.

    ``rounds`` 는 현재 건의 회차(최신 먼저)이고 ``cycle_groups[0]["rounds"]`` 와 같은 객체다.
    ``cycle_groups`` 는 현재 건, 그다음 끝난 건 최신순이다. 현재 건의 접수 원문은 맨 바깥
    ``reception`` 에, 지난 건의 것은 그 건 안에 있다. ``unassigned_rounds`` 는 건 표식이 없는
    옛 기록이고, 시각으로 짐작해 건에 끼워 넣지 않는다. ``no`` · ``current_round`` 는 저장된
    번호 그대로다(``data-round`` 가 읽는다). 화면에 보이는 번호는 ``display_no`` 다.
    """

    today = today or get_today_kst()
    sd = sd if isinstance(sd, dict) else {}
    decorate = decorate_with_files(attachments_by_log_id if isinstance(attachments_by_log_id, dict) else {})
    shipment = sd.get("shipment") or {}
    entries = shipment.get("as_log") if isinstance(shipment.get("as_log"), list) else []
    sorted_entries = sort_round_entries(sd, entries, decorate)
    anchor, past_receptions = _place_receptions(sd, sorted_entries.first_receptions, sorted_entries.people)
    reception = decorate(anchor) if anchor else None

    current = current_as_round(sd)
    # 회차 목록: 기록·판정이 있는 회차 ∪ 현재 회차(막 열린 빈 회차 포함)를 **건 안에서만**.
    cycle_groups, rounds, unassigned_rounds = _build_cycle_groups(
        sd, buckets=(sorted_entries.people, sorted_entries.systems, sorted_entries.verdicts),
        current_round=current, visit_date=visit_values(sd)[1], today=today, decorate=decorate)
    _fill_groups(cycle_groups, past_receptions, sorted_entries.completions, decorate)
    return {
        "state_card": state_card(sd, sorted_entries.histories, today),
        "symptom_preview": symptom_text(sd, entries, reception),
        "rounds": rounds,
        "cycle_groups": cycle_groups,
        "unassigned_rounds": unassigned_rounds,
        "reception": reception,
        "completion": cycle_groups[0]["completion"] if cycle_groups else None,
        # 머리 글을 '완결'로 보이게 하는 표시용 값. 누가 끝냈든, 판정이 없어도 완결이다.
        "cycle_completed": _current_cycle_completed(sd),
        "legacy": sorted_entries.legacy,
        "current_round": current,
        # 화면 표기용 회차 — 스탬프(current_round)와 달리 건을 넘어 이어서 센다.
        "current_display_round": _current_display_round(rounds, current),
        "verdict_prompt": _asks_verdict(rounds),
        "count": sorted_entries.human_count + len(sorted_entries.legacy),
    }
