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
    """형제 행을 **한 번만** 읽어 만든 집 단위 판정 색인.

    같은 판정을 세 곳이 각자 조회했다: :func:`_claim_blocked_group_keys` 가 두 번
    (``_place_groups``·``_mark_sibling_claims``), :func:`_attach_household_counts` 가
    한 번. 셋 다 같은 ``external_order_no`` 집합으로 형제 행을 읽고 같은 스냅샷을 다시
    판정한다 — 2026-08-24 스테이징 구간 실측에서 뱃지 콜드 155.5ms 중 **74.0ms(48%)**
    가 이 세 벌이었다.

    **술어는 하나도 바꾸지 않는다.** 모집단·판정 함수는 그대로고 읽는 횟수만 줄인다 —
    뱃지와 화면이 다른 함수로 세는 순간 계약 §2.4(뱃지 == 탭 숫자 == 칩 '전체')가 깨진다
    (이 저장소가 두 번 겪었다: nav 67·탭 45 / nav 140·필터 43).

    ``claim_blocking`` 은 :func:`summarize_snapshot` 으로 판정한다. 옛 집계 경로는
    ``extract_claim`` 을 직접 불러 예외를 잡았는데, ``summarize_snapshot`` 은 같은
    ``claim["blocking"]`` 을 돌려주면서 깨진 원본에 대해 **예외 대신 False** 를 준다
    (판정값 동일, 실패 처리만 한 벌).

    Attributes:
        counts: ``{집키: 형제 상품주문 수}``.
        pending_counts: ``{집키: 발주확인 전 형제 수}``.
        blocking: 취소·반품이 걸린 집키 집합(형제 전체 기준).
        canceled: 우리가 취소한(``canceled_at``) 집키 집합.
        confirmed_claim_blocked: **이미 발주확인이 끝난** 형제가 취소·반품인 집키 집합
            — 옛 :func:`_claim_blocked_group_keys` 의 반환값과 같은 어휘다.
        dispatched_all: 형제가 **하나도 빠짐없이** 발송처리된 집키 집합.
        order_id_by_key: ``{집키: FOMS 주문 id}`` — 집 전체에서 본 값. 한 집은 주문
            하나로 합쳐지므로 형제 여럿이 값을 들고 있어도 같다(가장 작은 id 를 쓴다).
        spec_filled: 그 주문에 규격 행이 있는 집키 집합(:func:`_attach_household_orders`
            를 부른 뒤에만 채워진다).
        orders_loaded: 위 ``spec_filled`` 를 실제로 계산했는가. 얇은 경로(뱃지)는 주문을
            안 읽으므로 False 로 남고, 그때 화면은 이 축을 **아예 안 읽는다** —
            "규격 없음"으로 굳은 거짓값을 읽는 것보다 낫다.
        axes_ready: 위 세 축이 형제 조회로 실제 채워졌는가. 옛 경로가 손으로 만든 색인은
            이 값이 False 라 집 전체 축을 얹지 않는다(빈 집합을 "발송 안 됨"으로 읽으면
            안 된다).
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
    """링크 목록에서 네이버 주문번호 집합을 뽑는다(빈 값 제외).

    Args:
        links: 링크 행 목록.

    Returns:
        공백을 턴 주문번호 집합.
    """
    order_nos = {(row.external_order_no or "").strip() for row in links}
    order_nos.discard("")
    return order_nos


def _sibling_rows(db, order_nos: set, *, display: bool,
                  loaded: Optional[list[Any]] = None) -> list[Any]:
    """주문번호 집합의 형제 행 전부 — **이미 읽은 행은 다시 읽지 않는다**.

    형제 모집단은 언제나 ``channel = 'NAVER' AND external_order_no IN (주문번호들)`` 이다.
    처리 탭은 바로 앞에서 원천(:func:`_work_source_links`)을 읽었고, 그 행 대부분이 곧 이
    형제다 — 2026-10-02 스테이징 실측에서 원천 1,233행과 형제 1,233행이 **같은 집합**이었다
    (원천 밖 형제 0행). 그런데도 같은 행을 ``raw_snapshot`` 째(2.8MB) 한 번 더 읽어
    ``wg_sibling`` 이 160~210ms 였다.

    그래서 원천 행 중 형제 조건에 맞는 것은 그대로 쓰고, **원천 밖 형제만** id 로 빼서 읽는다.
    행 집합은 옛 조회와 같다:

    - 재사용 행은 ``external_order_no`` 가 집합에 **글자 그대로** 있는 것만 고른다. SQL 의
      ``IN`` 은 공백을 털지 않으므로, 털어서 비교하면 옛 조회가 안 읽던 행이 섞인다.
    - 채널 조건은 호출자가 보장한다 — ``loaded`` 는 ``channel = 'NAVER'`` 로 읽은 행이어야
      한다(얇은 행에는 채널 속성이 없어 여기서 다시 거를 수 없다).
    - 나머지는 ``id NOT IN (재사용 id)`` 로 읽는다. 술어를 뒤집어 쓰지 않는 까닭은 두
      조회 사이에 상태가 바뀐 행이 양쪽에 다 걸려 두 번 세어지는 일을 막기 위해서다.

    두 표시 모드는 각자 자기 모드로 읽은 행을 재사용한다 — 얇은 경로는 얇은 행, 표시
    경로는 목록 행(:class:`naver_list_snapshot.ListLink`). 재사용 행과 새로 읽은 행이 **같은
    투영**으로 읽혔으므로 값까지 같다(:func:`_work_groups` 의 두 모드 동일 결과 규칙 그대로).

    Args:
        db: 요청 스코프 DB 세션.
        order_nos: 기준 주문번호 집합(:func:`_source_order_nos`).
        display: 표시용 스냅샷까지 싣는가(:func:`_fetch_links`).
        loaded: 이미 같은 모드로 읽어 둔 ``NAVER`` 채널 링크(없으면 형제를 통째로 읽는다).

    Returns:
        형제 링크 행 목록(순서 무의미 — 색인은 순서와 무관하게 센다).
    """
    criteria = (ExternalOrderLink.channel == "NAVER",
                ExternalOrderLink.external_order_no.in_(sorted(order_nos)))
    if not loaded:
        return _fetch_links(db, *criteria, display=display)
    reused = [row for row in loaded if row.external_order_no in order_nos]
    if not reused:
        return _fetch_links(db, *criteria, display=display)
    reused_ids = sorted({int(row.id) for row in reused})
    rest = _fetch_links(db, *criteria, ExternalOrderLink.id.notin_(reused_ids),
                        display=display)
    return reused + rest


def _build_sibling_index(db, order_nos: set, *, display: bool,
                         loaded: Optional[list[Any]] = None) -> _SiblingIndex:
    """주문번호 집합의 형제 행을 **한 번 읽어** 집 단위 판정을 전부 만든다.

    Args:
        db: 요청 스코프 DB 세션.
        order_nos: 기준 주문번호 집합(:func:`_source_order_nos`).
        display: 표시용 스냅샷까지 싣는가(:func:`_fetch_links`).
        loaded: 이미 읽어 둔 원천 링크(:func:`_sibling_rows` — 그 행은 다시 읽지 않는다).

    Returns:
        :class:`_SiblingIndex`. 주문번호가 없으면 빈 색인.
    """

    index = _SiblingIndex()
    if not order_nos:
        return index
    rows = _sibling_rows(db, order_nos, display=display, loaded=loaded)
    dispatched_counts: dict[Any, int] = {}
    for row in rows:
        hkey = household_key(row)
        index.counts[hkey] = index.counts.get(hkey, 0) + 1
        if is_place_pending(row):
            index.pending_counts[hkey] = index.pending_counts.get(hkey, 0) + 1
        # 발송 표식은 **집 전체**로 센다. 화면 모집단 안에서만 세면, 확인이 끝나 큐에서
        # 빠진 형제가 아직 안 나갔는데도 목록 줄이 "발송까지 끝남" 이라고 말한다
        # (2026-09-09 CEO 리뷰 M1). 술어는 :func:`_dispatched_count` 와 같은 한 줄이다.
        if ((row.triage_state or {}).get("fulfillment") or {}).get("dispatched_at"):
            dispatched_counts[hkey] = dispatched_counts.get(hkey, 0) + 1
        # 한 집은 주문 하나로 합쳐진다(``promote_link_to_order``). 그래도 형제마다 값을
        # 들고 있을 수 있어 **가장 작은 id** 로 고정한다 — 대표가 누구냐에 따라 목록과
        # 상세가 다른 주문번호를 말하지 않게.
        if row.order_id:
            prev = index.order_id_by_key.get(hkey)
            oid = int(row.order_id)
            index.order_id_by_key[hkey] = oid if prev is None else min(prev, oid)
        # 원본 파싱은 행마다 **한 번**이다 — 옛 경로는 같은 행을 세 벌로 다시 풀었다.
        # 결정 5 — 우리가 일부 취소한 행의 CANCEL_DONE 은 집을 잠그지 않는다(`_group_queue`·
        # `_household_has_claim` 와 같은 규칙). `blocking`·`confirmed_claim_blocked` 둘 다 건너뛴다.
        claim_blocking = (summarize_snapshot(row.raw_snapshot)["claim_blocking"]
                          and not is_partial_canceled(row))
        if claim_blocking:
            index.blocking.add(hkey)
            # 발주확인이 끝난 형제의 클레임만 따로 센다 — 발주확인 전 형제의 클레임은
            # 이미 목록 안에 있어 `_group_queue` 가 판정했다(옛 SQL 술어와 같은 갈래).
            if (row.place_order_status or "") in CONFIRMED_PLACE_VALUES:
                index.confirmed_claim_blocked.add(hkey)
        # 집 잠금은 **집 전체 취소**(옛 표식·household)만이다(NVCLAIM-PARTIAL-01 결정 5).
        if cancel_locks_household_state(
                (row.triage_state or {}).get("fulfillment") or {}):
            index.canceled.add(hkey)
    index.dispatched_all = {hkey for hkey, total in index.counts.items()
                            if total and dispatched_counts.get(hkey, 0) == total}
    index.axes_ready = True
    return index


def _attach_household_orders(db, index: "_SiblingIndex", links: list[Any], *,
                             display: bool) -> dict[int, Any]:
    """집 전체의 FOMS 주문을 **한 번에** 읽어 색인에 규격 유무를 채운다.

    처리 탭은 주문 표를 세 번 읽고 있었다 — 확인 큐(:func:`_orders_by_id`)·
    :func:`_place_groups`·(이번에 필요해진) 집 전체 규격. 같은 표를 세 번 읽는 대신
    합집합 한 번으로 읽고 세 자리가 나눠 쓴다.

    규격 축을 집 전체로 보는 이유는 M1 과 같다: 목록 줄은 화면 모집단 안의 대표
    주문을 보고 pane 은 집 전체 대표를 보는데, 그 둘이 갈리면 한 화면이 두 말을 한다.

    Args:
        db: 요청 스코프 DB 세션.
        index: :func:`_build_sibling_index` 가 만든 색인. 제자리에서 ``spec_filled``·
            ``orders_loaded`` 를 채운다.
        links: 주문 id 를 들고 있을 수 있는 링크(형제 밖 링크까지 합쳐 읽는다 —
            주문번호가 빈 링크는 형제 색인에 안 들어온다).
        display: 표시용인가. False 면 주문을 **아예 안 읽는다**(뱃지 경로).

    Returns:
        ``{order_id: Order}`` — 얇은 경로에서는 빈 dict.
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
    """주어진 링크들이 속한 집 중 **취소·반품이 걸린 집**의 묶음키.

    같은 네이버 주문번호의 형제 중 **이미 발주확인이 끝난 것만** 읽는다. 발주확인 전
    형제는 이미 목록 안에 있어 :func:`_group_queue` 가 클레임을 판정했다.
    한 상품주문만 취소돼도 그 집은 손대지 않는 집이다 — 큐의 다른 곳과 같은 규칙이다.

    Args:
        db: 요청 스코프 DB 세션.
        links: 기준이 되는 링크 목록.
        display: 표시용 스냅샷까지 싣는가(:func:`_fetch_links`).

    Returns:
        :func:`fulfillment.household_key` 3-튜플의 집합 — `group["key"]` 와 같은 어휘다.
    """
    # 반환 키는 `group["key"]` 와 **같은 어휘**여야 한다. 큐가 household_key 로 옮겨간 뒤
    # 여기만 mapping.group_key 로 남으면, 원본이 통째로 빈 집에서 ("","","") 와
    # ("__ungrouped__", id, "") 로 갈려 이 경로의 잠금이 조용히 안 걸린다(CEO 검수 하).

    order_nos = {(row.external_order_no or "").strip() for row in links}
    order_nos.discard("")
    if not order_nos:
        return set()
    # **모집단 밖 형제만** 읽는다 — 모집단 안(발주확인 전) 링크의 클레임은 이미
    # :func:`_group_queue` 가 `claim_blocking` 으로 판정했다. 여기서 다시 읽으면
    # 같은 원본을 두 번 파싱하고 조회도 그만큼 커진다.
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
        # household_key 는 실패·빈 키 폴백을 자기가 들고 있다(예외를 던지지 않는다).
        blocked.add(household_key(row))
    return blocked


def _group_of_link(db, link: ExternalOrderLink) -> Optional[dict[str, Any]]:
    """큐에 없는 링크의 **집** — 확인 완료·조회 상한 밖 링크를 열었을 때 쓴다.

    pane 은 큐에서 빠진 집도 열 수 있다(발주확인·발송처리 버튼이 거기 있다). 그때 집이
    없으면 상품주문 표가 빈 표가 되고, 불가역 모달이 "상품주문 1건" 이라 말한다 —
    실제로는 형제 전부가 주문 하나로 합쳐진다. 건수 재진술이 거짓이 되는 자리다.

    묶음 규칙은 큐와 **같은 함수**(:func:`_group_queue`)를 쓴다. 규칙이 두 벌이 되면
    같은 집이 화면마다 다르게 묶인다.

    Args:
        db: 요청 스코프 DB 세션.
        link: 선택된 링크.

    Returns:
        그 링크가 속한 묶음(없으면 None).
    """
    return _household_of_link(db, link)[0]


def _claim_plan_view(db, link: ExternalOrderLink, action: str,
                     product_order_ids: Optional[list[str]], *,
                     links: Optional[list[ExternalOrderLink]] = None) -> dict[str, Any]:
    """취소·반품 **대상 계획**의 화면용 사본 (NVCLAIM-PARTIAL-01 T5, 계약 §3).

    판정은 전부 서비스 한 벌(:func:`fulfillment.plan_claim_scope` — 워커가 실제로 보낼
    ``todo`` 를 만드는 같은 함수)이 하고, 여기서는 행마다 **표시값**(제품·옵션·수량·
    결제 금액)만 덧붙인다. 그래야 모달이 재진술하는 목록 == 서버가 보낼 목록(C1)이다.
    네이버 HTTP 는 0회다 — 원본 스냅샷과 우리 표식만 읽는다.

    Args:
        db: 요청 스코프 DB 세션.
        link: 선택된 링크(집의 기준).
        action: ``"cancel"`` 또는 ``"return"``.
        product_order_ids: 사용자가 고른 상품주문 id 목록(None = 보낼 수 있는 전부).
        links: 이미 읽어 둔 집의 링크 행(없으면 :func:`fulfillment.links_of_group` 으로
            1회 조회). pane 이 취소·반품 두 계획을 만들 때 집을 두 번 읽지 않게 한다.

    Returns:
        ``plan_claim_scope`` dict + ``link_id`` + 각 ``rows[i]`` 에 ``product``·``options``·
        ``quantity``·``amount``.
    """

    members = links if links is not None else links_of_group(db, link.id)
    plan = plan_claim_scope(members, action=action,
                                        product_order_ids=product_order_ids)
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
    """:func:`_group_of_link` 의 본체 — 집과 **그 집을 만든 링크 행**을 함께 준다.

    링크 행까지 돌려주는 이유는 하나다: 폴링용 상태 조회
    (:func:`_fulfillment_state`)가 멤버의 ``triage_state`` 를 읽어야 하는데, 집만 받으면
    같은 링크를 한 번 더 조회하게 된다(조회 3회). 그루핑 규칙은 여기서도
    :func:`_group_queue` 하나뿐이다 — 규칙을 두 벌로 만들지 않는다.

    Args:
        db: 요청 스코프 DB 세션.
        link: 선택된 링크.

    Returns:
        ``(묶음(없으면 None), 주문번호로 읽은 링크 행 전부)``.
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
