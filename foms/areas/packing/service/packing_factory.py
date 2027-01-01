"""공장마다 나눈 패킹의 쓰기 규칙. 2공장 도면이 섞인 주문은 줄, 상차 완료, 출발 보고를 공장별로 본다."""

from __future__ import annotations

from dataclasses import dataclass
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
from foms.areas.packing.service.packing_request import PackingRequest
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

NOT_ALL_CHECKED_MESSAGE = "전 항목 체크 후 출발 보고"
NOT_DONE_MESSAGE = "{label} 제작 완료 뒤에 상차 완료할 수 있어요."
ROW_NOT_HERE = "PACKING_ROW_NOT_HERE"
#: 생산 화면의 영어 표에 있는 두 문장이다.
ROW_NOT_HERE_MESSAGE = "저장하지 못했어요. 화면을 다시 열어 주세요."


@dataclass(frozen=True)
class Writer:
    """누가 언제 쓰는지. `factories` 는 이 사람이 체크할 수 있는 공장이다."""

    name: str
    user_id: Any
    now_iso: str
    factories: tuple[int, ...]


class PackingRefusal(Exception):
    """패킹 쓰기를 거절하는 까닭. 답에 쓸 상태, 코드, 글을 가진다."""

    def __init__(self, status: int, code: str, message: str, extra: Optional[dict[str, Any]] = None) -> None:
        super().__init__(message)
        self.status, self.code, self.message, self.extra = status, code, message, extra or {}


def row_not_here() -> PackingRefusal:
    """이 주문의 목록에 없는 줄. 다른 주문의 줄이거나, 화면을 연 뒤 도면이나 제품이 바뀌어 사라진 줄이다."""
    return PackingRefusal(409, ROW_NOT_HERE, ROW_NOT_HERE_MESSAGE)


def packing_glance(sd: Any) -> Optional[dict[str, Any]]:
    """카드에 쓰는 패킹 숫자. 공장마다 나눈 주문이 아니면 None.

    `{text, present, departed, groups}` 를 돌려준다. `text` 는 "1공장 3/4 · 2공장 0/3" 이고 공장이 하나면
    "3/4" 다. `present` 는 패킹을 저장한 적이 있는지다.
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


def _require(factory: int, mine: tuple[int, ...]) -> None:
    if factory not in mine:
        raise PackingRefusal(403, FACTORY_FORBIDDEN_CODE, factory_forbidden_message(factory, mine), {"factory": factory})


def _require_made(group: dict[str, Any]) -> None:
    """상차 완료는 그 공장이 제작을 마친 뒤에만 한다. 줄 체크와 누락 신고는 막지 않는다."""
    if not group["made"]:
        raise PackingRefusal(400, "PACKING_FACTORY_NOT_DONE", NOT_DONE_MESSAGE.format(label=group["label"]),
                             {"factory": group["factory"]})


def require_first_factory(mine: tuple[int, ...]) -> None:
    """1공장뿐인 주문은 모든 줄이 1공장 몫이다. 2공장만 맡은 사람은 쓸 수 없다."""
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


def new_row(key: str, label: str, qty: Any = 1) -> dict[str, Any]:
    """아직 아무도 손대지 않은 저장 줄."""
    return {"key": key, "label": label, "qty": qty, "checked": False, "at": None, "by_name": None, "issue": None}


def write_row(row: dict[str, Any], update: dict[str, Any], writer: Writer) -> None:
    """줄에 체크와 누락 신고를 적는다. 보낸 칸만 고치므로 둘이 서로를 덮지 않는다."""
    if "checked" in update:
        checked = bool(update.get("checked"))
        row.update(checked=checked, at=writer.now_iso if checked else None, by_name=writer.name if checked else None)
    if "issue" in update:
        issue = update.get("issue")
        if issue in (None, ""):
            row.update(issue=None, issue_at=None, issue_by_name=None)
        else:
            row.update(issue=issue, issue_at=writer.now_iso, issue_by_name=writer.name)


def apply_factory_write(
    sd: dict[str, Any], wanted: PackingRequest, writer: Writer, *, new_key: str
) -> dict[str, Any]:
    """공장마다 나눈 패킹에 쓴다. `sd` 는 잠근 주문 문서의 사본이고 그 자리에서 고친다.

    `{event_type, changed, factory?, factories?}` 를 돌려준다. `changed` 가 False 면 이미 한 상차 완료나
    출발 보고를 다시 보낸 것이니 부른 쪽은 쓰지 않는다. 쓸 수 없으면 `PackingRefusal`.
    """
    packing = _packing_to_write(sd)
    lines = {line["key"]: line for line in factory_lines(sd)}
    changed = _write_lines(sd, packing, lines, wanted.updates or [], writer)
    if wanted.new_line:
        _add_line(packing, lines, wanted.new_line, new_key, writer)
        changed = True
    packing["updated_at"] = writer.now_iso
    loaded = _load_factory(sd, packing, wanted.loaded, writer) if wanted.loaded is not None else None
    departed = _depart(sd, packing, writer) if wanted.departed and not packing.get("departed_at") else None
    result = departed or loaded or {"event_type": "PACKING_UPDATED"}
    return {**result, "changed": changed or bool(loaded or departed)}


def _packing_to_write(sd: dict[str, Any]) -> dict[str, Any]:
    """문서 안의 패킹 칸을 공장 꼴로 표시해 돌려준다. 없으면 빈 칸을 만든다."""
    if not isinstance(sd.get("shipment"), dict):
        sd["shipment"] = {}
    packing = stored_packing(sd)
    if packing is None:
        packing = {"items": [], "updated_at": None}
        sd["shipment"]["packing"] = packing
    packing[LAYOUT_KEY] = LAYOUT_FACTORY
    return packing


def _write_lines(
    sd: dict[str, Any], packing: dict[str, Any], lines: dict[str, dict[str, Any]], updates: list[Any], writer: Writer
) -> bool:
    """보낸 줄마다 체크와 누락 신고를 적는다. 하나라도 적었으면 True. 지금 목록에 없는 줄이 있으면 모두 거절한다."""
    rows = {str(row.get("key")): row for row in packing["items"] if isinstance(row, dict)}
    # 출발 보고를 한 뒤에는 도면을 고치는 중이어도 막지 않는다
    revising = {} if packing.get("departed_at") else _revising_lines(sd)
    changed = False
    for update in updates:
        if not isinstance(update, dict):
            continue
        line = lines.get(update.get("key"))
        if line is None:
            raise row_not_here()
        key = line["key"]
        _require(line["factory"], writer.factories)
        if "checked" in update and key in revising:
            raise PackingRefusal(409, DRAWING_REVISING, REVISING_MESSAGE, {"numbers": [revising[key]]})
        if key not in rows:
            rows[key] = new_row(key, line["label"])
            packing["items"].append(rows[key])
        write_row(rows[key], update, writer)
        changed = True
    return changed


def _add_line(
    packing: dict[str, Any], lines: dict[str, dict[str, Any]], add: dict[str, Any], new_key: str, writer: Writer
) -> None:
    present = sorted({line["factory"] for line in lines.values()})
    factory = _add_factory(add.get("factory"), present, writer.factories)
    packing["items"].append({**new_row(new_key, add["label"], add["qty"]), "factory": factory})


def _load_factory(
    sd: dict[str, Any], packing: dict[str, Any], factory: int, writer: Writer
) -> Optional[dict[str, Any]]:
    """한 공장을 상차 완료로 적는다. 마지막 공장이면 출발 보고까지 한다. 이미 상차 완료면 None."""
    group = next((g for g in factory_groups(sd) if g["factory"] == factory), None)
    if group is None:
        raise PackingRefusal(400, "BAD_REQUEST", f"이 주문에는 {factory_label(factory)} 줄이 없어요.")
    _require(factory, writer.factories)
    if group["loaded"] is not None:
        return None
    _require_made(group)
    if group["checked"] < group["total"]:
        message = f"{factory_label(factory)} 줄을 모두 체크해야 상차 완료할 수 있어요."
        raise PackingRefusal(400, "PACKING_FACTORY_NOT_READY", message, {"factory": factory})
    _record_loaded(packing, group, writer)
    groups = factory_groups(sd)
    if packing.get("departed_at") or not all(g["loaded"] for g in groups):
        return {"event_type": "PACKING_FACTORY_LOADED", "factory": factory}
    return {**_record_departed(packing, groups, writer), "factory": factory}


def _depart(sd: dict[str, Any], packing: dict[str, Any], writer: Writer) -> dict[str, Any]:
    """출발 보고. 남은 공장을 모두 상차 완료로 적는다. 모든 공장이 제작을 마치고 모든 줄이 체크돼 있어야 한다."""
    groups = factory_groups(sd)
    for group in groups:
        _require_made(group)
    total = sum(g["total"] for g in groups)
    if total == 0 or sum(g["checked"] for g in groups) < total:
        raise PackingRefusal(400, "PACKING_NOT_ALL_CHECKED", NOT_ALL_CHECKED_MESSAGE)
    for group in groups:
        if not group["loaded"]:
            _require(group["factory"], writer.factories)
            _record_loaded(packing, group, writer)
    return _record_departed(packing, groups, writer)


def _record_loaded(packing: dict[str, Any], group: dict[str, Any], writer: Writer) -> None:
    loaded = packing.get(LOADED_KEY) if isinstance(packing.get(LOADED_KEY), dict) else {}
    loaded[str(group["factory"])] = {"at": writer.now_iso, "by_name": writer.name, "by_user_id": writer.user_id,
                                     "keys": [line["key"] for line in group["lines"]]}
    packing[LOADED_KEY] = loaded


def _record_departed(packing: dict[str, Any], groups: list[dict[str, Any]], writer: Writer) -> dict[str, Any]:
    packing["departed_at"], packing["departed_by_name"] = writer.now_iso, writer.name
    return {"event_type": "PACKING_DEPARTED", "factories": [g["factory"] for g in groups]}


def line_revising(block: Block, entry: dict[str, Any]) -> bool:
    """도면 한 장의 줄을 막을지 정하는 단 한 곳. 대상을 적지 않은 고침 요청은 모든 도면 줄을 막는다."""
    return entry_blocked(block, entry)


def _revising_lines(sd: Any) -> dict[str, int]:
    """고치는 중이라 막힌 줄. 줄 열쇠마다 도면 번호를 준다."""
    block = blocked(sd)
    if not block.whole and not block.idents:
        return {}
    return {key: no for no, (key, entry, _f) in enumerate(doc_line_keys(sd), 1) if line_revising(block, entry)}


def release_packing_checks(sd: dict[str, Any], idents: Any) -> list[str]:
    """바뀐 도면의 줄에서 체크를 지우고, 지운 줄 열쇠를 돌려준다. `sd` 를 그 자리에서 고친다.

    `idents` 는 바뀐 도면 열쇠(`sheet:<id>` · `file:<key>`)다. 같은 시트가 두 번 올라 `sheet:<id>:2` 가 된 줄도
    함께 푼다. 출발 보고를 한 뒤에는 그대로 둔다. 상차 완료 기록은 체크가 풀리면 읽을 때 저절로 무효가 된다.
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
    """화면이 보낸 주문 문서에서 패킹 칸을 뺀다. 패킹은 패킹 저장 주소로만 쓴다.

    주문을 만들 때와 초안을 자동 저장할 때 부른다. 뺀 자리를 목록으로 돌려준다.
    """
    shipment = sd.get("shipment") if isinstance(sd, dict) else None
    if isinstance(shipment, dict) and shipment.pop("packing", None) is not None:
        return ["shipment.packing"]
    return []
