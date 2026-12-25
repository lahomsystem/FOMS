"""packing_factory.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.packing.queries.packing_factory import (
    doc_line_keys,
    factory_groups,
    factory_lines,
    is_factory_layout,
    stored_packing,
)
from foms.areas.packing.schemas.packing_factory import (
    LAYOUT_FACTORY,
    LAYOUT_KEY,
    LOADED_KEY,
)
from foms.areas.packing.service.packing_access import (
    FACTORY_FORBIDDEN_CODE,
    factory_forbidden_message,
)
from foms.areas.production_base.service.factory_constants import (
    DEFAULT_FACTORY,
    factory_label,
    normalize_factory,
)
from foms.areas.production_base.service.part_mark_gates import (
    DRAWING_REVISING,
    REVISING_MESSAGE,
)
from foms.services.orders.drawing_fix import Block, blocked, entry_blocked

NOT_ALL_CHECKED_MESSAGE = "전 항목 체크 후 출발 보고"  # 지금 글 그대로(출발 보고 문)
NOT_DONE_MESSAGE = "{label} 제작 완료 뒤에 상차 완료할 수 있어요."  # 공장 꼴 상차 완료 문(사장님 2026-11-24)


class PackingRefusal(Exception):
    """패킹 쓰기를 거절하는 까닭(상태 · 코드 · 글) — API 가 되감은 뒤 응답으로 바꾼다."""

    def __init__(self, status: int, code: str, message: str, extra: Optional[dict[str, Any]] = None) -> None:
        super().__init__(message)
        self.status, self.code, self.message, self.extra = status, code, message, extra or {}


def packing_glance(sd: Any) -> Optional[dict[str, Any]]:
    """공장 꼴 주문의 카드 글 재료 — 공장 꼴이 아니면 None(지금 글 그대로).

    Returns:
        ``{text, present, departed, groups}`` — text = "1공장 3/4 · 2공장 0/3"(공장이 하나면 "3/4"), present = 저장한 패킹이 있음
        (지금 카드가 숫자를 붙이는 조건과 같다).
    """
    if not is_factory_layout(sd):
        return None
    groups = factory_groups(sd)
    if len(groups) > 1:
        text = " · ".join(f"{g['label']} {g['checked']}/{g['total']}" for g in groups)
    else:
        text = f"{sum(g['checked'] for g in groups)}/{sum(g['total'] for g in groups)}"
    packing = stored_packing(sd)
    return {"text": text, "present": packing is not None, "departed": bool((packing or {}).get("departed_at")),
            "groups": len(groups)}


# --------------------------------------------------------------------------- #
# 쓰기 — 부르는 쪽이 잠근 행의 deepcopy 를 넘기고(재대입 · flag_modified · 이벤트는 부르는 쪽)
# --------------------------------------------------------------------------- #
def _require(factory: int, mine: tuple[int, ...]) -> None:
    if factory not in mine:
        raise PackingRefusal(403, FACTORY_FORBIDDEN_CODE, factory_forbidden_message(factory, mine), {"factory": factory})


def _require_made(group: dict[str, Any]) -> None:
    """상차 완료는 그 공장 제작 완료 뒤에만(사장님 2026-11-24) — 줄 체크 · 누락 신고 · 줄 더하기는 막지 않는다."""
    if not group["made"]:
        raise PackingRefusal(400, "PACKING_FACTORY_NOT_DONE", NOT_DONE_MESSAGE.format(label=group["label"]),
                             {"factory": group["factory"]})


def require_first_factory(mine: tuple[int, ...]) -> None:
    """지금 목록(1공장뿐인 주문) 쓰기 — 모든 줄이 1공장 몫이다(2공장 생산팀 계정은 못 씀)."""
    _require(DEFAULT_FACTORY, mine)


def _add_factory(raw: Any, present: list[int], mine: tuple[int, ...]) -> int:
    try:
        factory = normalize_factory(raw)
    except ValueError:
        raise PackingRefusal(400, "BAD_REQUEST", "공장 값이 올바르지 않아요.") from None
    if factory is not None:
        if factory not in present:
            raise PackingRefusal(400, "BAD_REQUEST", "공장 값이 올바르지 않아요.")
        _require(factory, mine)
        return factory
    choices = [f for f in present if f in mine]
    if len(choices) == 1:
        return choices[0]
    if not choices:
        _require(present[0], mine)
    raise PackingRefusal(400, "PACKING_FACTORY_REQUIRED", "어느 공장 줄인지 골라 주세요.")


def _record(packing: dict[str, Any], group: dict[str, Any], *, by_name: str, user_id: Any, now_iso: str) -> None:
    loaded = packing.get(LOADED_KEY) if isinstance(packing.get(LOADED_KEY), dict) else {}
    loaded[str(group["factory"])] = {"at": now_iso, "by_name": by_name, "by_user_id": user_id,
                                     "keys": [l["key"] for l in group["lines"]]}
    packing[LOADED_KEY] = loaded


def apply_factory_write(sd: dict[str, Any], *, updates: Any, add: Optional[dict[str, Any]], loaded: Optional[int],
                        departed: bool, mine: tuple[int, ...], by_name: str, user_id: Any, now_iso: str,
                        new_key: str) -> dict[str, Any]:
    """공장 꼴 패킹 쓰기(제자리) — 체크 · 누락 신고 · 줄 더하기 · 공장 상차 완료 · (옛 단추) 출발 보고.

    Args:
        sd: 잠근 주문 ``structured_data`` 의 사본.
        updates: ``[{key, checked?, issue?}]``(모양은 API 가 봤다). 지금 목록에 없는 열쇠는 지금처럼 건너뛴다.
        add: ``{label, qty, factory?}`` 또는 None(label 은 API 가 다듬었다).
        loaded: 상차 완료할 공장(1 · 2) 또는 None.
        departed: 옛 [상차 완료 → 출발 보고] 단추(남은 공장을 모두 상차 완료로 — 모든 줄 체크가 문).
        mine: 이 사람이 체크할 수 있는 공장(``packing_access.packing_factories``).
        by_name · user_id · now_iso: 누가 · 언제. new_key: 더한 줄 열쇠.

    Returns:
        ``{event_type, changed, factory?, factories?}`` — PACKING_UPDATED · PACKING_FACTORY_LOADED · PACKING_DEPARTED. ``changed``
        False = 이미 산 상차 완료 · 이미 한 출발 보고를 다시 보냈고 그 밖에 바꾼 것도 없음(부르는 쪽은 쓰지 않고 되감는다).

    Raises:
        PackingRefusal: 남의 공장 줄(403) · 공장 값(400) · 그 공장 줄이 다 체크 안 됨(400) · 출발 보고 문(400).
    """
    shipment = sd.get("shipment") if isinstance(sd.get("shipment"), dict) else {}
    sd["shipment"] = shipment
    packing = stored_packing(sd)
    if packing is None:
        packing = {"items": [], "updated_at": None}
        shipment["packing"] = packing
    packing[LAYOUT_KEY] = LAYOUT_FACTORY
    items = packing["items"]
    rows = {str(r.get("key")): r for r in items if isinstance(r, dict)}
    view = {l["key"]: l for l in factory_lines(sd)}
    revising = {} if packing.get("departed_at") else _revising_lines(sd)  # 출발 보고 뒤는 그대로(사장님 답 Q10)
    changed = bool(add)
    for upd in updates or []:
        line = view.get(upd.get("key")) if isinstance(upd, dict) else None
        if line is None:
            continue
        _require(line["factory"], mine)
        if "checked" in upd and line["key"] in revising:  # 고치는 도면 줄은 체크 · 체크 풀기 모두 막는다(C5)
            raise PackingRefusal(409, DRAWING_REVISING, REVISING_MESSAGE, {"numbers": [revising[line["key"]]]})
        changed = True
        row = rows.get(line["key"])
        if row is None:
            row = {"key": line["key"], "label": line["label"], "qty": 1, "checked": False, "at": None, "by_name": None,
                   "issue": None}
            items.append(row)
            rows[line["key"]] = row
        if "checked" in upd:
            checked = bool(upd.get("checked"))
            row.update(checked=checked, at=now_iso if checked else None, by_name=by_name if checked else None)
        if "issue" in upd:
            value = upd.get("issue")
            if value in (None, ""):
                row.update(issue=None, issue_at=None, issue_by_name=None)
            else:
                row.update(issue=value, issue_at=now_iso, issue_by_name=by_name)
    if add:
        present = sorted({l["factory"] for l in view.values()})
        factory = _add_factory(add.get("factory"), present, mine)
        items.append({"key": new_key, "label": add["label"], "qty": add["qty"], "checked": False, "at": None,
                      "by_name": None, "issue": None, "factory": factory})
    packing["updated_at"] = now_iso
    groups = factory_groups(sd)
    result: dict[str, Any] = {"event_type": "PACKING_UPDATED"}
    if loaded is not None:
        group = next((g for g in groups if g["factory"] == loaded), None)
        if group is None:
            raise PackingRefusal(400, "BAD_REQUEST", f"이 주문에는 {factory_label(loaded)} 줄이 없어요.")
        _require(loaded, mine)
        if group["loaded"] is None:  # 이미 산 상차 완료면 다시 안 적는다(시각 · 이름 · 열쇠 · 이벤트 그대로)
            _require_made(group)
            if group["checked"] < group["total"]:
                raise PackingRefusal(400, "PACKING_FACTORY_NOT_READY",
                                     f"{factory_label(loaded)} 줄을 모두 체크해야 상차 완료할 수 있어요.", {"factory": loaded})
            _record(packing, group, by_name=by_name, user_id=user_id, now_iso=now_iso)
            changed = True
            result = {"event_type": "PACKING_FACTORY_LOADED", "factory": loaded}
            groups = factory_groups(sd)
            if not packing.get("departed_at") and all(g["loaded"] for g in groups):
                packing["departed_at"], packing["departed_by_name"] = now_iso, by_name
                result = {"event_type": "PACKING_DEPARTED", "factory": loaded, "factories": [g["factory"] for g in groups]}
    if departed and not packing.get("departed_at"):  # 공장 꼴은 이미 출발 보고했으면 아무것도 안 바꾼다(옛 꼴 길은 지금처럼 다시 적음)
        for group in groups:  # 같은 문 — 제작 완료 전 공장이 하나라도 있으면 거절
            _require_made(group)
        total = sum(g["total"] for g in groups)
        if total == 0 or sum(g["checked"] for g in groups) < total:
            raise PackingRefusal(400, "PACKING_NOT_ALL_CHECKED", NOT_ALL_CHECKED_MESSAGE)
        for group in groups:
            if not group["loaded"]:
                _require(group["factory"], mine)
                _record(packing, group, by_name=by_name, user_id=user_id, now_iso=now_iso)
        packing["departed_at"], packing["departed_by_name"] = now_iso, by_name
        changed = True
        result = {"event_type": "PACKING_DEPARTED", "factories": [g["factory"] for g in groups]}
    return {**result, "changed": changed}


# --------------------------------------------------------------------------- #
# 고친 도면 줄(2026-11-25 설계서 §3-7 — 공장 꼴 패킹만, 1공장뿐 주문의 제품 3줄은 그대로)
# --------------------------------------------------------------------------- #
def line_revising(block: Block, entry: dict[str, Any]) -> bool:
    """도면 장 줄을 막을지 — **이 한 곳**이 정한다. 지금은 통째 막힘(대상 없는 영업 요청 등)도 모든 도면 줄을 막는다.

    통째일 때 도면 줄을 막을지는 사장님께 여쭙는 중(2026-11-25 D1 검토 판결 H) — 막지 않기로 하면 이 줄만
    ``return fix_ident(entry) in block.idents`` 로 바꾼다(도면별로 막힌 장만).
    """
    return entry_blocked(block, entry)


def _revising_lines(sd: Any) -> dict[str, int]:
    """막힌 도면(:func:`line_revising`)의 도면 장 줄 열쇠 → 도면 번호. 쿼리 0."""
    block = blocked(sd)
    if not block.whole and not block.idents:
        return {}
    return {key: no for no, (key, entry, _f) in enumerate(doc_line_keys(sd), 1) if line_revising(block, entry)}


def release_packing_checks(sd: dict[str, Any], idents: Any) -> list[str]:
    """바뀐 도면(열쇠 ``sheet:<id>`` · ``file:<key>``)의 패킹 줄 체크를 지운다(제자리 — 전달 쓰기가 같은 JSON 사본에서 부른다, D2).

    사장님 답 Q10 "고친 도면 줄의 체크 풀기" — 출발 보고(``departed_at``) 뒤에는 그대로 둔다. 공장 꼴 패킹 줄만(같은 시트가 두 번 온
    ``sheet:<id>:2`` 도 그 시트 줄). 상차 완료 기록은 고치지 않는다(체크가 풀리면 읽을 때 저절로 풀린다 — 지금 규칙). 누락 신고는 그대로.

    Args:
        sd: 고칠 ``structured_data`` 사본(부르는 쪽이 재대입 · ``flag_modified``).
        idents: 바뀐 도면 열쇠들(:func:`~foms.services.orders.drawing_fix.fix_ident` 꼴).

    Returns:
        체크를 지운 줄 열쇠(없으면 빈 목록).
    """
    packing = stored_packing(sd)
    wanted = {str(x) for x in idents or [] if isinstance(x, str) and x}
    if packing is None or packing.get("departed_at") or not wanted:
        return []
    released = []
    for row in packing["items"]:
        key = str(row.get("key") or "") if isinstance(row, dict) else ""
        base = key.rsplit(":", 1)[0] if key.startswith("sheet:") and key.count(":") == 2 else key
        if base in wanted and row.get("checked"):
            row.update(checked=False, at=None, by_name=None)
            released.append(key)
    return released


def strip_client_packing_state(sd: Any) -> list[str]:
    """손님 쪽이 보낸 ``structured_data`` 에서 패킹 자료(``shipment.packing``)를 뺀다(제자리) — 패킹 API 만 쓴다.

    주문 만들기(``order_create._prepare_structured``) · 초안 자동 저장(``erp_orders_structured.api_erp_draft_autosave``)처럼 손님 쪽
    JSON 을 통째로 저장하는 길이 부른다(``drawing_factory.strip_client_factory_state`` 와 같은 꼴). 폼 저장(PUT structured)은
    ``structured_form_projection.SERVER_LOCKED_SUBKEYS["shipment"]`` 잠금이 서버 값을 지킨다.

    Returns:
        뺀 경로(없으면 빈 목록).
    """
    shipment = sd.get("shipment") if isinstance(sd, dict) else None
    if isinstance(shipment, dict) and shipment.pop("packing", None) is not None:
        return ["shipment.packing"]
    return []
