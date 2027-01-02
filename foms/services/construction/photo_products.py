"""공동 시공한 집의 시공 사진을 제품 · 사람에 잇는다.

기사가 완료 준비 창에서 제품 칸에 올린 사진은 ``structured_data.construction.photo_items`` 에
``{첨부 번호: 제품 uid}`` 로 남는다. 여러 제품이 함께 나온 사진은 uid 대신 :data:`SHARED` 를 적는다.
제품을 고르지 않은 사진(예전 사진 · 사무실이 올린 사진)은 적지 않고, 올린 사람으로 묶는다.
"""
from __future__ import annotations

from typing import Any, Iterable, NamedTuple, Optional

from foms.services.orders.drawing_confirm_partial import active_items
from foms.services.orders.structured_item_uid import item_uid_of
from foms.services.shipment.item_workers import day_item_names, is_split, norm_name, union_names
from foms.services.shipment.main_installers import installer_products, main_names, main_view

__all__ = [
    "PHOTO_ITEMS_KEY",
    "SHARED",
    "Uploader",
    "forget_photo",
    "group_photos",
    "in_group_order",
    "photo_products",
    "remember_photo",
]

PHOTO_ITEMS_KEY = "photo_items"
#: 여러 제품이 함께 나온 사진.
SHARED = "shared"
_SHARED_NAME = "여러 제품이 함께 나온 사진"
_NO_WORKER = "시공자 미정"
_OFFICE = "사무실"


class Uploader(NamedTuple):
    """사진을 올린 사람."""

    name: str
    username: str
    is_installer: bool


def _construction(sd: Any) -> dict[str, Any]:
    block = sd.get("construction") if isinstance(sd, dict) else None
    return block if isinstance(block, dict) else {}


def _photo_items(sd: Any) -> dict[str, str]:
    saved = _construction(sd).get(PHOTO_ITEMS_KEY)
    return saved if isinstance(saved, dict) else {}


def _products(sd: Any) -> list[tuple[str, str, list[str]]]:
    """제품마다 (uid, 이름, 시공자). 제품마다 시공자를 나누지 않은 주문은 빈 목록."""
    view = main_view(sd)
    if not is_split(view):
        return []
    items = [item for item in active_items(view) if isinstance(item, dict)]
    rows = zip(items, day_item_names(view, items, None))
    return [(uid, str(item.get("product_name") or "").strip() or "이름 없는 제품", names)
            for item, names in rows if (uid := item_uid_of(item))]


def photo_products(sd: Any, user: Any) -> list[dict[str, Any]]:
    """완료 준비 창에서 사진을 올릴 제품 칸. 두 명 이상이 제품을 나눠 맡은 주문에만 있고, 내 제품이 맨 앞이다.

    Args:
        sd: 주문 ``structured_data``(읽기만).
        user: 창을 연 사람. 이름이나 아이디가 시공자 이름과 같은 제품이 내 제품이다.
    """
    products = _products(sd)
    if len(products) < 2 or len(union_names([names for _, _, names in products])) < 2:
        return []
    me = {norm_name(getattr(user, key, None)) for key in ("name", "username")} - {""}
    saved = _photo_items(sd)
    rows = [{
        "ref": uid, "name": name, "workers": names, "mine": bool(me & {norm_name(n) for n in names}),
        "photo_ids": [int(photo_id) for photo_id, ref in saved.items() if ref == uid],
    } for uid, name, names in products]
    return sorted(rows, key=lambda row: not row["mine"])


def remember_photo(construction: dict[str, Any], sd: Any, attachment_id: int, ref: Any) -> None:
    """사진을 어느 제품 칸에 올렸는지 적는다.

    창을 연 뒤 없어진 제품이면 적지 않는다. 사진까지 거절하면 기사가 현장에서 다시 올려야 한다.
    """
    if ref == SHARED or ref in {uid for uid, _, _ in _products(sd)}:
        construction[PHOTO_ITEMS_KEY] = {**_photo_items({"construction": construction}), str(attachment_id): ref}


def forget_photo(construction: dict[str, Any], attachment_id: int) -> None:
    """증빙에서 뺀 사진의 제품 기록을 지운다."""
    saved = _photo_items({"construction": construction})
    if str(attachment_id) in saved:
        construction[PHOTO_ITEMS_KEY] = {key: ref for key, ref in saved.items() if key != str(attachment_id)}


class _Groups:
    """묶음을 처음 쓰일 때 만든다. 시공자 묶음은 사진이 없어도 처음부터 있다.

    둘이 함께 맡은 제품은 두 이름을 같이 적은 묶음에 모은다. 함께 맡은 제품만 있는 사람은 혼자 묶음을 사진이 있을 때만 보인다.
    함께 맡은 사람 가운데 안 올린 사람이 있으면 올린 사진을 함께 묶음에 모으고(:meth:`join_partners`), 모두 올렸으면 사람마다 둔다.
    둘 가운데 한 사람이 제품을 고르지 않고 올린 사진이 있으면, 함께 맡은 제품의 사진일 수 있어 빈 묶음은 보이지 않는다.
    제품마다 시공자를 나누지 않은 집은 모두가 함께 맡은 것으로 본다.
    """

    def __init__(self, names: list[str], products: list[tuple[str, str, list[str]]]) -> None:
        if not any(owners for _, _, owners in products):
            products = [("", "", names)]
        self.rows: dict[str, dict[str, Any]] = {_owners_key([name]): self._worker([name]) for name in names}
        for _, product, owners in products:
            if owners:
                self.rows.setdefault(_owners_key(owners), self._worker(owners))["items"].append(product)
        self._loose: set[str] = set()
        together = {norm_name(name) for _, _, owners in products if len(owners) > 1 for name in owners}
        self._only_together = {_owners_key([name]) for name in names
                               if norm_name(name) in together and not self.rows[_owners_key([name])]["items"]}

    @staticmethod
    def _worker(owners: list[str]) -> dict[str, Any]:
        return {"kind": "worker", "name": " · ".join(owners), "people": owners, "items": [], "photo_ids": []}

    def put_loose(self, name: str, photo_id: int) -> bool:
        """제품을 모르는 사진을 그 시공자의 묶음에 넣는다. 시공자가 아니면 넣지 않고 False."""
        key = _owners_key([name])
        if key not in self.rows:
            return False
        self._loose.add(key)
        self.put(key, photo_id)
        return True

    def join_partners(self, photo_ids: list[int]) -> None:
        """함께 맡은 사람 가운데 안 올린 사람이 있으면, 올린 사람의 사진을 모두의 이름을 적은 묶음으로 옮긴다.

        함께 맡은 묶음이 하나뿐인 사람의 사진만 옮긴다. 혼자 맡은 제품이 있거나 함께 맡은 묶음이 둘이면 어느 쪽 사진인지 알 수 없다.

        Args:
            photo_ids: 그 집 사진 번호, 보일 차례대로.
        """
        teams = [row for row in self.rows.values() if len(row.get("people", [])) > 1]
        for team in teams:
            solo = {_owners_key([name]): name for name in team["people"]}
            movable = [key for key in solo if key in self._loose & self._only_together
                       and sum(solo[key] in other["people"] for other in teams) == 1]
            if not movable or solo.keys() <= self._loose:
                continue
            if not team["photo_ids"]:  # 제품 칸에 올린 사진이 섞이면 누가 올렸는지 한 줄로 적을 수 없다
                team["by"] = [solo[key] for key in movable]
            moved = {photo_id for key in movable for photo_id in self.rows[key]["photo_ids"]} | set(team["photo_ids"])
            team["photo_ids"] = [photo_id for photo_id in photo_ids if photo_id in moved]
            for key in movable:
                self.rows[key]["photo_ids"] = []

    def _hidden(self, key: str, row: dict[str, Any]) -> bool:
        if row["photo_ids"]:
            return False
        owners = row.get("people", [])
        return key in self._only_together or (len(owners) > 1 and any(_owners_key([name]) in self._loose for name in owners))

    def put(self, key: str, photo_id: int, kind: str = "", name: str = "", by: str = "") -> None:
        row = self.rows.setdefault(key, {"kind": kind, "name": name, "note": "", "photo_ids": [], "by": []})
        row["photo_ids"].append(photo_id)
        if by and by not in row.get("by", [by]):
            row["by"].append(by)

    def result(self) -> list[dict[str, Any]]:
        order = {"worker": 0, "other": 1, "shared": 2, "office": 3}
        rows = sorted((row for key, row in self.rows.items() if not self._hidden(key, row)),
                      key=lambda row: order[row["kind"]])
        for row in rows:
            by, items = row.pop("by", []), row.pop("items", [])
            row.setdefault("people", [])
            row["note"] = " · ".join(filter(None, [*items, " · ".join(by) + " 님이 올림" if by else ""]))
        return rows


def _owners_key(names: list[str]) -> str:
    """제품을 맡은 사람(들)의 묶음 이름. 적힌 차례가 달라도 같은 묶음이다."""
    return "w:" + "+".join(sorted(norm_name(name) for name in names))


def group_photos(sd: Any, photos: Iterable[tuple[int, Optional[int]]],
                 uploaders: dict[int, Uploader]) -> list[dict[str, Any]]:
    """공동 시공한 집의 시공 사진을 사람마다 묶는다. 혼자 시공한 집은 빈 목록.

    제품 칸에 올린 사진은 그 제품을 맡은 사람에게, 제품을 모르는 사진은 올린 사람에게 준다.
    함께 시공했는데 안 올린 사람이 있으면 올린 사진에 함께 시공한 사람의 이름을 모두 적는다(사장님 2027-01-02).

    Args:
        sd: 주문 ``structured_data``(읽기만).
        photos: ``(첨부 번호, 올린 사람 번호)`` — 보일 차례대로.
        uploaders: 올린 사람 번호마다 이름.

    Returns:
        ``[{"kind", "name", "people", "note", "photo_ids"}]``. people 은 시공자 묶음의 사람들(함께 맡았으면 여럿). kind 는 worker(시공자) · other(명단에 없는 시공팀 · 시공자를
        안 적은 제품) · shared(여러 제품이 함께 나온 사진) · office(시공팀이 아닌 사람).
    """
    people = [p["name"] for p in installer_products(sd) if p["name"]] or main_names(sd)
    if len(people) < 2:
        return []
    products = _products(sd)
    names_of = {uid: names for uid, _, names in products}
    saved = _photo_items(sd)
    groups = _Groups(people, products)
    photos = list(photos)
    for photo_id, user_id in photos:
        who = uploaders.get(user_id) if user_id else None
        ref = saved.get(str(photo_id), "")
        by = who.name if who else ""
        if ref == SHARED and products:
            groups.put("shared", photo_id, "shared", _SHARED_NAME, by)
        elif names_of.get(ref):
            groups.put(_owners_key(names_of[ref]), photo_id)
        elif ref in names_of:
            groups.put("none", photo_id, "other", _NO_WORKER)
        else:
            _put_by_uploader(groups, photo_id, who)
    groups.join_partners([photo_id for photo_id, _ in photos])
    return groups.result()


def _put_by_uploader(groups: _Groups, photo_id: int, who: Optional[Uploader]) -> None:
    if who and (groups.put_loose(who.name, photo_id) or groups.put_loose(who.username, photo_id)):
        return
    if who and who.is_installer:
        groups.put("o:" + norm_name(who.name), photo_id, "other", who.name)
    elif who:
        groups.put("office", photo_id, "office", _OFFICE, who.name)
    else:
        groups.put("unknown", photo_id, "other", "올린 사람 모름")


def in_group_order(rows: list[dict[str, Any]], groups: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """사진 줄을 묶음 차례로 다시 놓는다. 크게 보기 창이 이 차례로 넘어간다. 묶음에 없는 사진(AS 사진)은 뒤에 그대로 둔다."""
    place = {photo_id: at for at, photo_id in enumerate(photo_id for group in groups for photo_id in group["photo_ids"])}
    return sorted(rows, key=lambda row: place.get(row["id"], len(place)))
