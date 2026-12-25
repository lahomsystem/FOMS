"""두 공장이 나눠 만드는 주문의 화면 값 — 첫 화면 줄의 공장 칸, 공장 완료를 묻는 창, 작업 시트의 공장 단추."""

from __future__ import annotations

from typing import Any, Iterable, Optional

from foms.areas.production_base.service.factory_constants import (
    FACTORIES,
    factory_label,
)
from foms.areas.production_base.service.factory_item_chips import item_factory_chips
from foms.areas.production_base.service.part_access import (
    can_finish_factory,
    can_revert_completed,
)
from foms.areas.production_base.service.part_constants import (
    MARK_STATE_DONE,
    PART_INSPECT,
    WORK_PART_KEYS,
)
from foms.areas.production_base.service.part_progress import (
    complete_state,
    part_done,
    part_progress,
)
from foms.areas.production_base.service.production_home_read_model import (
    format_step_at_kst,
)
from foms.services.orders.drawing_factory import (
    current_factories,
    factory_done_entry,
    has_second_factory,
    present_factories,
    sheet_factory,
)


def factory_finished(sd: Any, marks: Iterable[Any], factory: int, keys: Optional[set[str]] = None) -> bool:
    """그 공장 도면이 네 파트 모두 완료인지. 아무 일도 안 한 주문은 거짓이다.

    ``keys`` 가 있으면 그 도면(그날 몫)만 보고, 그 가운데 그 공장 도면이 없으면 거짓이다.
    """
    marks = list(marks)
    own = [entry["key"] for entry, f in current_factories(sd) if f == factory and (keys is None or entry["key"] in keys)]
    if keys is None:
        return bool(own) and all(part_done(sd, marks, part, factory=factory) for part in WORK_PART_KEYS)
    return bool(own) and all(part_progress(sd, marks, part, factory=factory, keys=own)["done"] for part in WORK_PART_KEYS)


def factory_counts(sd: Any, keys: Optional[set[str]] = None) -> dict[int, int]:
    """공장마다 지금 도면 수. ``keys`` 가 있으면 그 도면만 센다."""
    counts = {f: 0 for f in FACTORIES}
    for entry, factory in current_factories(sd):
        if keys is None or entry.get("key") in keys:
            counts[factory] += 1
    return counts


def drawing_cell(sd: Any, viewer: int, keys: Optional[set[str]] = None) -> Optional[dict[str, Any]]:
    """두 공장이 섞인 주문의 도면 칸 ``{lines: [{label, n, done, me}], pc}``. 2공장 도면이 없으면 None.

    ``viewer`` 는 보는 공장으로 그 줄이 위에 굵게 온다. ``keys`` 가 있으면 그날 몫 도면만 센다.
    """
    if not has_second_factory(sd):
        return None
    counts = factory_counts(sd, keys)
    if not any(counts.values()):
        return None
    order = sorted((f for f in FACTORIES if counts[f]), key=lambda f: (f != viewer, f))
    lines = [{"label": factory_label(f), "n": counts[f], "done": factory_done_entry(sd, f) is not None, "me": f == viewer}
             for f in order]
    pc = " · ".join(f"{line['label']} {line['n']}장" + (" 완료" if line["done"] else "") for line in lines)
    return {"lines": lines, "pc": pc}


def _done_tail(sd: Any, factory: int, counts: dict[int, int]) -> str:
    """'제작 완료' 작은 칸의 뒷글 — "2공장 완료 · 1공장 제작 중"."""
    rest = [f"{factory_label(f)} {'완료' if factory_done_entry(sd, f) is not None else '제작 중'}"
            for f in FACTORIES if f != factory and counts[f]]
    return " · ".join([f"{factory_label(factory)} 완료", *rest])


def attach_factory_rows(rows: Iterable[dict[str, Any]], *, viewer: int, group: Optional[int]) -> None:
    """생산 단계 행에 공장 칸을 단다. 2공장 화면이 켜졌을 때만 부른다.

    ``viewer`` 는 도면 칸에서 위에 올 공장, ``group`` 은 한 공장 계정의 공장이다(두 공장을 합쳐 보는 관리자 · PC 는 None).
    """
    for row in rows:
        if row.get("home_view") != "prod":
            continue
        row["fac_scene"] = (viewer, group)  # 날짜별로 나눈 줄이 그날 몫으로 다시 셀 때 쓴다(regroup_factory_row)
        _attach_row(row, viewer, group, None)


def _attach_row(row: dict[str, Any], viewer: int, group: Optional[int], keys: Optional[set[str]]) -> None:
    """한 줄에 공장 칸(``fac_dw`` · ``fac_elsewhere`` · ``fac_done``)을 단다. ``keys`` 가 있으면 그 도면만 센다."""
    sd = row.get("structured_data") or {}
    cell = drawing_cell(sd, viewer, keys)
    if cell is not None:
        row["fac_dw"] = cell
    if group is None:
        return
    counts = factory_counts(sd, keys)
    if not any(counts.values()):
        return
    if not counts.get(group):
        row["fac_elsewhere"] = factory_label(next(f for f in FACTORIES if f != group))  # 묶음 머리 "2공장 작업"
    elif cell is not None and factory_done_entry(sd, group) is not None:
        row["fac_done"] = _done_tail(sd, group, counts)


def regroup_factory_row(row: dict[str, Any], keys: Iterable[str], uids: Iterable[str]) -> None:
    """날짜별로 나눈 줄 사본의 공장 칸을 그날 몫으로 다시 센다.

    공장 칸은 날짜로 나누기 전에 달려 있어, 다시 세지 않으면 다른 날 제품의 칩과 도면 수가 함께 보인다.
    ``keys`` 는 그날 몫 도면 key, ``uids`` 는 그날 제품 열쇠다.
    """
    if "fac_items" in row:
        chips = item_factory_chips(row.get("structured_data"), refs=set(uids))
        if chips:
            row["fac_items"] = chips
        else:
            row.pop("fac_items")
    scene = row.get("fac_scene")
    if scene is None:
        return
    for field in ("fac_dw", "fac_elsewhere", "fac_done"):
        row.pop(field, None)
    if row.get("home_view") == "prod":
        _attach_row(row, scene[0], scene[1], set(keys))


def attach_factory_stage(rows: Iterable[dict[str, Any]], marks: Iterable[Any], group: int) -> None:
    """내 공장 공정은 다 끝났는데 공장 완료를 안 누른 줄의 단계 글을 "2공장 제작 완료만 남음"으로 바꾼다."""
    by_order: dict[int, list[Any]] = {}
    for mark in marks:
        by_order.setdefault(int(mark.order_id), []).append(mark)
    for row in rows:
        sd = row.get("structured_data") or {}
        if not row.get("fac_dw") or row.get("fac_done") or not row.get("home_has_run"):
            continue
        keys = (row.get("date_group") or {}).get("keys")  # 날짜별로 나눈 줄이면 그날 몫 도면만 본다
        if factory_done_entry(sd, group) is None and factory_finished(sd, by_order.get(int(row["id"]), []), group,
                                                                       set(keys) if keys is not None else None):
            row["fac_stage"] = f"{factory_label(group)} 제작 완료만 남음"


def factory_ready(sd: Any, entry: dict[str, Any], marks: Iterable[Any], user: Any, *, order_id: int, part: str,
                  target: Optional[str], stage: Optional[str], hold: bool) -> Optional[dict[str, Any]]:
    """검수 카드를 완료한 뒤 "2공장 제작 완료할까요?"를 물을지 정한다. 묻지 않으면 None, 물으면 :func:`factory_offer` 의 값.

    두 공장이 섞인 생산 단계 주문이고, 보류 중이 아니고, 그 공장 도면이 네 파트 모두 끝났는데 공장 완료는 아직이고,
    누른 사람이 그 공장을 완료할 수 있을 때만 묻는다.
    """
    if part != PART_INSPECT or target != MARK_STATE_DONE or stage != "PRODUCTION" or hold or not has_second_factory(sd):
        return None
    factory = sheet_factory(sd, entry)
    if factory_done_entry(sd, factory) is not None or not can_finish_factory(user, factory):
        return None
    marks = list(marks)
    if not factory_finished(sd, marks, factory):
        return None
    return factory_offer(sd, marks, factory, order_id=order_id)


def factory_offer(sd: Any, marks: Iterable[Any], factory: int, *, order_id: int) -> dict[str, Any]:
    """"2공장 제작 완료할까요?" 창에 쓸 값 ``{order_id, factory, label, sheets, final, others, message}``.

    ``final`` 은 이번이 마지막 공장인지다. 다른 공장이 공정을 끝내고 완료만 안 눌렀으면 "아직 제작 완료 전이에요",
    공정이 남았으면 "아직 제작 중이에요"로 가려 쓴다.
    """
    marks = list(marks)
    others = [f for f in present_factories(sd) if f != factory]
    final = all(factory_done_entry(sd, f) is not None for f in others)
    names = " · ".join(factory_label(f) for f in others)
    waiting = [f for f in others if factory_done_entry(sd, f) is None]
    word = "제작 완료 전" if all(factory_finished(sd, marks, f) for f in waiting) else "제작 중"
    tail = (f"{names}은 이미 완료했어요. 제작 완료하면 시공 대기로 넘어가요." if final
            else f"{names}은 아직 {word}이에요.") if others else "제작 완료하면 시공 대기로 넘어가요."
    sheets = factory_counts(sd)[factory]
    return {"order_id": order_id, "factory": factory, "label": factory_label(factory), "sheets": sheets, "final": final,
            "others": [factory_label(f) for f in others],
            "message": f"{factory_label(factory)} 도면 {sheets}장이 모두 완료됐어요. {tail}"}


def factory_left_message(factory: int, state: dict[str, Any]) -> str:
    """그 공장에 남은 공정을 알리는 글("2공장에 미완료가 있어요 — 엣지 1장 · 검수 2장")."""
    left = " · ".join(f"{m['label']} {state['left'].get(m['key'], 0)}장" for m in state["missing_steps"])
    return f"{factory_label(factory)}에 미완료가 있어요 — {left}"


def factory_step_fields(sd: Any, marks: Iterable[Any]) -> dict[str, Any]:
    """공정 API 응답에 더할 공장별 ``{"factories": {"1": {ready, why, done}, …}}``. 한 공장 주문은 빈 dict.

    작업 시트가 공정 칸을 바꾼 뒤 공장 완료 단추를 다시 그릴 때 쓴다. ``ready`` 는 공장 완료 API 와 같은 판정이다.
    """
    if not has_second_factory(sd):
        return {}
    marks = list(marks)
    out: dict[str, Any] = {}
    for factory in present_factories(sd):
        state = complete_state(sd, marks, factory=factory)
        out[str(factory)] = {"ready": bool(state["ready"]), "why": "" if state["ready"] else factory_left_message(factory, state),
                             "done": factory_done_entry(sd, factory) is not None}
    return {"factories": out}


def _status_word(sd: Any, factory: int) -> str:
    entry = factory_done_entry(sd, factory)
    if entry is None:
        return f"{factory_label(factory)} 제작 중"
    who = " ".join(p for p in (str(entry.get("by_name") or "").strip(), format_step_at_kst(entry.get("at"))) if p)
    return f"{factory_label(factory)} 완료" + (f"({who})" if who else "")


def factory_sheet_view(sd: Any, marks: Iterable[Any], user: Any, *, stage_label: str) -> Optional[dict[str, Any]]:
    """작업 시트의 공장 줄과 공장 단추. 한 공장 주문은 None.

    제작 중에는 내가 완료할 수 있고 아직 안 끝난 공장마다 완료 단추를 두고, 못 누르면 까닭을 붙인다. 완료 취소 단추는
    반장 · 관리자에게만 보인다. 내 공장 하나만 남았으면 주문 전체의 [제작 완료]를 대신 보인다(``show_complete``).
    제작이 끝난 뒤에는 관리자에게만 공장마다 완료 취소 단추를 둔다.
    """
    if not has_second_factory(sd):
        return None
    marks = list(marks)
    present = present_factories(sd)
    mine = [f for f in present if can_finish_factory(user, f)]
    view = {"line": " · ".join(_status_word(sd, f) for f in present), "buttons": [], "show_complete": True, "reopen": []}
    if stage_label == "제작완료":
        view["reopen"] = [{"factory": f, "label": f"{factory_label(f)} 완료 취소"} for f in mine] if len(mine) > 1 else []
        return view
    if stage_label != "제작중":
        return view
    undone = [f for f in present if factory_done_entry(sd, f) is None]
    view["show_complete"] = bool(undone) and len(undone) == 1 and undone[0] in mine
    revert = can_revert_completed(user)
    for factory in mine:
        if factory not in undone:
            if revert:
                view["buttons"].append({"factory": factory, "done": False, "label": f"{factory_label(factory)} 완료 취소",
                                        "ready": True, "why": ""})
        elif not view["show_complete"]:
            state = complete_state(sd, marks, factory=factory)
            # finished 는 그 공장 도면이 공정 넷을 모두 마쳤는지다. 검수 파트 계정에게는 이 단추만 보인다
            view["buttons"].append({"factory": factory, "done": True, "label": f"{factory_label(factory)} 제작 완료",
                                    "ready": bool(state["ready"]), "finished": factory_finished(sd, marks, factory),
                                    "why": "" if state["ready"] else factory_left_message(factory, state)})
    return view
