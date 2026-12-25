"""같은 집의 다른 상품주문을 찾아 묶음에 붙인다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.naver.service.claim_state import cancel_locks_household_state, is_partial_canceled
from foms.areas.naver.service.household import is_place_pending
from foms.areas.naver.service.link_state import household_key
from foms.areas.naver.service.claim_plan import plan_claim_scope
from foms.areas.naver.service.household import links_of_group
from foms.areas.naver.service.link_summary import summarize_snapshot
from foms.areas.naver_desk.queries.links import _fetch_links
from foms.areas.naver_desk.schemas.labels import CONFIRMED_PLACE_VALUES
from foms.areas.naver_desk.service.group_queue import _group_queue
from foms.areas.naver_desk.service.members import _link_payment_amount
from foms.areas.naver_desk.service.order_facts import order_has_spec_rows
from models import ExternalOrderLink, Order


class _SiblingIndex:
    """같은 집의 상품주문을 한 번만 읽어 집마다 센 수와 상태를 담는다.

    집은 :func:`household_key` 로 가린다. 목록 · 탭 숫자 · 배지가 모두 이 값을 써서 수가 늘 같다.

    Attributes:
        counts: 집마다 상품주문 수.
        pending_counts: 집마다 발주확인이 남은 상품주문 수.
        blocking: 취소 · 반품이 걸린 집.
        canceled: 우리가 통째로 취소한 집.
        confirmed_claim_blocked: 발주확인이 끝난 상품주문이 취소 · 반품에 걸린 집.
        dispatched_all: 상품주문을 하나도 빠짐없이 발송처리한 집.
        order_id_by_key: 집마다 우리 주문 번호. 여럿이면 가장 작은 번호다.
        spec_filled: 주문에 규격이 적힌 집. :func:`_attach_household_orders` 가 채운다.
        orders_loaded: ``spec_filled`` 를 채웠는지. 거짓이면 규격이 없는 것이 아니라 모르는 것이다.
        axes_ready: ``dispatched_all`` 과 ``order_id_by_key`` 를 채웠는지. 거짓이면 모르는 것이다.
    """

    __slots__ = ("counts", "pending_counts", "blocking", "canceled",
                 "confirmed_claim_blocked", "dispatched_all", "order_id_by_key",
                 "spec_filled", "orders_loaded", "axes_ready")

    def __init__(self):
        self.counts: dict[Any, int] = {}
        self.pending_counts: dict[Any, int] = {}
        self.blocking: set = set()
        self.canceled: set = set()
        self.confirmed_claim_blocked: set = set()
        self.dispatched_all: set = set()
        self.order_id_by_key: dict[Any, int] = {}
        self.spec_filled: set = set()
        self.orders_loaded: bool = False
        self.axes_ready: bool = False


def _source_order_nos(links: list[Any]) -> set:
    """연결 줄에서 네이버 주문번호를 모은다. 앞뒤 공백을 떼고 빈 값은 뺀다."""
    order_nos = {(row.external_order_no or "").strip() for row in links}
    order_nos.discard("")
    return order_nos


def _sibling_rows(db, order_nos: set, *, display: bool,
                  loaded: Optional[list[Any]] = None) -> list[Any]:
    """주문번호가 같은 연결 줄을 모두 모은다. 이미 읽은 줄은 다시 읽지 않는다.

    처리 탭이 앞에서 읽은 줄이 대부분 그대로 쓰인다. 원본까지 두 번 읽으면 화면이 눈에 띄게 느려진다.

    Args:
        db: DB 세션.
        order_nos: 찾을 주문번호(:func:`_source_order_nos`).
        display: 목록에 보여 줄 값까지 읽는지(:func:`_fetch_links`).
        loaded: 같은 ``display`` 로 이미 읽어 둔 네이버 연결 줄. 판매처는 여기서 다시 거르지 않는다.

    Returns:
        연결 줄 목록. 차례는 정해져 있지 않다.
    """
    criteria = (ExternalOrderLink.channel == "NAVER",
                ExternalOrderLink.external_order_no.in_(sorted(order_nos)))
    if not loaded:
        return _fetch_links(db, *criteria, display=display)
    # DB 의 IN 처럼 공백을 떼지 않고 견준다. 떼고 견주면 DB 에서는 안 나올 줄이 섞인다.
    reused = [row for row in loaded if row.external_order_no in order_nos]
    if not reused:
        return _fetch_links(db, *criteria, display=display)
    reused_ids = sorted({int(row.id) for row in reused})
    # 읽은 번호를 빼고 읽어야, 그사이 상태가 바뀐 줄을 두 번 세지 않는다.
    rest = _fetch_links(db, *criteria, ExternalOrderLink.id.notin_(reused_ids),
                        display=display)
    return reused + rest


def _build_sibling_index(db, order_nos: set, *, display: bool,
                         loaded: Optional[list[Any]] = None) -> _SiblingIndex:
    """주문번호가 같은 연결 줄을 한 번 읽어 집마다 센 수와 상태를 모두 만든다.

    Args:
        db: DB 세션.
        order_nos: 찾을 주문번호(:func:`_source_order_nos`).
        display: 목록에 보여 줄 값까지 읽는지(:func:`_fetch_links`).
        loaded: 이미 읽어 둔 연결 줄(:func:`_sibling_rows`).

    Returns:
        :class:`_SiblingIndex`. 주문번호가 없으면 빈 것.
    """
    index = _SiblingIndex()
    if not order_nos:
        return index
    dispatched_counts: dict[Any, int] = {}
    for row in _sibling_rows(db, order_nos, display=display, loaded=loaded):
        hkey = household_key(row)
        # 우리가 일부만 취소한 줄은 집을 막지 않는다.
        claim_blocks = (summarize_snapshot(row.raw_snapshot)["claim_blocking"]
                        and not is_partial_canceled(row))
        _count_row(index, hkey, row, claim_blocks=claim_blocks)
        if claim_blocks and (row.place_order_status or "") in CONFIRMED_PLACE_VALUES:
            index.confirmed_claim_blocked.add(hkey)
        if ((row.triage_state or {}).get("fulfillment") or {}).get("dispatched_at"):
            dispatched_counts[hkey] = dispatched_counts.get(hkey, 0) + 1
        if row.order_id:
            # 가장 작은 번호로 정해 두어야 목록과 옆 창이 같은 주문을 말한다.
            order_id = int(row.order_id)
            index.order_id_by_key[hkey] = min(index.order_id_by_key.get(hkey, order_id), order_id)
    index.dispatched_all = {hkey for hkey, total in index.counts.items()
                            if dispatched_counts.get(hkey, 0) == total}
    index.axes_ready = True
    return index


def _count_row(index: _SiblingIndex, hkey: Any, row: Any, *, claim_blocks: bool) -> None:
    """연결 줄 하나를 제 집의 수와 상태에 더한다.

    Args:
        index: 더할 곳.
        hkey: 그 줄이 속한 집(:func:`household_key`).
        row: 연결 줄.
        claim_blocks: 그 줄의 취소 · 반품이 집을 막는지.
    """
    index.counts[hkey] = index.counts.get(hkey, 0) + 1
    # 발주확인은 이미 끝난 상품주문을 빼고 나가므로, 보낼 수는 따로 센다.
    if is_place_pending(row):
        index.pending_counts[hkey] = index.pending_counts.get(hkey, 0) + 1
    if claim_blocks:
        index.blocking.add(hkey)
    # 집 전체를 취소했을 때만 막는다. 일부만 취소한 집은 남은 상품주문을 보낼 수 있다.
    if cancel_locks_household_state((row.triage_state or {}).get("fulfillment") or {}):
        index.canceled.add(hkey)


def _attach_household_orders(db, index: "_SiblingIndex", links: list[Any], *,
                             display: bool) -> dict[int, Any]:
    """집마다 붙은 주문을 한 번에 읽고, 규격이 적힌 집을 ``index`` 에 표시한다.

    확인할 집 · 발주확인할 집 · 규격 표시가 여기서 읽은 주문을 함께 쓴다.

    Args:
        db: DB 세션.
        index: :func:`_build_sibling_index` 의 답. ``spec_filled`` 와 ``orders_loaded`` 를 그 자리에서 채운다.
        links: 주문이 붙어 있을 수 있는 연결 줄. 주문번호가 빈 줄은 ``index`` 에 없어 따로 받는다.
        display: 거짓이면 주문을 읽지 않는다. 배지 숫자를 셀 때는 주문이 필요 없다.

    Returns:
        ``{주문 id: Order}``. 읽지 않았으면 빈 dict.
    """
    if not display:
        return {}
    order_ids = set(index.order_id_by_key.values())
    order_ids.update(int(row.order_id) for row in links if row.order_id)
    index.orders_loaded = True
    if not order_ids:
        return {}
    orders = {order.id: order for order in
              db.query(Order).filter(Order.id.in_(sorted(order_ids))).all()}
    for hkey, order_id in index.order_id_by_key.items():
        if order_has_spec_rows(orders.get(order_id)):
            index.spec_filled.add(hkey)
    return orders


def _claim_blocked_group_keys(db, links: list[Any], *, display: bool = True) -> set:
    """발주확인이 끝난 상품주문이 취소 · 반품에 걸린 집.

    발주확인이 남은 상품주문은 목록에 있어 :func:`_group_queue` 가 이미 봤다. 여기서는 목록에 없는 것만 읽는다.

    Args:
        db: DB 세션.
        links: 같은 집을 찾을 기준이 되는 연결 줄.
        display: 목록에 보여 줄 값까지 읽는지(:func:`_fetch_links`).

    Returns:
        집을 가리는 값(:func:`household_key`)의 집합. 집 목록의 ``key`` 와 같은 값이다.
    """
    order_nos = {(row.external_order_no or "").strip() for row in links}
    order_nos.discard("")
    if not order_nos:
        return set()
    siblings = _fetch_links(
        db,
        ExternalOrderLink.channel == "NAVER",
        ExternalOrderLink.external_order_no.in_(sorted(order_nos)),
        ExternalOrderLink.place_order_status.in_(CONFIRMED_PLACE_VALUES),
        display=display,
    )
    blocked: set = set()
    for row in siblings:
        if not summarize_snapshot(row.raw_snapshot)["claim_blocking"]:
            continue
        blocked.add(household_key(row))
    return blocked


def _group_of_link(db, link: ExternalOrderLink) -> Optional[dict[str, Any]]:
    """연결 줄이 속한 집. 처리할 목록에서 빠진 집을 옆 창에 열 때 쓴다.

    집을 못 찾으면 되돌릴 수 없는 일을 확인하는 창이 실제보다 적은 상품주문 수를 말한다.

    Args:
        db: DB 세션.
        link: 고른 연결 줄.

    Returns:
        집. 없으면 None.
    """
    return _household_of_link(db, link)[0]


def _claim_plan_view(db, link: ExternalOrderLink, action: str,
                     product_order_ids: Optional[list[str]], *,
                     links: Optional[list[ExternalOrderLink]] = None) -> dict[str, Any]:
    """취소 · 반품할 때 무엇을 보내고 무엇을 뺄지 화면에 보일 값.

    보낼 것은 실제로 보내는 쪽과 같은 :func:`plan_claim_scope` 가 정한다. 여기서는 줄마다 제품 · 옵션 · 수량 · 금액만 붙인다.
    네이버에는 묻지 않는다.

    Args:
        db: DB 세션.
        link: 고른 연결 줄.
        action: ``"cancel"`` 또는 ``"return"``.
        product_order_ids: 고른 상품주문 번호. ``None`` 이면 보낼 수 있는 것 모두.
        links: 이미 읽어 둔 집의 연결 줄. 없으면 여기서 읽는다.

    Returns:
        :func:`plan_claim_scope` 의 답에 ``link_id`` 와 줄마다 보일 값을 더한 것.
    """

    members = links if links is not None else links_of_group(db, link.id)
    plan = plan_claim_scope(members, action=action, product_order_ids=product_order_ids)
    by_id = {int(row.id): row for row in members}
    rows: list[dict[str, Any]] = []
    for item in plan["rows"]:
        member = by_id.get(int(item["link_id"]))
        summary = summarize_snapshot(member.raw_snapshot if member is not None else None)
        rows.append({**item,
                     "product": summary["product"],
                     "options": summary["options"],
                     "quantity": summary["quantity"],
                     "amount": _link_payment_amount(member) if member is not None else 0})
    return {**plan, "link_id": int(link.id), "rows": rows}


def _household_of_link(db, link: ExternalOrderLink
                       ) -> tuple[Optional[dict[str, Any]], list[ExternalOrderLink]]:
    """연결 줄이 속한 집과, 주문번호가 같은 연결 줄 전부.

    연결 줄까지 돌려주면 처리 상태를 보는 쪽이 같은 줄을 다시 읽지 않아도 된다.

    Args:
        db: DB 세션.
        link: 고른 연결 줄.

    Returns:
        ``(집, 연결 줄 목록)``. 집을 못 찾으면 앞이 None 이다.
    """
    order_no = (link.external_order_no or "").strip()
    if order_no:
        rows = (
            db.query(ExternalOrderLink)
            .filter(ExternalOrderLink.channel == "NAVER",
                    ExternalOrderLink.external_order_no == order_no)
            .order_by(ExternalOrderLink.created_at.desc(), ExternalOrderLink.id.desc())
            .all()
        )
    else:
        rows = [link]
    order_ids = [int(row.order_id) for row in rows if row.order_id]
    orders = {}
    if order_ids:
        orders = {o.id: o for o in db.query(Order).filter(Order.id.in_(order_ids)).all()}
    groups = _group_queue(rows, orders, truncated=False)
    group = next((group for group in groups if link.id in group["link_ids"]), None)
    return group, rows
