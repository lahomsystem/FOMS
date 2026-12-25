"""그날 실측한 네이버 주문 가운데 발송 처리할 대상을 고른다."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from foms.areas.naver.service.claim_guard import HEALTHY_SYNC_STATUSES
from foms.areas.naver.service.claim_reasons import CLOSE_NOW_RELATIONS
from foms.areas.naver.service.claim_state import cancel_locks_household_state, claim_blocked_rows, is_partial_canceled
from foms.areas.naver.service.constants import CHANNEL
from foms.areas.naver.service.household import is_dispatch_pending
from foms.services.datetime_kst import format_datetime_kst
from foms.services.integrations.naver_commerce import mapping
from foms.services.measurement_read_model import apply_measurement_dashboard_order_scope
from models import ExternalOrderLink, Order, OrderScheduleDate

#: 실측 일정의 ``OrderScheduleDate.kind``. 실측 대시보드가 쓰는 값과 같아야 한다
#: (`foms/web/measurement/dashboard.py` 의 당일 술어).
MEASUREMENT_KIND = "measurement"

#: 완료 주문 컷오프(일). 실측 대시보드 `Order.dashboard_active_filter(days=60)` 와 맞춘다.
ACTIVE_WINDOW_DAYS = 60

#: 한 번에 보낼 수 있는 집 수 상한 (2026-08-31 운영 실측으로 확정).
#:
#: 관측된 하루 최대는 **7집**이고 50 은 그 7배다 — "평소엔 안 닿는 안전장치" 조건을
#: 만족한다. 이 값에 **닿는 것 자체가 경보다**: 술어가 틀렸거나 데이터가 이상하다는 뜻이라
#: 사람이 봐야 한다. 그래서 잘렸을 때 응답·로그·화면 문구 **셋 다** 에 남긴다(옛 주문 정리
#: 라우트가 20건만 넣으면서 count 는 전체를 줘 화면과 어긋났던 실수를 반복하지 않는다).
BULK_DISPATCH_LIMIT = 50


def dispatch_pending_clause():
    """'발송처리 전' 조건 — 우리 표식도 네이버 ``sendDate`` 도 없는 링크.

    부분 인덱스 ``ix_external_order_link_dispatch_pending`` 의 조건식과 **글자까지 같아야**
    한다. 조건식이 어긋나면 PostgreSQL 이 부분 인덱스를 증명하지 못해 통째로 무시하고,
    그때 나오는 Seq Scan 은 "선택도가 낮아서"로 오독된다(2026-08-30 CEO 지적 1).

    :data:`models.JSONColumn` 의 베이스 타입이 ``JSON`` 이라(``JSON().with_variant(JSONB,…)``)
    ``.as_string()`` 이 ``CAST(… AS VARCHAR)`` 를 붙인다 — 인덱스 조건식도 **그 모양**이어야
    한다. 마이그레이션에 손으로 적지 말고 아래 렌더 결과를 그대로 붙인다::

        coalesce(CAST(((external_order_links.triage_state -> 'fulfillment')
                       ->> 'dispatched_at') AS VARCHAR), '') = ''
        AND coalesce(CAST(((external_order_links.raw_snapshot -> 'delivery')
                       ->> 'sendDate') AS VARCHAR), '') = ''

    **알려진 어긋남 1개(수용)**: :func:`mapping.extract_delivery` 는 최상위 ``delivery`` 가
    없으면 ``productOrder.delivery`` → ``order.delivery`` 로 내려가지만 이 SQL 은 최상위만
    본다. 수집 파이프라인이 저장하는 모양은 최상위라 실데이터는 같다.

    이 함수가 **정본**이다. `foms/web/admin/naver_ingest.py` 의 동명 함수는 여기로 위임한다 —
    같은 축의 술어를 두 벌 두면 §4.4가 지적한 어긋남이 그대로 재생산된다.

    Returns:
        SQLAlchemy 불리언 식(``and_`` 두 조각).
    """
    ours = ExternalOrderLink.triage_state["fulfillment"]["dispatched_at"].as_string()
    naver = ExternalOrderLink.raw_snapshot["delivery"]["sendDate"].as_string()
    return and_(func.coalesce(ours, "") == "", func.coalesce(naver, "") == "")


@dataclass
class BulkDispatchTarget:
    """일괄 발송처리 대상 집 1개.

    Attributes:
        link_id: 대표 링크 id. 집 안에서는 어느 링크를 넘겨도
            :func:`fulfillment.dispatch_order` 가 같은 집합을 되찾으므로 대표 선정이 결과를
            바꾸지 않는다(`dock.py` 의 같은 규칙). 재현 가능하도록 **최소 id** 로 고정한다.
        household: :func:`fulfillment.household_key` 결과(주문번호·전화·주소).
        external_order_no: 네이버 묶음 주문번호(표시·묶기용).
        link_ids: 집에 속한 전체 링크 id.
        pending_link_ids: 그중 아직 발송 전인 링크 id(양쪽 신호 모두 빈 것).
        sendable_link_ids: ``pending_link_ids`` 중 **실제로 네이버로 나갈** 링크 id —
            클레임 행·우리가 부분 취소한 행을 뺀 것. 화면 재진술과 서버
            :func:`fulfillment.dispatch_order` 의 ``todo`` 가 같은 수여야 한다(계약 §0-2).
        claim_excluded_link_ids: 그중 **클레임 때문에** 뺀 링크 id. 화면이 "N건은 빼고
            보냅니다"를 말하는 근거 — 조용히 빼면 화면이 다른 수를 세게 된다.
        sent_link_ids: 이미 발송된 링크 id — **우리가 보낸 것과 판매자센터에서 사람이
            보낸 것을 함께** 센다. 우리 표식만 보면 손으로 보낸 집이 영원히 "남음"으로
            뜬다(화면 큐가 이미 그 실수를 하고 있다).
        sent_at: 그 집의 마지막 발송 시각(KST ``YYYY-MM-DD HH:MM``). 없으면 빈 문자열 —
            **없는 값을 지어내지 않는다**.
        sent_by_naver: 발송된 건이 **전부** 네이버 원본 기록뿐인가(= 판매자센터 수동 발송).
            우리가 한 일과 사람이 한 일을 화면이 구별해서 말하기 위한 값이다.
        failure_reason: 마지막 발송처리 실패 사유. **아직 보낼 게 남은 집에만** 채운다 —
            전부 나간 집의 옛 실패 기록은 지금 사실이 아니고, 그걸 빨갛게 띄우면 화면이
            "발송됐는데 실패"라고 말한다.
        state: ``"sent"``(다 나감) · ``"superseded"``(취소 확정 뒤 재결제 집으로 나감) ·
            ``"failed"``(남았고 실패 기록 있음) · ``"blocked"``(남았고 지금 못 보냄) ·
            ``"pending"``(남았고 보낼 수 있음).
        all_canceled: 집의 상품주문이 **전부** 취소·반품 확정인가. 재결제 짝 판정의 재료다.
        superseded_by: 이 집을 대신해 실제로 나간 **재결제 집**의 네이버 주문번호.
            비어 있으면 그런 집이 없다.
        superseded_at: 그 재결제 집이 나간 시각(KST ``YYYY-MM-DD HH:MM``).
        order_ids: 이 집이 붙은 FOMS 주문 id(0개일 수 있다 — 주문 미생성 수집분).
        customer_names: 붙은 주문의 고객명(화면이 집을 알아보게 — 표시 전용).
        measurement_done: 붙은 주문이 **모두** 실측완료로 찍혀 있는가. **표시 전용이고
            대상을 거르지 않는다** — 실측 '일정'과 실측 '완료'는 다른 축이고, 방문 취소·부재
            건을 자동으로 빼는 것은 사람의 결정이지 이 함수의 결정이 아니다.
        eligible: 지금 발송처리를 보낼 수 있는가.
        reason: ``eligible`` 이 거짓일 때 사람이 읽는 사유. 참이면 빈 문자열.
    """

    link_id: int
    household: tuple[str, str, str]
    external_order_no: str
    link_ids: list[int] = field(default_factory=list)
    pending_link_ids: list[int] = field(default_factory=list)
    sendable_link_ids: list[int] = field(default_factory=list)
    claim_excluded_link_ids: list[int] = field(default_factory=list)
    order_ids: list[int] = field(default_factory=list)
    customer_names: list[str] = field(default_factory=list)
    measurement_done: bool = False
    eligible: bool = True
    reason: str = ""
    sent_link_ids: list[int] = field(default_factory=list)
    sent_at: str = ""
    sent_by_naver: bool = False
    failure_reason: str = ""
    state: str = "pending"
    all_canceled: bool = False
    superseded_by: str = ""
    superseded_at: str = ""


def _measurement_order_ids(session: Session, *, on_date: str) -> list[int]:
    """그날 실측 일정이 잡힌 주문 id — 실측 대시보드와 **같은 술어**.

    상속: 일정 조인(``kind='measurement'``)·``dashboard_active_filter``·대시보드 scope.
    버림: 검색어·담당자·mine 필터·표시 캡. 화면 필터를 상속하면 누가 눌렀느냐에 따라
    나가는 주문이 달라진다.

    Args:
        session: DB 세션.
        on_date: ``YYYY-MM-DD`` (KST 기준 날짜 문자열 — 일정 테이블이 문자열로 들고 있다).

    Returns:
        주문 id 목록(중복 제거).
    """

    query = session.query(Order.id).filter(
        Order.dashboard_active_filter(days=ACTIVE_WINDOW_DAYS)
    )
    query = apply_measurement_dashboard_order_scope(query)
    query = query.join(OrderScheduleDate, Order.id == OrderScheduleDate.order_id).filter(
        OrderScheduleDate.kind == MEASUREMENT_KIND,
        OrderScheduleDate.date == on_date,
    )
    return [row[0] for row in query.distinct().all()]


def _day_links(session: Session, order_ids: list[int]) -> list[ExternalOrderLink]:
    """모집단 주문에 붙은 네이버 링크 **전부** — 발송 전도 발송 후도 함께.

    발송 전만 걷으면 "다 나갔다"와 "애초에 대상이 없었다"를 구별할 수 없다. 그 둘이 화면에서
    같은 모양(띠 사라짐)으로 보인 것이 2026-08-31 운영 1회차의 결함이다 — 되돌릴 수 없는
    조작에서 결과가 안 보이면 사람이 판매자센터를 다시 열게 되고, 이 기능이 없앤 일이
    되살아난다.

    ``order_id`` 로 거르는 것이 "네이버 유래" 판정의 전부다 —
    ``structured_data['source']`` 는 쓰지 않는다(2026-08-28 운영 실측에서 오염 의심분이
    남았고 소급 구별이 불가능하다).

    Args:
        session: DB 세션.
        order_ids: 모집단 주문 id.

    Returns:
        링크 목록. 입력이 비면 빈 목록(쿼리하지 않는다).
    """
    if not order_ids:
        return []
    return (
        session.query(ExternalOrderLink)
        .filter(
            ExternalOrderLink.channel == CHANNEL,
            ExternalOrderLink.order_id.in_(order_ids),  # perf-ok: 당일 실측분 batch
        )
        .order_by(ExternalOrderLink.id.asc())
        .all()
    )


def _naver_send_date(link: ExternalOrderLink) -> str:
    """네이버 **원본이 말하는** 발송 시각 원문 — 없으면 빈 문자열.

    :func:`fulfillment._naver_dispatched_at` 과 **같은 자리**를 읽는다(``extract_delivery``).
    워커가 멱등 판정에 쓰는 그 신호와 어긋나면, 선별이 "보낼 수 있다"고 말한 집을 워커가
    ``FulfillmentError`` 로 되돌려보낸다.

    :func:`dispatch_pending_clause` 의 SQL 은 최상위 ``delivery`` 만 보는 반면 이쪽은
    ``productOrder``·``order`` 아래까지 내려간다 — **더 넓게 '발송됨'으로 세는 쪽**이라
    어긋나도 안전한 방향이다(안 보낸 것을 보냈다고 하지, 보낸 것을 안 보냈다고 하지 않는다).

    Args:
        link: 링크 1건.

    Returns:
        ``delivery.sendDate`` 원문(공백 제거).
    """
    return str(mapping.extract_delivery(link.raw_snapshot or {}).get("send_date") or "").strip()


def _is_dispatched(link: ExternalOrderLink) -> bool:
    """이 상품주문이 이미 발송처리됐는가 — **신호 두 벌**.

    ①우리 표식(``triage_state.fulfillment.dispatched_at``) ②네이버 원본(``delivery.sendDate``).
    ②를 빼면 판매자센터에서 사람이 보낸 집이 영원히 "남음"으로 뜬다.

    판정은 워커가 쓰는 술어 :func:`fulfillment.is_dispatch_pending` 를 그대로 뒤집는다 —
    선별과 워커가 다른 식을 쓰면 "보낼 수 있다"고 고른 집을 워커가 ``FulfillmentError``
    로 되돌려보낸다(일괄에서는 대량 실패 띠가 된다).

    Args:
        link: 링크 1건.

    Returns:
        둘 중 하나라도 있으면 참.
    """

    return not is_dispatch_pending(link)


def _sent_stamp(link: ExternalOrderLink) -> tuple[str, bool]:
    """발송된 링크 1건의 시각과 출처.

    Args:
        link: 이미 발송된 링크.

    Returns:
        ``(KST 'YYYY-MM-DD HH:MM' 문자열, 네이버 원본에서만 온 값인가)``.
        시각을 못 읽으면 첫 값이 빈 문자열이다 — 없는 값을 지어내지 않는다.
    """

    ours = str(_fulfillment_state(link).get("dispatched_at") or "").strip()
    raw = ours or _naver_send_date(link)
    text = (format_datetime_kst(raw, "%Y-%m-%d %H:%M") or "") if raw else ""
    return text, not ours


def _dispatch_failure(link: ExternalOrderLink) -> str:
    """이 링크에 남은 **발송처리** 실패 사유 — 다른 작업의 실패는 세지 않는다.

    ``last_error_action`` 을 안 보면 발주확인 실패가 발송 실패 줄에 뜬다. 화면의
    '실패한 집만 다시 시도' 가 같은 값을 보고 작업을 고른다.

    Args:
        link: 링크 1건.

    Returns:
        사유 문장. 없으면 ``""``.
    """
    state = _fulfillment_state(link)
    if str(state.get("last_error_action") or "").strip() != "dispatch":
        return ""
    return str(state.get("last_error") or "").strip()


def _expand_households(
    session: Session, candidates: list[ExternalOrderLink]
) -> list[ExternalOrderLink]:
    """후보 링크가 속한 **집 전체**를 한 번에 읽는다 (N+1 금지).

    :func:`fulfillment._links_of_group` 을 링크마다 부르면 집 수만큼 쿼리가 곱해진다.
    1차 축(``external_order_no``)으로 한 번에 걷고 2차 판정(:func:`household_key`)은
    파이썬에서 한다 — 서비스가 쓰는 것과 같은 2단 규칙이다.

    Args:
        session: DB 세션.
        candidates: 후보 링크.

    Returns:
        후보가 속한 집들의 전체 링크(후보 포함).
    """
    order_nos = {
        (row.external_order_no or "").strip()
        for row in candidates
        if (row.external_order_no or "").strip()
    }
    rows = list(candidates)
    if order_nos:
        rows = (
            session.query(ExternalOrderLink)
            .filter(
                ExternalOrderLink.channel == CHANNEL,
                ExternalOrderLink.external_order_no.in_(sorted(order_nos)),  # perf-ok: batch
            )
            .order_by(ExternalOrderLink.id.asc())
            .all()
        )
        seen = {row.id for row in rows}
        rows.extend(row for row in candidates if row.id not in seen)
    return rows


def _blocking_reason(links: list[ExternalOrderLink]) -> str:
    """집이 지금 발송처리를 못 받는 사유 — 없으면 빈 문자열.

    :func:`fulfillment.dispatch_order` 의 가드와 **같은 순서**로 본다. 2026-09-14 개정:
    클레임 판정을 :func:`fulfillment.claim_blocked_rows` 로 옮기고 **집 전부가 클레임일
    때만** 사유를 낸다 — 구매자가 낸 부분 클레임이 남은 상품주문까지 잠그던 비대칭을
    없앤다(#5245 이지학: 발주확인 5/5 · 일부 취소 1건인데 집 전체가 막혔다).

    **집 단위 잠금은 그대로다**(NVCLAIM-PARTIAL-01 결정 5 불변): 집 단위 취소 표식
    (:func:`fulfillment.cancel_locks_household_state`)과 취소 **실패 잔존**은 여전히
    ``links`` 전체를 보고 집을 잠근다. 수집 상태·발주확인 선행만 **뺀 나머지**로 본다 —
    서버 ``dispatch_order`` 가 그 두 부류를 대상에서 빼기 때문이다.

    Args:
        links: 집 전체 링크.

    Returns:
        사람이 읽는 사유 문장. 보낼 수 있으면 ``""``.
    """
    claimed = claim_blocked_rows(links)
    rest = [row for row in links
            if row not in claimed and not is_partial_canceled(row)]
    if claimed and not rest:
        return "취소·반품·교환이 걸린 주문입니다 — 판매자센터에서 처리하세요."
    canceled = [row for row in links if cancel_locks_household_state(_fulfillment_state(row))]
    if canceled:
        return f"취소한 주문입니다(취소된 상품주문 {len(canceled)}건)."
    failed = [
        row for row in links
        if str(_fulfillment_state(row).get("last_error") or "").strip()
        and _fulfillment_state(row).get("last_error_action") == "cancel"
    ]
    if failed:
        return f"취소가 실패한 상품주문이 있습니다({len(failed)}건) — 취소를 먼저 끝내세요."
    broken = [
        row for row in rest
        if (row.sync_status or "").strip().upper() not in HEALTHY_SYNC_STATUSES
    ]
    if broken:
        return f"수집이 완전하지 않습니다(상태 이상 {len(broken)}건) — 다시 읽은 뒤 처리하세요."
    return _place_pending_reason(links, scope=rest)


def _place_pending_reason(links: list[ExternalOrderLink], *,
                          scope: Optional[list[ExternalOrderLink]] = None) -> str:
    """발주확인 선행 규칙 — 막히면 사유, 아니면 빈 문자열.

    ``close_now``(집 전체가 :data:`fulfillment.CLOSE_NOW_RELATIONS`)면 발주확인 없이 닫는다.
    ``all()`` 인 이유는 attach 이후 수집된 형제가 ``NEW`` 로 들어와 관계가 섞이기 때문이다 —
    ``any()`` 로 두면 그 형제까지 발주확인 없이 나간다. **``close_now`` 는 언제나 집 전체
    (``links``)로 센다** — 뺀 목록으로 다시 세면 뜻이 바뀐다.

    Args:
        links: 집 전체 링크.
        scope: 발주확인 전 행을 셀 목록(기본 None = 집 전체). 클레임·부분 취소로 대상에서
            빠진 행은 발주확인이 영영 안 되므로, 호출자가 **뺀 나머지**를 준다.

    Returns:
        사유 문장 또는 ``""``.
    """
    close_now = bool(links) and all(
        (row.relation or "").upper() in CLOSE_NOW_RELATIONS for row in links
    )
    if close_now:
        return ""
    pending = [row for row in (links if scope is None else scope) if _is_place_pending(row)]
    if pending:
        return f"발주확인이 먼저입니다(발주확인 전 상품주문 {len(pending)}건)."
    return ""


def _is_place_pending(link: ExternalOrderLink) -> bool:
    """이 링크가 발주확인 전인가.

    Args:
        link: 링크 1건.

    Returns:
        우리 표식도 원본 ``placeOrderStatus`` 도 확정을 말하지 않으면 참.
    """
    if _fulfillment_state(link).get("place_confirmed_at"):
        return False
    return (link.place_order_status or "").strip().upper() != "OK"


def _fulfillment_state(link: ExternalOrderLink) -> dict[str, Any]:
    """``triage_state.fulfillment`` 를 dict 로 꺼낸다(없으면 빈 dict).

    Args:
        link: 링크 1건.

    Returns:
        발송처리 표식 dict.
    """
    return ((link.triage_state or {}).get("fulfillment") or {})


def _order_display(session: Session, order_ids: set[int]) -> dict[int, tuple[str, bool]]:
    """대상 주문의 표시용 값을 한 번에 읽는다 (N+1 금지).

    Args:
        session: DB 세션.
        order_ids: 대상 주문 id 전체.

    Returns:
        ``{order_id: (고객명, 실측완료)}``. 입력이 비면 빈 dict(쿼리하지 않는다).
    """
    if not order_ids:
        return {}
    rows = (
        session.query(Order.id, Order.customer_name, Order.measurement_completed)
        .filter(Order.id.in_(sorted(order_ids)))  # perf-ok: 당일 대상 batch
        .all()
    )
    return {int(row[0]): (str(row[1] or ""), bool(row[2])) for row in rows}
