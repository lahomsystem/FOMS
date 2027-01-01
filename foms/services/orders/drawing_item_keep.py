"""도면을 새 파일로 바꿔도 "어느 제품 도면인지"를 잃지 않게 한다(설계서 2026-12-30-drawing-item-link-keep §3-1).

마법사 도면은 시트가 제품을 알지만 파일로 올린 도면은 모른다. 그래서 전달할 때마다 새 도면 줄의 ``item_uids`` 에 제품을 적는다.

* 바꾸는 도면이 확실하면(:func:`sure_pairs`) 그 도면의 제품을 이어받는다.
* 아니면 마법사 시트의 제품, 그것도 없으면 제품이 하나뿐인 주문의 그 제품이다. 그 밖에는 비워 둔다 — 짐작해서 적지 않는다.

순수 계산 · 쿼리 0. 부르는 쪽이 넘긴 ``structured_data`` 사본만 바꾼다.
"""

from __future__ import annotations

import uuid
from typing import Any, Iterable

from foms.services.orders.drawing_confirm_partial import file_item_uids, is_item_cancelled, item_ref
from foms.services.orders.drawing_transfer import clean_sheet_id
from foms.services.orders.structured_item_uid import ITEM_UID_KEY

__all__ = ["fixed_refs", "keep_items", "manual_pairs", "sure_pairs"]


def _key(entry: Any) -> str:
    return str(entry.get("key") or "").strip() if isinstance(entry, dict) else ""


def _sheet(entry: Any) -> str:
    return clean_sheet_id(entry.get("sheet_id")) if isinstance(entry, dict) else ""


def sure_pairs(plan: Any, old_files: list[Any], new_files: list[Any], picks: dict[str, str]) -> dict[str, str]:
    """사람이 고르지 않아도 되는 짝만 ``{새 도면 key: 바뀌는 도면 key}`` 로 준다.

    확실한 짝은 파일마다 고른 도면 · 같은 마법사 시트 · 남은 파일과 바꿀 도면이 하나씩일 때다. 바꿀 도면과 파일이 여럿이면
    ``plan.pairs`` 는 놓인 차례로 이은 값이라 쓰지 않는다.

    Args:
        plan: 자리 계산 결과(``FilePlan`` — 옛 코드와 새 코드가 저마다 가진 같은 모양).
        old_files: 전달 앞의 도면 목록. new_files: 이번 파일. picks: ``{새 key: 고른 옛 key 또는 "NEW"}``.
    """
    old_sheets = {_key(f): _sheet(f) for f in old_files if _key(f)}
    out: dict[str, str] = {}
    loose: list[str] = []
    for entry in new_files:
        key, sheet = _key(entry), _sheet(entry)
        old = plan.pairs.get(key)
        if key in picks:
            if old == picks[key]:
                out[key] = old
        elif sheet and old and old_sheets.get(old) == sheet:
            out[key] = old
        else:
            loose.append(key)
    if len(loose) != 1:
        return out
    old = plan.pairs.get(loose[0]) if len(plan.replace_target_keys) <= 1 else None
    if old is None and plan.mode == "REPLACE_ALL" and len(old_files) == len(new_files) == 1:
        old = _key(old_files[0])
    if old and old in old_sheets and old != loose[0]:
        out[loose[0]] = old
    return out


def manual_pairs(pairs: dict[str, str], new_files: list[Any]) -> dict[str, str]:
    """직접 올린 파일의 짝만 — 마법사 도면은 제 시트와 지문을 갖고 있어 옛 장의 신원을 물려받으면 안 된다."""
    manual = {_key(f) for f in new_files if not _sheet(f)}
    return {new: old for new, old in pairs.items() if new in manual}


def known_refs(sd: dict[str, Any], refs: Iterable[str]) -> list[str]:
    """제품 참조 가운데 지금 주문에 있는 제품(취소한 제품도)만 남긴다."""
    items = sd.get("items") if isinstance(sd.get("items"), list) else []
    now = {ref: item_ref(items, i) for i, item in enumerate(items) if isinstance(item, dict) for ref in (f"idx:{i}", item_ref(items, i))}
    return list(dict.fromkeys(now[ref] for ref in refs if ref in now))


def fixed_refs(sd: dict[str, Any], refs: Iterable[str]) -> list[str]:
    """제품 참조를 저장해도 되는 고유번호로 바꾼다. 없어진 제품은 뺀다.

    ``idx:0`` 은 제품 줄 차례가 바뀌면 다른 제품을 가리키므로 그 제품의 고유번호를 준다(없으면 새로 단다).
    """
    items = sd.get("items") if isinstance(sd.get("items"), list) else []
    rows = [i for i, item in enumerate(items) if isinstance(item, dict)]
    by_ref = {**{f"idx:{i}": i for i in rows}, **{item_ref(items, i): i for i in rows}}
    out: list[str] = []
    for ref in refs:
        if ref not in by_ref:
            continue
        item = items[by_ref[ref]]
        if item_ref(items, by_ref[ref]).startswith("idx:"):
            item[ITEM_UID_KEY] = str(uuid.uuid4())
        out.append(item[ITEM_UID_KEY].strip())
    return list(dict.fromkeys(out))


def _only_item(sd: dict[str, Any]) -> list[str]:
    items = sd.get("items") if isinstance(sd.get("items"), list) else []
    refs = [item_ref(items, i) for i, item in enumerate(items) if isinstance(item, dict) and not is_item_cancelled(item)]
    return refs if len(refs) == 1 else []


def keep_items(sd: dict[str, Any], *, pairs: dict[str, str], old_files: list[Any], new_files: list[Any]) -> None:
    """이번에 보낸 도면 줄마다 제품을 적는다(이미 적힌 줄 · 제품을 모르는 줄은 그대로).

    줄은 새 dict 로 바꾼다 — 전달 이력의 목록이 같은 dict 를 나눠 쓴다.

    Args:
        sd: 새 도면 목록까지 적은 ``structured_data`` 사본. pairs: :func:`sure_pairs`.
        old_files: 전달 앞의 도면 목록. new_files: 이번 파일.
    """
    old_by_key = {_key(f): f for f in old_files if _key(f)}
    sent = {_key(f) for f in new_files}
    rows = []
    for row in sd.get("drawing_current_files") or []:
        if _key(row) in sent and not row.get("item_uids"):
            old = old_by_key.get(pairs.get(_key(row), ""))
            refs = (file_item_uids(sd, old) if old else []) or file_item_uids(sd, row) or _only_item(sd)
            refs = fixed_refs(sd, refs)
            row = {**row, "item_uids": refs} if refs else row
        rows.append(row)
    sd["drawing_current_files"] = rows
