"""도면 카드에 붙이는 '바뀜' 표의 글과, 그 표를 붙일 도면을 정한다."""

from __future__ import annotations

from typing import Any, Iterable, Optional

from foms.services.orders.confirm_drawing_gate import revision_request_target_keys
from foms.services.orders.drawing_fix import file_successor, fix_ident, idents_for_keys

#: 바뀐 것의 ``kind`` → 표에 적는 낱말.
CHANGE_TAG_NOUNS: dict[str, str] = {"construction_date": "시공일", "drawing": "도면", "factory": "공장"}

#: 영업이 도면 수정을 요청한 줄의 글.
REVISION_REQUEST_LABEL = "도면 수정 요청"

#: 새 도면을 기다리는 주문의 표.
REVISION_TAG = "도면 수정 중"

#: 도면팀 [수정 시작] 줄의 글. ``change_items.DRAWING_FIX_LINE_LABELS`` 와 같아야 한다(서로 불러 쓰면 import 가 맞물려 따로 적는다).
FIX_STARTED_LABEL = "도면 수정 중"

#: 아직 새 도면이 안 온 줄. 이 줄만 있는 도면은 :data:`REVISION_TAG` 를 단다.
WAITING_LABELS: tuple[str, ...] = (REVISION_REQUEST_LABEL, FIX_STARTED_LABEL)

#: 도면팀 [수정 취소] · 공장 요청 [요청 반려] 줄의 글. ``DRAWING_FIX_LINE_LABELS`` 와 같아야 한다.
FIX_STOPPED_LABEL = "도면 수정 취소"
FIX_REJECTED_LABEL = "도면 수정 요청 반려"

#: 새 도면 없이 원래 도면으로 돌아간 줄. 카드에 표를 붙이지 않고 '바뀐 것' 탭에만 보인다.
BACK_LABELS: tuple[str, ...] = (FIX_STOPPED_LABEL, FIX_REJECTED_LABEL)


def tag_items(alerts: Any) -> list[dict[str, Any]]:
    """카드 표를 만들 줄만 고른다. :data:`BACK_LABELS` 줄과, [수정 취소]로 없던 일이 된 앞선 [수정 시작] 줄을 뺀다.

    목록은 가장 새 줄이 앞이다. 취소한 뒤 다시 누른 [수정 시작] 줄은 남는다.
    """
    out: list[dict[str, Any]] = []
    stopped = False
    for item in alerts or []:
        if not isinstance(item, dict):
            continue
        label = item.get("label") if item.get("kind") == "drawing" else None
        stopped = stopped or label == FIX_STOPPED_LABEL
        if label in BACK_LABELS or (stopped and label == FIX_STARTED_LABEL):
            continue
        out.append(item)
    return out


def change_tag(alerts: Any) -> str:
    """카드 표의 글 — "시공일 바뀜", 여럿이면 새 줄부터 "도면 · 시공일 바뀜".

    새 도면을 기다리는 줄만 있으면 "도면 수정 중", 이름을 모르는 줄만 있으면 "바뀜", 줄이 없으면 "".
    """
    items = tag_items(alerts)
    if not items:
        return ""
    if all(a.get("kind") == "drawing" and a.get("label") in WAITING_LABELS for a in items):
        return REVISION_TAG
    nouns = list(dict.fromkeys(CHANGE_TAG_NOUNS[a.get("kind")] for a in items if a.get("kind") in CHANGE_TAG_NOUNS))
    return f"{' · '.join(nouns)} 바뀜" if nouns else "바뀜"


def restart_tag(alerts: Any) -> str:
    """'내 공정' 다시 시작 카드의 표 — :func:`change_tag` 에서 '도면'만 뺀 글.

    [다시 시작] 단추가 도면이 바뀌었다고 이미 말하므로 나머지 바뀐 것만 적는다.
    """
    return change_tag([a for a in tag_items(alerts) if a.get("kind") != "drawing"])


def revision_targets(entry: dict[str, Any], sd: Any, moved: Optional[dict[str, str]] = None) -> list[str]:
    """영업의 수정 요청이 가리킨 도면 열쇠. ``target_idents`` 가 없는 줄은 ``target_drawing_keys`` 를 지금 도면으로 푼다.

    도면팀이 파일을 바꿔 올리면 열쇠가 바뀌므로 이어받은 열쇠(``moved``)까지 넣는다. 못 찾으면 모든 도면에 표가 붙는다.
    """
    stored = entry.get("target_idents")
    idents = [x.strip() for x in stored if isinstance(x, str) and x.strip()] if isinstance(stored, list) else []
    return follow_idents(idents or idents_for_keys(sd, revision_request_target_keys(entry)), moved)


def factory_targets(rows: Iterable[Any]) -> list[str]:
    """공장을 옮긴 도면(``changes``)의 열쇠."""
    return [ident for ident in (fix_ident(r) for r in rows) if ident]


def _key(entry: Any) -> str:
    return str(entry.get("key") or "").strip() if isinstance(entry, dict) else ""


def _idents_by_key(sd: dict[str, Any]) -> dict[str, str]:
    """도면 파일 이름표(key) → 도면 열쇠. 전달 이력에서는 먼저 나온 것을 쓰고, 지금 도면에 있으면 그것이 이긴다."""
    ident_of: dict[str, str] = {}
    history = sd.get("drawing_transfer_history")
    entries = [e for e in history if isinstance(e, dict)] if isinstance(history, list) else []
    sent = [f for e in entries for f in (*(e.get("previous_current_files") or []), *(e.get("files") or []))]
    for f in sent:
        if _key(f) and fix_ident(f):
            ident_of.setdefault(_key(f), fix_ident(f))
    for f in sd.get("drawing_current_files") or []:
        if _key(f) and fix_ident(f):
            ident_of[_key(f)] = fix_ident(f)
    return ident_of


def successor_idents(sd: Any) -> dict[str, str]:
    """파일을 직접 올려 도면을 바꾼 경우의 옛 도면 열쇠 → 새 도면 열쇠. 바꾼 것이 없으면 빈 사전.

    옛 도면은 전달 이력(``previous_current_files`` · ``files``)과 지금 도면에서 찾는다.
    """
    pairs = file_successor(sd)
    if not pairs:
        return {}
    ident_of = _idents_by_key(sd)
    moved: dict[str, str] = {}
    for new, old in pairs.items():
        to = ident_of.get(new) or fix_ident({"key": new})
        for src in (ident_of.get(old), fix_ident({"key": old})):
            if src and src != to:
                moved[src] = to
    return moved


def follow_idents(idents: Iterable[str], moved: Optional[dict[str, str]] = None) -> list[str]:
    """도면 열쇠와 그 도면을 차례로 이어받은 열쇠들. 같은 열쇠는 한 번만 넣는다."""
    out: list[str] = []
    for ident in idents:
        seen = {ident}
        out.append(ident)
        while moved and ident in moved and moved[ident] not in seen:
            ident = moved[ident]
            seen.add(ident)
            out.append(ident)
    return list(dict.fromkeys(out))


def fix_line_targets(payload: Any, moved: Optional[dict[str, str]] = None) -> list[str]:
    """도면 수정 시작 · 취소 · 요청 반려 줄의 도면 열쇠와 이어받은 열쇠. 없으면 빈 목록."""
    raw = payload.get("idents") if isinstance(payload, dict) else None
    idents = [x.strip() for x in raw if isinstance(x, str) and x.strip()] if isinstance(raw, list) else []
    return follow_idents(idents, moved)


def transfer_targets(entry: dict[str, Any], moved: Optional[dict[str, str]] = None) -> list[str]:
    """도면 전달 줄이 새로 들인 도면 열쇠 — 이번 파일 가운데 앞 확정 도면에 없던 것.

    앞 목록이 없거나 새 파일이 없으면 빈 목록이고, 표는 주문의 모든 도면에 붙는다.
    """
    before = entry.get("previous_current_files")
    if not isinstance(before, list):
        return []
    old = {_key(f) for f in before}
    sent = [f for f in entry.get("files") or [] if _key(f) and _key(f) not in old]
    return follow_idents(dict.fromkeys(i for i in (fix_ident(f) for f in sent) if i), moved)


def card_alerts(alerts: Any, entry: dict[str, Any], entries: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """카드 한 장에 붙일 바뀐 줄. ``targets`` 가 지금 카드 가운데 있으면 그 카드에만 붙인다.

    ``targets`` 가 없거나 지금 카드와 하나도 안 맞으면 모든 카드에 붙인다.
    """
    ident = fix_ident(entry)
    known = {fix_ident(e) for e in entries}
    out = []
    for item in alerts or []:
        if not isinstance(item, dict):
            continue
        targets = set(item.get("targets") or ())
        if targets & known and ident not in targets:
            continue
        out.append(item)
    return out
