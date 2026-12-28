"""주문 문서 둘을 견줘 바뀐 칸을 찾는다."""

from __future__ import annotations

import json
from typing import Any, Iterable

from foms.areas.order_rules.service.diff_values import (
    CONTENT_MODIFIED_MARK,
    DiffResult,
    ITEM_FIELDS,
    MAX_CHANGES,
    SCALAR_PATHS,
    SITE_EXTRA_PATH,
    SITE_EXTRA_UNIT,
    change_line,
    value_at,
    is_numeric_path,
    is_unset,
    normalize_value,
)
from foms.areas.order_rules.service.item_uid import item_uid_of
from foms.services.shipment.item_load import load_label, loads_by_position


def _items_of(source: Any) -> list[dict[str, Any]]:
    """``structured_data['items']`` 를 dict 목록으로 정규화한다.

    :param source: ``structured_data``.
    :return: 품목 dict 목록(형식이 아니면 빈 목록).
    """
    if not isinstance(source, dict):
        return []
    items = source.get("items")
    if not isinstance(items, list):
        return []
    return [item if isinstance(item, dict) else {} for item in items]


def _item_name(item: dict[str, Any]) -> str | None:
    """품목 표시명(``product_name``)을 꺼낸다.

    :param item: 품목 dict.
    :return: 이름 문자열 또는 ``None``.
    """
    name = normalize_value(item.get("product_name"), numeric=False)
    return name if isinstance(name, str) else None


def _spec_rows_summary(item: dict[str, Any]) -> tuple[Any, str | None]:
    """규격표(``spec_rows``)를 비교키와 표시값으로 요약한다.

    셀 단위 diff 는 v1 범위 밖이다 — 행 수와 안정 직렬화만 보고 "몇 행에서 몇 행" 으로 남긴다.

    :param item: 품목 dict.
    :return: ``(비교키, 표시값)``. 규격표가 없으면 ``(None, None)``.
    """
    rows = item.get("spec_rows")
    if not isinstance(rows, list) or not rows:
        return None, None
    try:
        key = json.dumps(rows, sort_keys=True, ensure_ascii=False)
    except (TypeError, ValueError):
        key = repr(rows)
    return key, f"{len(rows)}행"


def _site_extra_summary(source: Any) -> tuple[Any, str | None]:
    """현장 특이사항(``shipment.site_extra``)을 **견줄 값과 보일 값으로 나눠** 요약한다.

    ``{text, color}`` 가 20개까지, 글은 500자까지 들어간다. 그대로 실으면 120자에서 잘려, 앞부분이 같으면
    **이전 값과 새 값이 똑같아 보인다**. 그래서 견줄 때는 내용을 모두 보고, 보일 때는 건수만 보인다.

    * 건수로 견주면 "3건 가운데 한 줄의 글만 고친" 변경을 놓친다. ``엘리베이터 없음`` 한 줄이 빠지면 시공이
      멈추므로 놓치면 안 된다.
    * 내용을 모두 보이기에는 너무 길다. 몇 건에서 몇 건이 됐는지만 남기고 본문은 주문 화면에서 본다.

    **차례가 바뀐 것도 바뀐 것이다**(차례가 곧 중요한 순서다). 글이 빈 항목은 빼고 견준다.

    :param source: ``structured_data``.
    :return: ``(견줄 값, 보일 값)``. 보일 값은 ``3건`` 꼴이다. 내용이 있는 항목이 없으면 ``(None, None)``.
    """
    entries = value_at(source, SITE_EXTRA_PATH)
    if not isinstance(entries, list):
        return None, None

    normalized: list[dict[str, str]] = []
    for entry in entries:
        if isinstance(entry, dict):
            text = str(entry.get("text") or "").strip()
            color = str(entry.get("color") or "").strip()
        else:  # 글자만 있는 항목도 저장돼 있다.
            text = str(entry or "").strip()
            color = ""
        if text:
            normalized.append({"text": text, "color": color})

    if not normalized:
        return None, None
    key = json.dumps(normalized, sort_keys=True, ensure_ascii=False)
    return key, f"{len(normalized)}{SITE_EXTRA_UNIT}"


def _diff_site_extra(old_sd: Any, new_sd: Any) -> Iterable[dict[str, Any]]:
    """현장 특이사항 변경 1건을 낸다(변화가 없으면 아무것도 내지 않는다).

    :param old_sd: 이전 ``structured_data``.
    :param new_sd: 이후 ``structured_data``.
    :yield: 변경 dict(최대 1건).
    """
    old_key, old_display = _site_extra_summary(old_sd)
    new_key, new_display = _site_extra_summary(new_sd)
    if old_key == new_key:
        return
    if new_display is not None and new_display == old_display:
        new_display = f"{new_display}{CONTENT_MODIFIED_MARK}"
    yield change_line(SITE_EXTRA_PATH, old_display, new_display)


def _diff_item_pair(
    index: int,
    old_item: dict[str, Any],
    new_item: dict[str, Any],
) -> Iterable[dict[str, Any]]:
    """짝지어진 품목 1쌍의 필드 변경을 낸다.

    :param index: 표시·경로에 쓸 **새 문서 기준** 위치(사람이 보는 "N번 품목").
    :param old_item: 이전 품목 dict.
    :param new_item: 이후 품목 dict.
    :yield: 변경 dict.
    """
    name = _item_name(new_item) or _item_name(old_item)
    for field in ITEM_FIELDS:
        path = f"items.{index}.{field}"
        numeric = is_numeric_path(path)
        before = normalize_value(old_item.get(field), numeric=numeric)
        after = normalize_value(new_item.get(field), numeric=numeric)
        if before == after:
            continue
        if is_unset(before, numeric=numeric) and is_unset(after, numeric=numeric):
            continue  # 정하지 않은 값과 기본값(0 · False · 빈 목록)은 같게 본다.
        yield change_line(path, before, after, item=name, uid=item_uid_of(new_item))
    old_key, old_display = _spec_rows_summary(old_item)
    new_key, new_display = _spec_rows_summary(new_item)
    if old_key != new_key:
        yield change_line(f"items.{index}.spec_rows", old_display, new_display,
                      item=name, uid=item_uid_of(new_item))


def _diff_items_by_uid(
    old_items: list[dict[str, Any]],
    new_items: list[dict[str, Any]],
) -> Iterable[dict[str, Any]]:
    """품목 번호(uid)로 짝지어 바뀐 품목을 찾는다.

    자리로 짝짓지 않으므로 중간에 끼워 넣거나 차례를 바꿔도 여러 품목이 바뀐 것으로 번지지 않는다. **차례만 바뀐
    품목은 기록하지 않는다**.

    :param old_items: 이전 품목 목록(모두 uid 가 있다).
    :param new_items: 새 품목 목록(모두 uid 가 있다).
    :yield: 변경 dict.
    """
    old_by_uid = {item_uid_of(item): item for item in old_items}
    new_uids = {item_uid_of(item) for item in new_items}

    for index, new_item in enumerate(new_items):
        uid = item_uid_of(new_item)
        old_item = old_by_uid.get(uid)
        if old_item is None:
            yield change_line(f"items.{index}", None, _item_name(new_item) or "(이름 없음)",
                          op="add", uid=uid)
            continue
        yield from _diff_item_pair(index, old_item, new_item)

    for index, old_item in enumerate(old_items):
        uid = item_uid_of(old_item)
        if uid not in new_uids:
            yield change_line(f"items.{index}", _item_name(old_item) or "(이름 없음)", None,
                          op="remove", uid=uid)


def _diff_items(old_sd: Any, new_sd: Any) -> Iterable[dict[str, Any]]:
    """바뀐 품목을 찾는다. 품목 번호(uid)로 짝짓고, 없으면 자리로 짝짓는다.

    uid 가 없는 품목이 하나라도 있으면(uid 가 생기기 전에 저장한 주문) 자리로 짝짓는다. 이때 중간에 끼워 넣은 것은
    여러 품목이 함께 바뀐 것으로 나오므로, 읽는 사람이 알아보게 저장할 때의 품목 이름(``item``)을 함께 남긴다.

    :param old_sd: 이전 ``structured_data``.
    :param new_sd: 새 ``structured_data``.
    :yield: 변경 dict.
    """
    old_items = _items_of(old_sd)
    new_items = _items_of(new_sd)

    if _all_have_uid(old_items) and _all_have_uid(new_items):
        yield from _diff_items_by_uid(old_items, new_items)
        return

    common = min(len(old_items), len(new_items))
    for index in range(common):
        yield from _diff_item_pair(index, old_items[index], new_items[index])

    for index in range(common, len(new_items)):
        yield change_line(f"items.{index}", None, _item_name(new_items[index]) or "(이름 없음)", op="add")
    for index in range(common, len(old_items)):
        yield change_line(f"items.{index}", _item_name(old_items[index]) or "(이름 없음)", None, op="remove")


#: 제품마다 정한 시공자가 바뀐 자리의 끝 이름(``items.<n>.workers``). 값은 품목 안이 아니라
#: ``shipment.item_workers`` 에 품목 번호로 들어 있어 :data:`ITEM_FIELDS` 로는 읽지 못한다.
ITEM_WORKERS_FIELD = "workers"


def _is_split_doc(doc: dict[str, Any]) -> bool:
    """품목마다 시공자를 나눈 주문인가(``shipment.item_workers`` 가 비지 않은 사전)."""
    shipment = doc.get("shipment") if isinstance(doc.get("shipment"), dict) else {}
    mapping = shipment.get("item_workers")
    return isinstance(mapping, dict) and bool(mapping)


def _item_workers_of(doc: dict[str, Any], item: dict[str, Any]) -> list[Any]:
    """품목 하나의 시공자 목록. 제품마다 나눠 정한 주문이면 그 품목 칸(없으면 빈 목록), 아니면 주문의 목록이다.

    읽는 규칙은 ``foms.services.shipment.item_workers`` 와 같다. 저장할 때마다 일찍 불리는 가벼운 모듈이라 무거운
    출고 쪽을 부르지 않고 여기서 읽는다. 어제 시공한 품목 표시는 기록할 것이 아니라 읽지 않는다.
    """
    shipment = doc.get("shipment") if isinstance(doc.get("shipment"), dict) else {}
    if _is_split_doc(doc):
        names = shipment["item_workers"].get(item_uid_of(item))
    else:
        names = shipment.get("construction_workers")
    return names if isinstance(names, list) else []


def _diff_item_workers(old_sd: Any, new_sd: Any) -> Iterable[dict[str, Any]]:
    """품목 시공자 변경(``items.<n>.workers``)을 낸다 — 어느 한쪽이라도 품목마다 나눈 주문일 때만.

    나누지 않은 주문끼리의 시공자 변경은 ``shipment.construction_workers``(시공 인원) 한 줄이 이미 남긴다. 합친 목록이 바뀌면
    그 줄도 같이 남는다. 취소 품목은 보지 않는다(품목 취소 기록이 따로 있다).

    :param old_sd: 이전 ``structured_data``.
    :param new_sd: 이후 ``structured_data``.
    :yield: 변경 dict(품목 이름 · uid 를 같이 싣는다 — 품목 칸 꼴).
    """
    if not (_is_split_doc(old_sd) or _is_split_doc(new_sd)):
        return
    for index, item in enumerate(_items_of(new_sd)):
        if not item or isinstance(item.get("cancel"), dict):
            continue
        before = normalize_value(_item_workers_of(old_sd, item), numeric=False)
        after = normalize_value(_item_workers_of(new_sd, item), numeric=False)
        if before != after:
            yield change_line(f"items.{index}.{ITEM_WORKERS_FIELD}", before, after,
                          item=_item_name(item), uid=item_uid_of(item))


#: 제품마다 정한 상차지가 바뀐 자리의 끝 이름(``items.<n>.load``). 값은 ``shipment.item_load`` 에 있다.
ITEM_LOAD_FIELD = "load"


def _diff_item_load(old_sd: Any, new_sd: Any) -> Iterable[dict[str, Any]]:
    """품목 상차지 변경(``items.<n>.load``)을 낸다 — 풀어낸 값(만든 공장 기본값 포함)이 앞뒤로 다른 품목만.

    ``shipment.item_load`` 는 만든 공장과 다를 때만 적으므로 칸만 견주면 "2공장 → (없음)" 처럼 읽힌다 — 풀어낸 값끼리 견준다.
    품목 짝은 품목 변경(:func:`_diff_items`)과 같게 맞춘다 — 양쪽 품목이 모두 uid 를 가지면 uid 로(주문 폼에서 품목을 중간에 끼워도
    하지 않은 상차지 변경이 찍히지 않는다), 하나라도 없으면 자리로(uid 를 새로 달아도 같은 품목). 두 문서에 칸이 없으면 가벼운
    모듈 규칙대로 아무것도 안 부른다.

    :param old_sd: 이전 ``structured_data``.
    :param new_sd: 이후 ``structured_data``.
    :yield: 변경 dict(품목 이름 · uid 를 같이 싣는다).
    """
    def _has(doc: Any) -> bool:
        shipment = doc.get("shipment") if isinstance(doc, dict) and isinstance(doc.get("shipment"), dict) else {}
        return bool(shipment.get("item_load"))

    if not (_has(old_sd) or _has(new_sd)):
        return
    before_map, after_map = loads_by_position(old_sd), loads_by_position(new_sd)
    old_items, items = _items_of(old_sd), _items_of(new_sd)
    if _all_have_uid(old_items) and _all_have_uid(items):
        old_by_uid = {item_uid_of(it): before_map[i] for i, it in enumerate(old_items) if i in before_map}
        before_of = {i: old_by_uid.get(item_uid_of(it)) for i, it in enumerate(items)}
    else:
        before_of = {i: before_map.get(i) for i in range(len(items))}
    for index in sorted(after_map):
        before, after = before_of.get(index), after_map[index]
        if before is None or before == after or index >= len(items):
            continue
        item = items[index]
        yield change_line(f"items.{index}.{ITEM_LOAD_FIELD}", load_label(before), load_label(after),
                      item=_item_name(item), uid=item_uid_of(item))


def _all_have_uid(items: list[dict[str, Any]]) -> bool:
    """목록의 모든 품목이 uid 를 갖고 있는지(빈 목록은 참).

    :param items: 품목 목록.
    :return: 전부 uid 를 가지면 ``True``.
    """
    return all(item_uid_of(item) for item in items)


def diff_structured(
    old_sd: Any,
    new_sd: Any,
    *,
    max_changes: int = MAX_CHANGES,
) -> DiffResult:
    """저장 앞뒤의 ``structured_data`` 를 견줘 기록할 변경만 뽑는다.

    정해 둔 칸만 읽으므로 문서가 커도 느려지지 않는다. 늘 같은 차례로 돌려준다(:data:`SCALAR_PATHS` 차례, 그다음
    품목).

    :param old_sd: 저장하기 전 문서(dict 가 아니면 빈 문서로 본다).
    :param new_sd: 저장한 뒤 문서.
    :param max_changes: 변경 수의 상한. 넘친 것은 개수로 남긴다.
    :return: :class:`DiffResult`.
    """
    old_doc = old_sd if isinstance(old_sd, dict) else {}
    new_doc = new_sd if isinstance(new_sd, dict) else {}

    collected: list[dict[str, Any]] = []
    for path in SCALAR_PATHS:
        numeric = is_numeric_path(path)
        before = normalize_value(value_at(old_doc, path), numeric=numeric)
        after = normalize_value(value_at(new_doc, path), numeric=numeric)
        if before == after:
            continue
        if is_unset(before, numeric=numeric) and is_unset(after, numeric=numeric):
            continue  # 정하지 않은 값과 기본값(0 · False · 빈 목록)은 같게 본다.
        collected.append(change_line(path, before, after))

    collected.extend(_diff_site_extra(old_doc, new_doc))
    collected.extend(_diff_items(old_doc, new_doc))
    collected.extend(_diff_item_workers(old_doc, new_doc))
    collected.extend(_diff_item_load(old_doc, new_doc))

    total = len(collected)
    if max_changes >= 0 and total > max_changes:
        return DiffResult(collected[:max_changes], total, total - max_changes)
    return DiffResult(collected, total, 0)
