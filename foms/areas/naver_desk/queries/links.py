"""워크벤치가 쓰는 연결 줄을 얇게 읽는다."""

from __future__ import annotations

from sqlalchemy import func

from foms.areas.naver.service.claim_blocks import CLAIM_BLOCK_KEYS, RETURN_BLOCK_KEYS
from foms.areas.naver_desk.queries.list_snapshot import fetch_list_links, thin_snapshot_statement
from models import ExternalOrderLink, Order


class _ThinLink:
    """판정용 **얇은** 링크 행 — ``raw_snapshot`` 자리에 축소 문서가 들어간다.

    nav 뱃지는 **모든 페이지 렌더**에서 :func:`_work_groups` 를 돈다. 그런데 목록 판정에
    실제로 필요한 것은 스냅샷 전체가 아니라 몇 개 경로뿐이다 — 2026-08-24 실측으로
    3.3KB ``raw_snapshot`` 본문이 행 조회 비용의 **약 80%** 를 먹는 것을 확인했다
    (240행: 통째 22.3ms vs 스냅샷 제외 4.4ms). 파싱은 범인이 아니다
    (``summarize_snapshot`` 979회에 5.5ms).

    ORM 인스턴스로 만들지 않는 이유는 **세션 identity map** 이다. 같은 요청에서 pane 이
    이미 통째로 읽어 둔 링크를 뱃지 조회가 얇은 값으로 덮거나, 반대로 얇게 읽힌 인스턴스를
    pane 이 건드려 지연 로딩 N+1 이 나는 자리다. 읽기 전용 평행 객체를 쓰면 그 접점이 없다.

    ``ExternalOrderLink`` 와 **같은 속성 이름만** 노출한다 — ``household_key``·
    ``is_place_pending``·``is_promotable``·:func:`_place_view`·:func:`_dispatched_count`·
    ``summarize_snapshot`` 이 전부 속성 읽기뿐이라 그대로 통과한다(2026-08-24 확인).
    """

    __slots__ = ("id", "external_id", "external_order_no", "order_id", "sync_status",
                 "place_order_status", "relation", "group_key", "created_at",
                 "triage_state", "reviewed_at", "raw_snapshot")

    def __init__(self, id, external_id, external_order_no, order_id, sync_status,
                 place_order_status, relation, group_key, created_at, triage_state,
                 reviewed_at, raw_snapshot):
        self.id = id
        self.external_id = external_id
        self.external_order_no = external_order_no
        self.order_id = order_id
        self.sync_status = sync_status
        self.place_order_status = place_order_status
        self.relation = relation
        self.group_key = group_key
        self.created_at = created_at
        self.triage_state = triage_state
        # 두 모집단(확인 큐 / 발주확인 전)을 **한 번 읽고 파이썬에서 가르기** 위해 싣는다.
        self.reviewed_at = reviewed_at
        self.raw_snapshot = raw_snapshot


#: 얇은 경로가 싣는 컬럼. ``raw_snapshot`` 은 여기 없다 — 대신
#: :func:`_snapshot_projection` 이 만든 축소 문서가 마지막 자리에 붙는다.
_THIN_COLUMNS = (
    ExternalOrderLink.id,
    ExternalOrderLink.external_id,
    ExternalOrderLink.external_order_no,
    ExternalOrderLink.order_id,
    ExternalOrderLink.sync_status,
    ExternalOrderLink.place_order_status,
    ExternalOrderLink.relation,
    ExternalOrderLink.group_key,
    ExternalOrderLink.created_at,
    ExternalOrderLink.triage_state,
    ExternalOrderLink.reviewed_at,
)

#: 얇은 스냅샷이 **남기는** 최상위 키. 판정(:mod:`mapping`)이 읽는 것 전부다.
#:
#: 2026-08-28 (R-7): 여기에 `return`·`returnInfo`·`exchange`·`delivery` 가 **없었다.**
#: :func:`mapping._claim_blocks` 가 바로 그 이름들을 읽으므로, 입력을 얇게 한 것이 곧 술어를
#: 바꾼 것이었다 — `claimStatus` 가 top-level `return` 에만 실려 오는 반품에서 얇은 경로는
#: "클레임 없음", 두꺼운 경로는 "반품"으로 갈린다(배지 수 ≠ 목록. 이 저장소가 두 번 겪었다).
#: 목록은 :data:`mapping.CLAIM_BLOCK_KEYS`·:data:`mapping.RETURN_BLOCK_KEYS` 에서 만든다 —
#: 손으로 적으면 블록 이름이 늘 때 또 갈린다(계약 테스트가 이 파생을 잠근다).
#:
#: 2026-09-02: ``beforeClaim`` 추가. 커머스API 공지 #3608 이 **2026-10-28** 부터 구
#: 클레임 필드를 이 조회 API 응답에서 빼면서 대체 노드로 ``beforeClaim.exchange`` 를
#: 든다. :func:`mapping._claim_holders` 가 그 그릇을 읽게 됐으니 **얇은 경로도 같이**
#: 남겨야 한다 — 안 그러면 그날 이후 얇은 화면만 "클레임 없음"으로 갈린다(R-7 재발).
SNAPSHOT_PROJECTION_BLOCK_KEYS = tuple(dict.fromkeys(
    tuple(CLAIM_BLOCK_KEYS) + tuple(RETURN_BLOCK_KEYS)
    + ("currentClaim", "beforeClaim")))

#: 투영이 남기는 최상위 키 전체(블록 + 판정이 읽는 나머지).
#: ``delivery`` 는 :func:`mapping.extract_delivery` 가 읽고 `is_return_pending` 이 그것을 본다 —
#: 없으면 얇은 경로의 반품 대기 건수가 **항상 0** 이다.
SNAPSHOT_PROJECTION_KEYS = ("order", "productOrder", "delivery") + SNAPSHOT_PROJECTION_BLOCK_KEYS


def _snapshot_projection(db, raw=None):
    """판정에 필요한 경로만 담은 **축소 스냅샷 문서**를 만드는 SQL 식.

    이 문서를 그대로 ``raw_snapshot`` 자리에 넣으면 뒤따르는 파이썬 코드가 **한 줄도
    갈라지지 않는다** — ``group_key``·``extract_claim``·``extract_place_status`` 가
    같은 함수로 같은 경로를 읽는다. 판정 함수를 두 벌로 만들면 계약 §2.4(뱃지 == 탭
    숫자 == 칩 '전체')가 깨진다. 이 저장소가 이미 두 번 겪은 결함이다(nav 67·탭 45 /
    nav 140·필터 43). 그래서 **술어가 아니라 입력만** 얇게 한다.

    ``COALESCE`` 는 ``unwrap_detail`` 의 **평평한 응답 폴백**(``detail["productOrder"]``
    가 dict 가 아니면 ``detail`` 자신을 쓴다)을 그대로 옮긴 것이다.

    싣지 않는 것은 전부 표시 전용이다 — 제품명·고객명·금액·옵션·주문일·발송기한.
    얇은 경로에서는 빈 값이 되고, 그 값들은 어떤 술어도 읽지 않는다.

    Args:
        db: 요청 스코프 DB 세션(방언 판정용).
        raw: 원본 jsonb 식. 기본은 ``raw_snapshot`` 컬럼이다. :func:`_fetch_links` 는 행마다
            한 번만 풀린 사본(``naver_list_snapshot.thin_snapshot_statement``)을 넘긴다 —
            이 식은 원본을 20번 넘게 참조해서, 컬럼에 바로 걸면 참조마다 TOAST 를 다시 푼다.

    Returns:
        SQL 식. PostgreSQL 이 아니면 ``raw_snapshot`` 컬럼 그대로 — 결과는 같고 비용만
        옛날 값이다(SQLite 테스트 레인 보호).
    """

    bind = db.get_bind()
    if getattr(getattr(bind, "dialect", None), "name", "") != "postgresql":
        return ExternalOrderLink.raw_snapshot
    raw = ExternalOrderLink.raw_snapshot if raw is None else raw
    return func.jsonb_build_object(
        "order", func.jsonb_build_object(
            "orderId", raw["order"]["orderId"],
            "claimStatus", raw["order"]["claimStatus"],
            "placeOrderStatus", raw["order"]["placeOrderStatus"]),
        "productOrder", func.jsonb_build_object(
            "shippingAddress", func.coalesce(raw["productOrder"]["shippingAddress"],
                                             raw["shippingAddress"]),
            "claimStatus", func.coalesce(raw["productOrder"]["claimStatus"],
                                         raw["claimStatus"]),
            "claimType", func.coalesce(raw["productOrder"]["claimType"],
                                       raw["claimType"]),
            "placeOrderStatus", func.coalesce(raw["productOrder"]["placeOrderStatus"],
                                              raw["placeOrderStatus"])),
        # 발송 사실(`extract_delivery`)과 클레임 상세 블록. 이것을 빼면 얇은 경로만
        # 다른 답을 낸다 — 목록은 mapping 에서 파생해 손으로 적지 않는다(R-7).
        "delivery", raw["delivery"],
        *[arg for key in SNAPSHOT_PROJECTION_BLOCK_KEYS for arg in (key, raw[key])],
    )


def _fetch_links(db, *criteria, display: bool, order_by=None, limit=None):
    """링크 행을 읽는다 — ``display`` 가 문서의 두께만 정한다.

    술어·정렬·상한은 모든 모드가 **같다**. 다른 것은 ``raw_snapshot`` 자리에 무엇이
    실리느냐뿐이다:

    - ``display=False`` — 판정 경로만 담은 축소 문서(:func:`_snapshot_projection`, nav 뱃지).
    - ``display=True`` — 처리 목록이 읽는 경로만 담은 목록 문서
      (:mod:`foms.web.admin.naver_list_snapshot`). 2026-10-02 까지는 ORM 인스턴스째
      (스냅샷 통째, 스테이징 1,241행 출력 5.5MB) 읽었다. 남긴 경로 안에서는 원본과 키·값·순서가
      같아서 목록 결과가 그대로다 — 추적 계약 테스트가 "목록이 읽는 경로 ⊆ 투영"을 잡는다.

    Args:
        db: 요청 스코프 DB 세션.
        *criteria: WHERE 조건.
        display: True 면 목록용 :class:`naver_list_snapshot.ListLink`, False 면 :class:`_ThinLink`.
        order_by: 정렬식 튜플(없으면 정렬 없음).
        limit: 조회 상한(없으면 없음).

    Returns:
        링크 행 목록.
    """
    if display:
        return fetch_list_links(db, *criteria, order_by=order_by, limit=limit)
    if getattr(db.get_bind().dialect, "name", "") == "postgresql":
        statement = thin_snapshot_statement(
            _THIN_COLUMNS, lambda raw: _snapshot_projection(db, raw), criteria,
            order_by=order_by, limit=limit)
        return [_ThinLink(*row) for row in db.execute(statement).all()]
    query = db.query(*_THIN_COLUMNS,
                     _snapshot_projection(db).label("raw_snapshot")).filter(*criteria)
    if order_by:
        query = query.order_by(*order_by)
    if limit is not None:
        query = query.limit(limit)
    return [_ThinLink(*row) for row in query.all()]


def _orders_by_id(db, links: list[ExternalOrderLink]) -> dict[int, Order]:
    """링크가 가리키는 주문을 한 번에 당겨 ``{id: Order}`` 로 준다 (N+1 금지).

    Args:
        db: 요청 스코프 DB 세션.
        links: 주문 id 를 들고 있을 수 있는 링크 목록.

    Returns:
        ``{order_id: Order}`` — 주문이 붙은 링크가 없으면 빈 dict.
    """
    order_ids = [int(row.order_id) for row in links if row.order_id]
    if not order_ids:
        return {}
    return {order.id: order
            for order in db.query(Order).filter(Order.id.in_(order_ids)).all()}
