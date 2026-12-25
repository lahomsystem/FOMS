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
    """현장 특이사항(``shipment.site_extra``)을 **비교키와 표시값으로 나눠** 요약한다.

    저장 형식은 ``{text, color}`` **최대 20개 · text 500자** 리스트다(``shipment/writer.py``
    의 exact schema). 이 값을 :data:`SCALAR_PATHS` 에 그냥 넣으면 직렬화 JSON 이
    :func:`_clip` 의 120자 상한에서 잘리고, 앞 120자가 같으면 **``before`` 와 ``after`` 가
    똑같아 보이는 행**이 남는다 — 원장이 "바뀌었다"면서 무엇이 바뀌었는지는커녕 바뀐 것처럼
    보이지도 않게 된다. ``spec_rows``(:func:`_spec_rows_summary`) 가 먼저 쓴 해법을 따른다.

    **비교키는 내용 전체, 표시값은 건수**로 나눈 이유:

    * 건수로 비교하면 "3건 중 한 줄의 문구만 고친" 변경을 통째로 놓친다. 특이사항은 건수보다
      **문구**가 분쟁 대상이라(``엘리베이터 없음`` 한 줄이 사라지면 시공이 멈춘다) 놓치면 안 된다.
    * 그렇다고 내용을 표시값으로 실을 수는 없다 — 500자 × 20개는 어차피 절단된다. 원장은
      "몇 건에서 몇 건으로, 내용이 바뀌었다"까지만 말하고 본문은 주문 화면이 갖는다.

    비교는 **순서에 민감**하다(화면 표시 순서가 곧 사용자가 정한 우선순위다). 빈 text 항목은
    양쪽 모두에서 걷어내므로 빈 칸 추가·삭제는 변경으로 남지 않는다.

    :param source: ``structured_data``.
    :return: ``(비교키, 표시값)`` — 표시값은 ``3건`` (라벨은 읽기 시점에 붙는다,
        :data:`SITE_EXTRA_UNIT` 참조). 내용 있는 항목이 하나도 없으면 ``(None, None)``.
    """
    entries = value_at(source, SITE_EXTRA_PATH)
    if not isinstance(entries, list):
        return None, None

    normalized: list[dict[str, str]] = []
    for entry in entries:
        if isinstance(entry, dict):
            text = str(entry.get("text") or "").strip()
            color = str(entry.get("color") or "").strip()
        else:  # 폼 왕복 호환: 순수 문자열 항목도 저장돼 있다(shipment_reference.py:206).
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
            continue  # 미지정 ↔ 기본값(0·False·빈 목록)은 변경이 아니다.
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
    """uid 로 짝지어 품목 변경을 낸다 (ORDER-ITEM-UID).

    위치가 아니라 identity 로 맞추므로 중간 삽입·순서 변경이 "여러 품목 변경"으로 번지지 않는다.
    **순서만 바뀐 품목은 기록하지 않는다** — 값이 그대로면 변경이 아니다(사용자 결정).

    :param old_items: 이전 품목 목록(전부 uid 보유).
    :param new_items: 이후 품목 목록(전부 uid 보유).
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
    """품목 배열 변경을 훑는다(uid 우선, 없으면 위치 인덱스).

    양쪽 품목이 모두 uid 를 갖고 있으면 identity 로 짝짓는다(ORDER-ITEM-UID). 하나라도 없으면
    — uid 도입 이전에 저장된 문서다 — 예전처럼 위치로 짝짓는다. 이 폴백에서는 중간 삽입이
    "여러 품목이 동시에 바뀐 것"으로 읽히며(NetSuite 서브리스트 사각지대와 같은 계열),
    읽는 사람이 판별할 수 있도록 각 변경에 저장 시점 품목명(``item``)을 함께 남긴다.

    :param old_sd: 이전 ``structured_data``.
    :param new_sd: 이후 ``structured_data``.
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


#: 품목 시공자 원장 경로 꼬리(``items.<n>.workers`` — 제품별 시공자, 감사용).
#: 값은 품목 안이 아니라 품목 밖 서버 소유 칸(``shipment.item_workers`` — 품목 uid 열쇠)에 있어 :data:`ITEM_FIELDS` 로는 못 읽는다.
ITEM_WORKERS_FIELD = "workers"


def _is_split_doc(doc: dict[str, Any]) -> bool:
    """품목마다 시공자를 나눈 주문인가(``shipment.item_workers`` 가 비지 않은 사전)."""
    shipment = doc.get("shipment") if isinstance(doc.get("shipment"), dict) else {}
    mapping = shipment.get("item_workers")
    return isinstance(mapping, dict) and bool(mapping)


def _item_workers_of(doc: dict[str, Any], item: dict[str, Any]) -> list[Any]:
    """품목 하나의 시공자 목록 — 나눈 주문이면 그 품목 칸(없으면 빈 목록), 아니면 주문 목록(모든 품목에 같은 시공자).

    읽기 규칙 정본은 ``foms.services.shipment.item_workers`` 다. 이 모듈은 저장 길마다 일찍 읽히는 가벼운 모듈이라 무거운
    출고 패키지를 부르지 않고 같은 두 갈래(1 · 2 / 3)를 여기서 읽는다(어제 품목 표시는 감사 대상이 아니라 옮겨 읽지 않는다).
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


#: 상차지 원장 경로 꼬리(``items.<n>.load`` — 제품별 상차지). 값은 품목 밖 서버 소유 칸(``shipment.item_load``)에 있다.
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
    """저장 전후 ``structured_data`` 에서 감사 대상 변경만 뽑는다.

    화이트리스트 경로만 읽으므로 비용은 ``O(경로 수 + 품목 수 × 필드 수)`` 이고, 문서 크기와
    무관하다. 반환 목록은 항상 결정적 순서다(스칼라 = :data:`SCALAR_PATHS` 순서, 그 뒤 품목).

    :param old_sd: 저장 전 ``structured_data``(dict 아니면 빈 문서로 본다).
    :param new_sd: 저장 후 ``structured_data``.
    :param max_changes: 목록 상한. 초과분은 개수로만 남는다(무성 절단 금지).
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
            continue  # 미지정 ↔ 기본값(0·False·빈 목록)은 변경이 아니다.
        collected.append(change_line(path, before, after))

    collected.extend(_diff_site_extra(old_doc, new_doc))
    collected.extend(_diff_items(old_doc, new_doc))
    collected.extend(_diff_item_workers(old_doc, new_doc))
    collected.extend(_diff_item_load(old_doc, new_doc))

    total = len(collected)
    if max_changes >= 0 and total > max_changes:
        return DiffResult(collected[:max_changes], total, total - max_changes)
    return DiffResult(collected, total, 0)
