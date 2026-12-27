"""그날 실측한 네이버 주문 가운데 발송 처리할 대상을 고른다."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from foms.areas.naver.service.axes import extract_delivery
from foms.areas.naver.service.claim_guard import HEALTHY_SYNC_STATUSES
from foms.areas.naver.service.claim_reasons import CLOSE_NOW_RELATIONS
from foms.areas.naver.service.claim_state import cancel_locks_household_state, claim_blocked_rows, is_partial_canceled
from foms.areas.naver.service.constants import CHANNEL
from foms.areas.naver.service.household import is_dispatch_pending
from foms.services.datetime_kst import format_datetime_kst
from foms.services.measurement_read_model import apply_measurement_dashboard_order_scope
from models import ExternalOrderLink, Order, OrderScheduleDate

#: 실측 일정의 ``OrderScheduleDate.kind``. 실측 대시보드가 쓰는 값과 같아야 한다
#: (``foms/web/measurement/dashboard.py`` 에서 당일 주문을 고르는 조건).
MEASUREMENT_KIND = "measurement"

#: 끝난 주문을 며칠 전 것까지 볼지. 실측 대시보드의 ``Order.dashboard_active_filter(days=60)`` 와 맞춘다.
ACTIVE_WINDOW_DAYS = 60

#: 한 번에 보낼 수 있는 집 수 상한.
#:
#: 하루에 많아야 열 집이 안 되므로 평소에는 닿지 않는 안전장치다. 이 값에 닿으면 고르는
#: 조건이 틀렸거나 자료가 이상하다는 뜻이라 사람이 봐야 한다. 그래서 잘렸을 때는
#: 응답·로그·화면 문구에 모두 남긴다.
BULK_DISPATCH_LIMIT = 50


def dispatch_pending_clause():
    """아직 발송처리하지 않은 연결 줄을 고르는 조건. 우리 표식도 네이버 ``sendDate`` 도 없는 줄이다.

    부분 인덱스 ``ix_external_order_link_dispatch_pending`` 의 조건식과 글자까지 같아야 한다.
    조금이라도 다르면 PostgreSQL 이 그 인덱스를 쓰지 않고 표 전체를 읽는다. 실행 계획에는
    Seq Scan 이라고만 나와서, 조건이 달라서가 아니라 걸러지는 줄이 적어서라고 잘못 읽기 쉽다.

    :data:`models.JSONColumn` 의 바탕 타입이 ``JSON`` 이라(``JSON().with_variant(JSONB,…)``)
    ``.as_string()`` 이 ``CAST(… AS VARCHAR)`` 를 붙인다. 인덱스 조건식도 같은 모양이어야 하므로,
    마이그레이션에는 손으로 적지 말고 이 함수가 만드는 아래 SQL 을 그대로 붙인다::

        coalesce(CAST(((external_order_links.triage_state -> 'fulfillment')
                       ->> 'dispatched_at') AS VARCHAR), '') = ''
        AND coalesce(CAST(((external_order_links.raw_snapshot -> 'delivery')
                       ->> 'sendDate') AS VARCHAR), '') = ''

    :func:`extract_delivery` 는 맨 위에 ``delivery`` 가 없으면 ``productOrder.delivery`` 와
    ``order.delivery`` 까지 찾지만 이 SQL 은 맨 위만 본다. 수집할 때 맨 위에 저장하므로 실제
    자료에서는 결과가 같다.

    발송 전인지를 SQL 로 가리는 곳은 모두 이 함수를 쓴다. 같은 조건을 두 벌 두면 화면마다
    다른 수를 말하게 된다.

    Returns:
        SQLAlchemy 조건식(두 조건을 ``and_`` 로 묶은 것).
    """
    ours = ExternalOrderLink.triage_state["fulfillment"]["dispatched_at"].as_string()
    naver = ExternalOrderLink.raw_snapshot["delivery"]["sendDate"].as_string()
    return and_(func.coalesce(ours, "") == "", func.coalesce(naver, "") == "")


@dataclass
class BulkDispatchTarget:
    """한꺼번에 발송할 대상인 집 한 곳.

    Attributes:
        link_id: 대표 연결 줄 id. :func:`fulfillment.dispatch_order` 는 집 안의 어느 줄을 받아도
            같은 집 전체를 찾으므로 무엇을 골라도 결과는 같다. 늘 같은 값이 나오게 가장 작은 id 를 쓴다.
        household: :func:`fulfillment.household_key` 결과(주문번호 · 전화 · 주소).
        external_order_no: 네이버 주문번호. 화면에 보이고 줄을 묶는 데 쓴다.
        link_ids: 집에 속한 연결 줄 id 전체.
        pending_link_ids: 그 가운데 아직 발송 전인 id. 우리 표식도 네이버 발송 기록도 없는 줄이다.
        sendable_link_ids: ``pending_link_ids`` 가운데 실제로 네이버로 나갈 id. 클레임이 걸린 줄과
            우리가 부분 취소한 줄은 뺀다. 화면이 말하는 수와 서버의
            :func:`fulfillment.dispatch_order` 가 보내는 ``todo`` 의 수가 같아야 한다.
        claim_excluded_link_ids: 클레임 때문에 뺀 id. 화면이 "N건은 빼고 보냅니다"라고 말할 때 쓴다.
        sent_link_ids: 이미 발송된 id. 우리가 보낸 것과 사람이 판매자센터에서 보낸 것을 함께 센다.
            우리 표식만 보면 판매자센터에서 보낸 집이 계속 남은 집으로 뜬다.
        sent_at: 그 집의 마지막 발송 시각(KST ``YYYY-MM-DD HH:MM``). 모르면 지어내지 않고 빈
            문자열로 둔다.
        sent_by_naver: 발송된 건이 모두 네이버 원본에만 기록돼 있는가. 참이면 사람이 판매자센터에서
            보낸 집이다. 우리가 보낸 것과 화면에서 갈라 말할 때 쓴다.
        failure_reason: 마지막 발송처리 실패 사유. 아직 보낼 것이 남은 집에만 채운다. 모두 나간 집의
            옛 실패 기록까지 띄우면 화면이 발송된 집을 실패했다고 말한다.
        state: ``"sent"``(다 나감) · ``"superseded"``(취소 확정 뒤 재결제한 집으로 나감) ·
            ``"failed"``(남았고 실패 기록 있음) · ``"blocked"``(남았고 지금 못 보냄) ·
            ``"pending"``(남았고 보낼 수 있음).
        all_canceled: 집의 상품주문이 모두 취소 · 반품으로 확정됐는가. 재결제한 집을 찾을 때 쓴다.
        superseded_by: 이 집을 대신해 실제로 나간 재결제한 집의 네이버 주문번호. 그런 집이 없으면
            비어 있다.
        superseded_at: 그 재결제한 집이 나간 시각(KST ``YYYY-MM-DD HH:MM``).
        order_ids: 이 집이 붙은 FOMS 주문 id. 아직 주문을 만들지 않았으면 비어 있다.
        customer_names: 붙은 주문의 고객 이름. 화면에서 집을 알아보게 하는 데만 쓴다.
        measurement_done: 붙은 주문이 모두 실측완료로 찍혀 있는가. 화면에 보이기만 하고 대상을
            거르지는 않는다. 방문이 취소됐거나 고객이 없던 집을 뺄지는 사람이 정한다.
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


def measurement_order_ids(session: Session, *, on_date: str) -> list[int]:
    """그날 실측 일정이 잡힌 주문 id. 실측 대시보드와 같은 조건으로 고른다.

    일정(``kind='measurement'``) · ``dashboard_active_filter`` · 대시보드의 주문 범위는 그대로 따른다.
    검색어 · 담당자 · 내 것만 보기 · 화면에 보일 최대 건수는 따르지 않는다. 화면에서 거른 것까지
    따르면 누가 눌렀느냐에 따라 나가는 주문이 달라진다.

    Args:
        session: DB 세션.
        on_date: KST 날짜 ``YYYY-MM-DD``. 일정 테이블에도 문자열로 들어 있다.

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


def links_of_day(session: Session, order_ids: list[int]) -> list[ExternalOrderLink]:
    """그날 대상 주문에 붙은 네이버 연결 줄을 발송 전과 발송 후 모두 읽는다.

    발송 전만 읽으면 "다 나갔다"와 "애초에 대상이 없었다"를 구별할 수 없다. 발송은 되돌릴 수
    없어서, 결과가 안 보이면 사람이 판매자센터를 다시 열어 확인하게 된다.

    네이버에서 온 주문인지는 ``order_id`` 로 붙은 연결 줄이 있는지만 본다.
    ``structured_data['source']`` 는 잘못 적힌 주문이 남아 있어 쓰지 않는다.

    Args:
        session: DB 세션.
        order_ids: 그날 대상 주문 id.

    Returns:
        연결 줄 목록. 받은 id 가 없으면 조회하지 않고 빈 목록을 준다.
    """
    if not order_ids:
        return []
    return (
        session.query(ExternalOrderLink)
        .filter(
            ExternalOrderLink.channel == CHANNEL,
            ExternalOrderLink.order_id.in_(order_ids),  # perf-ok: 당일 실측분을 한꺼번에 읽음
        )
        .order_by(ExternalOrderLink.id.asc())
        .all()
    )


def _naver_send_date(link: ExternalOrderLink) -> str:
    """네이버 원본에 적힌 발송 시각을 받은 글자 그대로 준다. 없으면 빈 문자열.

    :func:`fulfillment._naver_dispatched_at` 과 같은 자리를 읽는다(``extract_delivery``). 워커는 그
    값으로 이미 보낸 주문인지 가린다. 서로 다른 자리를 읽으면 여기서 보낼 수 있다고 고른 집을
    워커가 ``FulfillmentError`` 로 돌려보낸다.

    :func:`dispatch_pending_clause` 의 SQL 은 맨 위의 ``delivery`` 만 보지만 여기서는
    ``productOrder`` 와 ``order`` 아래까지 본다. 둘이 어긋나더라도 이쪽이 발송됨으로 더 넓게 세므로
    이미 보낸 것을 다시 보내지 않는다.

    Args:
        link: 연결 줄 한 건.

    Returns:
        ``delivery.sendDate`` 의 글자(앞뒤 빈칸은 뗀다).
    """
    return str(extract_delivery(link.raw_snapshot or {}).get("send_date") or "").strip()


def is_dispatched(link: ExternalOrderLink) -> bool:
    """이 상품주문을 이미 발송처리했는가.

    우리 표식(``triage_state.fulfillment.dispatched_at``)과 네이버 원본(``delivery.sendDate``)을 모두
    본다. 네이버 원본을 빼면 사람이 판매자센터에서 보낸 집이 계속 남은 집으로 뜬다.

    워커가 쓰는 :func:`fulfillment.is_dispatch_pending` 의 답을 그대로 뒤집는다. 조건을 따로 짜면
    여기서 보낼 수 있다고 고른 집을 워커가 ``FulfillmentError`` 로 돌려보낸다.

    Args:
        link: 연결 줄 한 건.

    Returns:
        둘 중 하나라도 있으면 True.
    """

    return not is_dispatch_pending(link)


def sent_stamp(link: ExternalOrderLink) -> tuple[str, bool]:
    """발송된 연결 줄 한 건의 발송 시각과, 그 시각이 네이버 원본에서만 온 것인지를 준다.

    Args:
        link: 이미 발송된 연결 줄.

    Returns:
        ``(KST 'YYYY-MM-DD HH:MM' 문자열, 네이버 원본에서만 온 값인가)``.
        시각을 못 읽으면 지어내지 않고 빈 문자열을 준다.
    """

    ours = str(_fulfillment_state(link).get("dispatched_at") or "").strip()
    raw = ours or _naver_send_date(link)
    text = (format_datetime_kst(raw, "%Y-%m-%d %H:%M") or "") if raw else ""
    return text, not ours


def dispatch_failure(link: ExternalOrderLink) -> str:
    """이 연결 줄에 남은 발송처리 실패 사유. 다른 작업의 실패는 세지 않는다.

    ``last_error_action`` 을 안 보면 발주확인 실패가 발송 실패 줄에 뜬다. 화면의
    '실패한 집만 다시 시도' 가 같은 값을 보고 작업을 고른다.

    Args:
        link: 연결 줄 한 건.

    Returns:
        사유 문장. 없으면 ``""``.
    """
    state = _fulfillment_state(link)
    if str(state.get("last_error_action") or "").strip() != "dispatch":
        return ""
    return str(state.get("last_error") or "").strip()


def expand_households(
    session: Session, candidates: list[ExternalOrderLink]
) -> list[ExternalOrderLink]:
    """후보 연결 줄이 속한 집 전체를 한 번에 읽는다.

    :func:`fulfillment._links_of_group` 을 줄마다 부르면 집 수만큼 조회가 늘어난다. 그래서 먼저
    주문번호(``external_order_no``)로 한 번에 읽는다. 같은 집인지는 받은 쪽이
    :func:`household_key` 로 다시 가린다.

    Args:
        session: DB 세션.
        candidates: 후보 연결 줄.

    Returns:
        후보와 네이버 주문번호가 같은 연결 줄 전체(후보 포함).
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
                ExternalOrderLink.external_order_no.in_(sorted(order_nos)),  # perf-ok: 주문번호로 한꺼번에 읽음
            )
            .order_by(ExternalOrderLink.id.asc())
            .all()
        )
        seen = {row.id for row in rows}
        rows.extend(row for row in candidates if row.id not in seen)
    return rows


def blocking_reason(links: list[ExternalOrderLink]) -> str:
    """집이 지금 발송처리를 못 받는 사유. 없으면 빈 문자열.

    :func:`fulfillment.dispatch_order` 가 막는 것과 같은 차례로 본다. 먼저 걸린 것이 답이다.
    클레임은 집 전부에 걸렸을 때만 사유로 낸다. 일부만 걸렸으면 남은 상품주문은 보낼 수 있다.

    집 단위 취소 표식(:func:`fulfillment.cancel_locks_household_state`)과 취소 실패 기록은
    ``links`` 전체에서 찾고, 하나라도 있으면 집을 막는다. 수집 상태와 발주확인은 클레임이 걸린 줄과
    부분 취소한 줄을 뺀 나머지만 본다. 서버의 ``dispatch_order`` 도 그 줄들을 빼고 보내기 때문이다.

    Args:
        links: 집 전체 연결 줄.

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
    """발송 전에 발주확인부터 해야 하면 그 사유를 준다. 아니면 빈 문자열.

    집 전체가 :data:`fulfillment.CLOSE_NOW_RELATIONS` 에 들면(``close_now``) 발주확인 없이 발송한다.
    주문에 붙인 뒤에 수집된 상품주문은 ``NEW`` 로 들어와 한 집에 관계가 섞일 수 있다. 그래서
    ``any()`` 가 아니라 ``all()`` 로 보아 그런 줄이 발주확인 없이 나가지 않게 한다.
    ``close_now`` 는 ``scope`` 가 아니라 늘 집 전체(``links``)로 가린다.

    Args:
        links: 집 전체 연결 줄.
        scope: 발주확인 전인 줄을 셀 목록. None 이면 집 전체를 센다. 클레임이나 부분 취소로 빠진
            줄은 발주확인이 끝날 일이 없으므로, 부르는 쪽이 그 줄을 뺀 나머지를 준다.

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
    """이 연결 줄이 발주확인 전인가.

    Args:
        link: 연결 줄 한 건.

    Returns:
        우리 표식에도 원본의 ``placeOrderStatus`` 에도 발주확인을 했다는 기록이 없으면 True.
    """
    if _fulfillment_state(link).get("place_confirmed_at"):
        return False
    return (link.place_order_status or "").strip().upper() != "OK"


def _fulfillment_state(link: ExternalOrderLink) -> dict[str, Any]:
    """``triage_state.fulfillment`` 를 dict 로 꺼낸다(없으면 빈 dict).

    Args:
        link: 연결 줄 한 건.

    Returns:
        발송처리 표식 dict.
    """
    return ((link.triage_state or {}).get("fulfillment") or {})


def order_display(session: Session, order_ids: set[int]) -> dict[int, tuple[str, bool]]:
    """대상 주문에서 화면에 보일 값을 한 번에 읽는다. 주문마다 따로 조회하지 않는다.

    Args:
        session: DB 세션.
        order_ids: 대상 주문 id 전체.

    Returns:
        ``{order_id: (고객명, 실측완료)}``. 받은 id 가 없으면 조회하지 않고 빈 dict 를 준다.
    """
    if not order_ids:
        return {}
    rows = (
        session.query(Order.id, Order.customer_name, Order.measurement_completed)
        .filter(Order.id.in_(sorted(order_ids)))  # perf-ok: 당일 대상을 한꺼번에 읽음
        .all()
    )
    return {int(row[0]): (str(row[1] or ""), bool(row[2])) for row in rows}
