"""제품별 시공자 — 품목마다 시공자 이름을 읽고 · 맞추고 · 주문 단위 쓰기를 품목 칸에 옮긴다.

설계서 ``docs/specs/2026-12-04-per-item-installer_SPEC.md`` §5 · §6(사장님 답은 §2 · §2.3, 글자 그대로가 규칙의 전부).

저장 모양(§5.2 안 A) — ``structured_data.shipment.item_workers = {"<품목 uid>": ["이름", …]}``. 품목마다 사람이 갈린 주문에만
있다. ``shipment.construction_workers`` 는 살아 있는 품목 목록을 품목 차례로 합친 것으로 서버가 늘 다시 만든다(SQL 로 이름을
찾는 '내 주문' · 시공 탭 사람 칸 · 달력 추리기가 글자 그대로 따라온다).

읽기 규칙(§5.2):

1. ``item_workers`` 에 그 품목 uid 가 있으면 그 목록.
2. ``item_workers`` 는 있는데 그 품목이 없으면 빈 목록(§2.3-7 "비워 두기" — '시공자 없음'에 센다).
3. ``item_workers`` 가 없으면 주문 목록(답 7 "모든 품목에 같은 시공자로 보기"). 어제 넣은 품목 표시(``separate_items``)가 남은
   '같이 든 주문'(우리 이름 + 별도 이름)이면 표시한 품목 = 별도 이름만, 안 한 품목 = 우리 이름만(답 1 "옮겨 읽는다").
   그날 보이는 품목에 표시가 하나도 없으면 그날은 표시 없는 주문처럼 읽는다 — 어제 규칙("표시가 하나도 없으면 '품목 표시
   필요'")과 숫자가 같게 하려는 것이다(§9 ① "숫자가 하나도 안 바뀐다"). 저장할 때 옮겨 담는 :func:`fill_from_order` 는 날을
   모르므로 표시 그대로(표시 안 한 품목 = 우리 이름만) 담는다.

순수 함수만 둔다(쿼리 0 · 요청 문맥 없음). 설정 · 출고 화면 도우미 같은 무거운 모듈을 부르지 않는다 — AS 접수 · 품목 취소 ·
주문서 저장처럼 일찍 읽히는 길도 이 모듈을 부른다. 이름 견주기는 출고 화면 시공자 견주기
(``shipment_dashboard_helpers._normalize_worker_name`` — 앞뒤 공백 빼고 소문자)와 같은 규칙이다(:func:`norm_name`).
"""
from __future__ import annotations

import uuid
from typing import Any, Iterable, Optional

from foms.services.orders.drawing_confirm_partial import is_item_cancelled, item_ref
from foms.services.orders.structured_item_uid import ITEM_UID_KEY, item_uid_of

#: ``structured_data.shipment`` 안 품목 시공자 칸 이름.
ITEM_WORKERS_KEY = 'item_workers'
#: 주문 시공자 칸 이름(합친 목록).
ORDER_WORKERS_KEY = 'construction_workers'
#: 저장 API 오류 글(설계서 §5.2 · §5.3 글 그대로).
BOTH_KEYS_MESSAGE = '품목 시공자와 주문 시공자를 같이 보낼 수 없어요'
MIXED_ITEM_MESSAGE = '한 품목에 우리 시공자와 외주 · 협력사를 같이 넣을 수 없어요'
TOO_MANY_MESSAGE = '한 주문에 시공자는 {limit}명까지예요'


def norm_name(name: Any) -> str:
    """이름 견줄 열쇠 — 앞뒤 공백 빼고 소문자(출고 화면 시공자 견주기와 같은 규칙)."""
    return str(name or '').strip().lower()


def clean_names(raw: Any) -> list[str]:
    """이름 목록(읽기) — 앞뒤 공백 빼고 · 빈 값 버림 · 견줄 열쇠가 같은 이름은 처음 것만, 차례 유지. ``{name}`` 사전도 받는다."""
    names: list[str] = []
    seen: set[str] = set()
    for entry in raw if isinstance(raw, list) else []:
        text = str((entry.get('name') if isinstance(entry, dict) else entry) or '').strip()
        key = norm_name(text)
        if key and key not in seen:
            seen.add(key)
            names.append(text)
    return names


def union_names(lists: Iterable[list[str]]) -> list[str]:
    """여러 목록을 차례대로 합친다(견줄 열쇠가 같은 이름은 처음 것만)."""
    return clean_names([name for names in lists for name in names])


def _shipment(sd: Any) -> dict[str, Any]:
    """``structured_data.shipment``(사전이 아니면 빈 사전 — 읽기만)."""
    shipment = sd.get('shipment') if isinstance(sd, dict) else None
    return shipment if isinstance(shipment, dict) else {}


def stored_map(sd: Any) -> Optional[dict[str, Any]]:
    """저장된 품목 시공자 지도(``item_workers``) — 없거나 꼴이 틀리거나 비었으면 None."""
    raw = _shipment(sd).get(ITEM_WORKERS_KEY)
    return raw if isinstance(raw, dict) and raw else None


def is_split(sd: Any) -> bool:
    """품목마다 시공자를 나눈 주문인가(품목 칸이 있음)."""
    return stored_map(sd) is not None


def order_names(sd: Any) -> list[str]:
    """주문 시공자 칸(합친 목록)의 이름."""
    return clean_names(_shipment(sd).get(ORDER_WORKERS_KEY))


def _marked(sd: Any) -> set[str]:
    """어제 넣은 품목 표시(``separate_items`` — 품목 uid 목록, 읽기만)."""
    raw = _shipment(sd).get('separate_items')
    return {str(u) for u in raw if u} if isinstance(raw, list) else set()


def _is_sep(name: str, sep_map: Optional[dict[str, str]]) -> bool:
    """별도 시공 상자 이름인가."""
    return bool(sep_map) and norm_name(name) in sep_map


def _split_kinds(names: list[str], sep_map: Optional[dict[str, str]]) -> tuple[list[str], list[str]]:
    """(우리 이름, 별도 이름) — 별도 시공 상자에 없는 이름(직접 쓴 이름 포함)은 우리 이름이다."""
    return [n for n in names if not _is_sep(n, sep_map)], [n for n in names if _is_sep(n, sep_map)]


def day_item_names(sd: Any, items: Iterable[Any], sep_map: Optional[dict[str, str]]) -> list[list[str]]:
    """그날 품목마다 시공자 이름(사전 품목만, 들어온 차례) — 읽기 규칙 1 · 2 · 3(모듈 설명).

    Args:
        sd: 주문 ``structured_data``(읽기만).
        items: 그날 보이는 품목(``visible_items_for_dates`` 결과 — 취소 품목은 이미 빠짐).
        sep_map: 별도 시공 상자 지도(``separate_install.separate_map``). 표시 옮겨 읽기에만 쓴다.

    Returns:
        품목마다 이름 목록.
    """
    day_items = [it for it in items or [] if isinstance(it, dict)]
    mapping = stored_map(sd)
    if mapping is not None:
        out: list[list[str]] = []
        for it in day_items:
            uid = item_uid_of(it)
            out.append(clean_names(mapping.get(uid)) if uid is not None and uid in mapping else [])
        return out
    names = order_names(sd)
    ours, seps = _split_kinds(names, sep_map)
    marked = _marked(sd)
    if ours and seps and any(item_uid_of(it) in marked for it in day_items):
        return [list(seps) if item_uid_of(it) in marked else list(ours) for it in day_items]
    return [list(names) for _ in day_items]


def row_names(sd: Any, per_item: list[list[str]]) -> list[str]:
    """그날 줄의 이름 = 그날 품목 이름을 합친 것(§6.5 ``our_names`` · ``separate_names`` 의 바탕).

    나눈 주문은 품목 차례(첫 품목 이름이 앞 — 묶음 자리 §2.2), 나누지 않은 주문은 주문 목록 차례 그대로(지금 화면 차례 ·
    사람 색 번호가 안 바뀐다). 그날 품목이 하나도 없으면(품목 없는 주문) 주문 목록.
    """
    if not per_item:
        return order_names(sd)
    if is_split(sd):
        return union_names(per_item)
    present = {norm_name(n) for names in per_item for n in names}
    return [n for n in order_names(sd) if norm_name(n) in present]


def item_shares(units: list[float], per_item: list[list[str]],
                sep_map: Optional[dict[str, str]]) -> tuple[tuple[str, float], ...]:
    """그날 사람별 자수(§6.2 · 답 2 "똑같이 나누기") — 품목마다 (품목 자수 ÷ 그 품목 우리 이름 수)를 더한다.

    같은 사람 무리(우리 이름 집합)가 든 품목의 자수를 먼저 더한 뒤 나눈다 — 나누지 않은 주문은 지금 셈(줄 자수 ÷ 우리 이름 수)과
    같은 값이 나온다. 별도 이름 · 빈 품목은 아무에게도 안 간다.

    Args:
        units: 품목마다 자수(``per_item`` 과 같은 차례).
        per_item: :func:`day_item_names` 결과.
        sep_map: 별도 시공 상자 지도.

    Returns:
        ``((이름, 자수), …)`` — 이름이 처음 나온 차례.
    """
    groups: dict[frozenset[str], list[Any]] = {}
    for unit, names in zip(units, per_item):
        ours, _seps = _split_kinds(names, sep_map)
        if not ours:
            continue
        slot = groups.setdefault(frozenset(norm_name(n) for n in ours), [ours, 0.0])
        slot[1] += unit
    totals: dict[str, float] = {}
    shown: dict[str, str] = {}
    for key, (ours, total) in groups.items():
        share = total / len(key)
        for name in ours:
            shown.setdefault(norm_name(name), name)
            totals[norm_name(name)] = totals.get(norm_name(name), 0.0) + share
    return tuple((shown[k], totals[k]) for k in shown)


def _live(sd: dict[str, Any]) -> list[tuple[int, dict[str, Any]]]:
    """살아 있는(취소 안 된) 사전 품목 ``(자리, 품목)`` — 원본 참조(uid 를 달 수 있다)."""
    items = sd.get('items') if isinstance(sd.get('items'), list) else []
    return [(i, it) for i, it in enumerate(items) if isinstance(it, dict) and not is_item_cancelled(it)]


def _uid_or_mint(item: dict[str, Any]) -> str:
    """품목 uid — 없으면 새로 단다(제자리 — '시공 끝' · 별도 표시와 같은 방식, 부르는 쪽이 사본을 넘긴다)."""
    uid = item_uid_of(item)
    if uid is None:
        uid = str(uuid.uuid4())
        item[ITEM_UID_KEY] = uid
    return uid


def ref_aliases(items: Any) -> dict[str, str]:
    """``{'idx:<자리>': uid}`` — 이미 uid 가 붙은 품목을 옛 자리 참조로 부르는 이름표.

    화면은 uid 없던 시절의 ``idx:<자리>`` 참조를 들고 있을 수 있다(같은 주문의 다른 칸 저장이 uid 를 새로 달아도 화면은 응답이 올
    때까지 모른다). 참조를 쓰는 저장(시공자 · 상차지)은 받은 참조를 ``aliases.get(참조, 참조)`` 로 풀어서 같은 품목으로 받아들인다 —
    버리면 성공 응답인데 저장이 안 된 것처럼 보이거나 422 가 난다. uid 가 없는 품목은 ``idx:`` 참조가 그대로 맞으니 넣지 않는다.
    """
    out: dict[str, str] = {}
    for index, item in enumerate(items if isinstance(items, list) else []):
        uid = item_uid_of(item) if isinstance(item, dict) else None
        if uid is not None:
            out[f'idx:{index}'] = uid
    return out


def has_empty_item(sd: Any) -> bool:
    """나눈 주문에 시공자가 빈 살아 있는 품목이 있나 — 생산 외주 판정 한 줄(§6.4 "빈 품목이 있으면 외주 아님")."""
    mapping = stored_map(sd)
    if mapping is None:
        return False
    for _i, it in _live(sd):
        uid = item_uid_of(it)
        if not clean_names(mapping.get(uid) if uid is not None else None):
            return True
    return False


def mixed_lists(requested: dict[str, list[str]], sep_map: Optional[dict[str, str]]) -> bool:
    """한 품목 목록에 우리 이름과 별도 시공 상자 이름이 같이 들었나(§2.3-8 "못 넣게 하기" — 저장 API 안전장치)."""
    for names in requested.values():
        ours, seps = _split_kinds(clean_names(names), sep_map)
        if ours and seps:
            return True
    return False


def fill_from_order(sd: dict[str, Any], sep_map: Optional[dict[str, str]]) -> dict[str, list[str]]:
    """나누지 않은 주문을 처음 나눌 때 바탕 지도 — 살아 있는 품목마다 읽기 규칙 3(표시 옮겨 담기, 날 없이).

    표시가 살아 있는 품목에 하나도 없거나 주문 목록에 별도 이름이 없으면 표시는 효력이 없으니 버린다. 표시가 없는 옛 '같이 든
    주문'의 품목은 섞인 그대로 옮긴다(§5.2 — 누가 어느 품목인지 모르는 옛 정보를 서버가 지우지 않는다).
    """
    names = order_names(sd)
    ours, seps = _split_kinds(names, sep_map)
    live = _live(sd)
    marked = _marked(sd)
    use_marks = bool(ours and seps and any(item_uid_of(it) in marked for _i, it in live))
    out: dict[str, list[str]] = {}
    for _i, it in live:
        uid = _uid_or_mint(it)
        out[uid] = list(seps if uid in marked else ours) if use_marks else list(names)
    return out


def normalize_item_workers(sd: dict[str, Any]) -> None:
    """품목 칸 정규화(제자리) — 쓰는 길마다 저장 직전에 한 번(§5.2).

    취소 · 지운 품목은 지도에서 빼고, 지도에 없는 살아 있는 품목은 빈 목록으로 적고(읽는 값 = 저장 값), 살아 있는 품목이 모두
    같은 사람이면 지도를 지우고 주문 목록을 그 목록으로 둔다. 남으면 주문 목록을 품목 차례로 합친 목록으로 다시 만든다.
    품목 칸이 없는 주문은 아무것도 안 한다. 합친 목록의 10명 검사는 저장 API 몫이다(여기서 자르지 않는다).
    """
    shipment = sd.get('shipment') if isinstance(sd, dict) else None
    if not isinstance(shipment, dict) or ITEM_WORKERS_KEY not in shipment:
        return
    raw = shipment.get(ITEM_WORKERS_KEY)
    if not isinstance(raw, dict) or not raw:
        shipment.pop(ITEM_WORKERS_KEY, None)
        return
    fresh: dict[str, list[str]] = {}
    for _i, it in _live(sd):
        uid = _uid_or_mint(it)
        fresh[uid] = clean_names(raw.get(uid))
    if not fresh:  # 살아 있는 품목이 없다 — 나눌 것이 없으니 지도만 지운다(주문 목록은 그대로).
        shipment.pop(ITEM_WORKERS_KEY, None)
        return
    lists = list(fresh.values())
    if len({frozenset(norm_name(n) for n in names) for names in lists}) == 1:
        shipment.pop(ITEM_WORKERS_KEY, None)
        shipment[ORDER_WORKERS_KEY] = list(lists[0])
        return
    shipment[ITEM_WORKERS_KEY] = fresh
    shipment[ORDER_WORKERS_KEY] = union_names(lists)


def set_item_workers(sd: dict[str, Any], requested: dict[str, list[str]],
                     sep_map: Optional[dict[str, str]]) -> bool:
    """저장 API ``item_workers`` 를 사본에 적용한다(제자리) — 받은 품목만 바뀌고 나머지는 그대로(§5.3).

    참조 = 품목 uid 또는 ``idx:<자리>``(uid 없는 옛 품목 — 그 품목에 uid 를 새로 단다). 이미 uid 가 붙은 품목을 가리키는
    ``idx:<자리>`` 도 그 품목으로 받는다(:func:`ref_aliases` — 상차지 저장이 먼저 uid 를 달았을 때). 모르는 참조 · 취소 품목은 버린다
    (저장 API 의 지금 철학). 나누지 않은 주문을 처음 나누면 요청에 없는 품목은 :func:`fill_from_order` 로 채우고 품목 표시
    (``separate_items``)는 지운다 — 보이던 그대로 저장되고 옛 칸은 할 일을 마친다. 끝에 :func:`normalize_item_workers`.

    Args:
        sd: deepcopy 한 ``structured_data``.
        requested: ``{참조: 정규화한 이름 목록}``(저장 API 가 이름마다 ``writer._normalize_workers`` 를 거친 것).
        sep_map: 별도 시공 상자 지도(표시 옮겨 담기).

    Returns:
        하나라도 적용했으면 True(받은 참조가 모두 버려지면 False — 아무것도 안 바꾼다).
    """
    items = sd.get('items') if isinstance(sd.get('items'), list) else []
    by_ref = {item_ref(items, i): it for i, it in _live(sd)}
    aliases = ref_aliases(items)
    resolved: dict[str, list[str]] = {}
    for ref, names in requested.items():
        item = by_ref.get(aliases.get(ref, ref))
        if item is not None:
            resolved[_uid_or_mint(item)] = list(names)
    if not resolved:
        return False
    shipment = sd.setdefault('shipment', {})
    current = stored_map(sd)
    base = {uid: list(names) for uid, names in current.items()} if current is not None else fill_from_order(sd, sep_map)
    base.update(resolved)
    shipment[ITEM_WORKERS_KEY] = base
    shipment.pop('separate_items', None)
    normalize_item_workers(sd)
    return True


def apply_order_workers(sd: dict[str, Any], names: list[str], sep_map: Optional[dict[str, str]]) -> bool:
    """주문 단위로 들어온 시공자 목록을 나눈 주문의 품목 칸에 옮긴다(제자리) — 안전 규칙(§5.4).

    합친 목록과 같으면(견줄 열쇠 집합) 아무것도 안 바꾼다(폰 [출고 정보 수정]은 잠긴 칸을 늘 다시 보낸다). 다르면 뺀 이름은 모든
    품목에서 빼고(빈 품목은 비워 둔다), 넣은 이름은 첫 품목에 넣는다 — 별도 이름을 넣으면 첫 품목의 우리 시공자가 빠지고, 우리
    시공자를 넣으면 첫 품목의 별도 이름이 빠진다(§2.3-8 · 승인 때 답 "외주 이름이 빠지기" — 나중에 넣은 쪽이 남는다).

    Args:
        sd: deepcopy 한 ``structured_data``.
        names: 정규화한 새 주문 목록.
        sep_map: 별도 시공 상자 지도(없으면 모두 우리 이름으로 본다).

    Returns:
        나눈 주문이라 여기서 처리했으면 True. 나누지 않은 주문(또는 살아 있는 품목 없음)이면 False — 부르는 쪽이 지금처럼
        주문 목록을 쓴다.
    """
    mapping = stored_map(sd)
    live = _live(sd)
    if mapping is None or not live:
        if mapping is not None:
            sd['shipment'].pop(ITEM_WORKERS_KEY, None)
        return False
    new = clean_names(names)
    old_keys = {norm_name(n) for n in order_names(sd)}
    if old_keys == {norm_name(n) for n in new}:
        return True
    removed = old_keys - {norm_name(n) for n in new}
    added = [n for n in new if norm_name(n) not in old_keys]
    fresh: dict[str, list[str]] = {}
    for _i, it in live:
        uid = _uid_or_mint(it)
        fresh[uid] = [n for n in clean_names(mapping.get(uid)) if norm_name(n) not in removed]
    first = fresh[item_uid_of(live[0][1]) or '']
    for name in added:
        keep_sep = _is_sep(name, sep_map)
        first[:] = [n for n in first if _is_sep(n, sep_map) == keep_sep] + [name]
    sd['shipment'][ITEM_WORKERS_KEY] = fresh
    normalize_item_workers(sd)
    return True


def item_workers_view(sd: Any, sep_map: Optional[dict[str, str]]) -> dict[str, list[str]]:
    """저장 API 응답 — 살아 있는 품목 전부 ``{참조: [이름]}``(참조 = uid 또는 ``idx:<자리>``, 읽기 규칙 그대로)."""
    data = sd if isinstance(sd, dict) else {}
    items = data.get('items') if isinstance(data.get('items'), list) else []
    live = _live(data)
    per_item = day_item_names(data, [it for _i, it in live], sep_map)
    return {item_ref(items, i): names for (i, _it), names in zip(live, per_item)}


#: 별도 시공 상자의 '외주 시공' 종류 열쇠(``erp_shipment_settings.SEPARATE_KIND_OUTSOURCE`` 와 같은 글 — 이 모듈은 설정 모듈을 끌어오지 않는다).
_OUTSOURCE = 'outsource'


def is_outsource_name(name: Any, sep_map: Optional[dict[str, str]]) -> bool:
    """별도 시공 상자에서 '외주 시공'으로 적힌 이름인가."""
    return bool(sep_map) and sep_map.get(norm_name(name)) == _OUTSOURCE


def split_outsource(names: Iterable[Any], sep_map: Optional[dict[str, str]]) -> tuple[list[str], list[str]]:
    """이름 목록을 ``(우리 · 협력사 이름, 외주 이름)`` 으로 — 카드 시공자 줄이 외주를 끝에 따로 적는다(사장님 2026-12-11 '따로 표시')."""
    names = clean_names(list(names or []))
    return [n for n in names if not is_outsource_name(n, sep_map)], [n for n in names if is_outsource_name(n, sep_map)]


def outsource_refs(sd: Any, sep_map: Optional[dict[str, str]]) -> frozenset[str]:
    """살아 있는 품목 가운데 시공자가 모두 '외주 시공' 이름인 품목의 참조(uid 또는 ``idx:<자리>``).

    외주 품목은 우리 공장에서 만들지 않는다(별도 시공 설계서 §2.1 답 "협력사 것만 만듭니다") — 상차 · 패킹에서 빼고 화면에 '외주'로
    따로 적는다(사장님 2026-12-11 '따로 표시'). 이름이 빈 품목 · 우리 이름이 섞인 품목은 넣지 않는다.
    """
    if not sep_map:
        return frozenset()
    view = item_workers_view(sd, sep_map)
    return frozenset(ref for ref, names in view.items() if names and all(is_outsource_name(n, sep_map) for n in names))


def minted_refs(old_sd: Any, new_sd: Any) -> dict[str, str]:
    """저장하며 uid 를 새로 단 품목의 참조 바뀜 ``{'idx:<자리>': uid}`` — 저장 API 응답(화면이 같은 주문 칸의 참조를 고친다).

    uid 가 없던 옛 품목은 ``idx:<자리>`` 로 가리키는데, 품목 칸을 쓰면 살아 있는 품목 모두에 uid 가 붙어(:func:`_uid_or_mint`)
    그 뒤로 ``idx:`` 참조는 버려진다(``item_ref`` 규칙). 화면이 열린 채로 다음 품목을 고를 수 있게 바뀐 참조를 알려 준다.
    """
    def _items(sd: Any) -> list[Any]:
        raw = sd.get('items') if isinstance(sd, dict) else None
        return raw if isinstance(raw, list) else []

    before, after = _items(old_sd), _items(new_sd)
    out: dict[str, str] = {}
    for index, item in enumerate(after[:len(before)]):
        uid = item_uid_of(item)
        if uid is not None and isinstance(before[index], dict) and item_uid_of(before[index]) is None:
            out[f'idx:{index}'] = uid
    return out


def pop_item_workers(shipment: Any) -> Optional[dict[str, Any]]:
    """품목 칸을 떼어 낸다(AS 접수가 시공자 칸을 비울 때) — 뗀 값(없으면 None)."""
    if not isinstance(shipment, dict):
        return None
    raw = shipment.pop(ITEM_WORKERS_KEY, None)
    return raw if isinstance(raw, dict) and raw else None


__all__ = [
    'BOTH_KEYS_MESSAGE', 'ITEM_WORKERS_KEY', 'MIXED_ITEM_MESSAGE', 'ORDER_WORKERS_KEY', 'TOO_MANY_MESSAGE',
    'apply_order_workers', 'clean_names', 'day_item_names', 'fill_from_order', 'has_empty_item', 'is_split',
    'is_outsource_name', 'item_shares', 'item_workers_view', 'minted_refs', 'mixed_lists', 'norm_name', 'normalize_item_workers', 'order_names', 'outsource_refs',
    'pop_item_workers', 'ref_aliases', 'row_names', 'set_item_workers', 'split_outsource', 'stored_map', 'union_names',
]
