"""살아 있는 집을 모두 다시 읽는 일의 대상 · 걸리는 시간 · 진행."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.service.claim_notify import STATE_KEY
from foms.areas.naver.service.claim_phase import CLAIM_PHASES, CLAIM_PHASE_DONE
from foms.areas.naver.service.claim_refresh import _is_recent_refresh
from foms.areas.naver.service.constants import CHANNEL
from foms.services.datetime_kst import now_utc_naive, to_utc_naive
from models import ExternalOrderLink, SecurityLog, User

#: 한 번의 **전체 다시 읽기**가 큐에 넣을 최대 집 수(NVREPAY-03). 넘으면 최신 집부터
#: 자르고 **잘랐다고 말한다** — 조용한 절단은 "전부 읽었다"로 읽힌다. 운영 실측
#: 2026-08-30 기준 전체 58집이라 지금은 캡에 닿지 않는다.
REFRESH_ALL_LIMIT = 200

#: 다시 읽어도 값이 안 바뀌는 **종결** 상품주문 상태(네이버 ``productOrderStatus``).
#: ``PURCHASE_DECIDED``(구매확정)까지 넣는 이유: 구매확정은 클레임 창이 닫혔다는 **네이버
#: 쪽 사실**이다. "수집 후 N일" 같은 나이 기준을 쓰지 않는 이유도 같다 — 나이는 추측이고,
#: 자사 배송·시공이라 ``DELIVERING`` 으로 몇 달을 끄는 집이 정상으로 존재한다(운영 실측
#: 2026-08-30: 58집 중 DELIVERING 23집). 나이로 자르면 그 집들의 진짜 취소를 놓친다.
TERMINAL_ORDER_STATUSES = frozenset({"CANCELED", "RETURNED", "PURCHASE_DECIDED"})

#: 같은 집을 이 시간 안에 두 번 읽지 않는다. 화면이 끝을 안 말하던 시절 사용자가 28초
#: 간격으로 두 번 눌렀고(운영 2026-08-30 04:20:13·04:20:41) 두 번째는 통째로 낭비였다.
REFRESH_ALL_COOLDOWN_SECONDS = 600

#: 감사 원장에서 **전체 다시 읽기 요청**을 찾는 태그. 요청을 쓰는 쪽(라우트)과 읽는 쪽
#: (:func:`running_refresh_all`)이 같은 문자열을 봐야 하므로 상수로 둔다 — 한쪽만 바뀌면
#: 진행 표시가 조용히 빈손이 되고, 그건 "아무도 안 눌렀다"로 읽힌다.
REFRESH_ALL_AUDIT_ACTION = "NAVER_INGEST_REFRESH_ALL_ENQUEUE"

#: 요청 하나를 **지금 돌고 있다**고 볼 창(초). 누른 사람 화면의 폴링 마감
#: (``REFRESH_POLL_TIMEOUT_MS`` = 300000)과 같은 값이다. 두 값을 갈라 두면 한쪽 화면만
#: 영원히 `다시 읽는 중` 으로 남는다.
REFRESH_ALL_RUN_WINDOW_SECONDS = 300

#: 집 하나를 다시 읽는 데 걸리는 시간(초) — 추정이 아니라 **실측**이다.
#: ``claim_sync.refreshed_at`` 스탬프 분포로 쟀다: 운영 45집 42.3초(집당 0.94s, 2026-08-30
#: 23:25 요청), 스테이징 85집 81.7초(집당 0.97s, 2026-08-30 07:13 요청). 두 환경의 기울기가
#: 같고 스탬프가 등간격이라(운영 45집 구간 11·22·32·42초) 집 수에 선형으로 본다.
REFRESH_ALL_SECONDS_PER_HOUSE = 1.0

#: 느린 쪽 실측(초/집). 워커 동시성이 1이라 앞에 다른 일이 서 있으면 그만큼 통째로 밀린다
#: (운영 2026-08-30 04:20 연타 실측: 첫 스탬프가 요청 +40.5초·+69.0초). 사람에게 말하는
#: 시간이 **범위**여야 하는 이유다 — 한 값으로 말하면 밀린 날 화면이 거짓말한 게 된다.
REFRESH_ALL_SECONDS_PER_HOUSE_SLOW = 2.0


def refresh_all_eta_text(count: int) -> str:
    """집 ``count`` 개를 다시 읽는 데 걸릴 시간을 사람이 읽는 한 마디로 (NVREPAY-05 T2).

    왜 필요한가: 버튼은 몇 집인지만 말하고 **얼마나 걸리는지**는 말하지 않았다. 사람은
    그 침묵을 "곧 끝난다"로 읽고, 1분이 지나면 멈춘 걸로 읽는다(2026-08-30 운영에서 28초
    만에 다시 눌린 사건의 절반은 이 침묵이었다).

    한 값이 아니라 **범위**로 말한다. 처리 속도 자체는 두 환경에서 거의 같지만
    (:data:`REFRESH_ALL_SECONDS_PER_HOUSE`), 워커가 하나뿐이라 앞선 작업이 있으면 시작이
    통째로 밀린다(:data:`REFRESH_ALL_SECONDS_PER_HOUSE_SLOW`). 한 값으로 말하면 밀린 날
    화면이 거짓말한 것이 된다.

    Args:
        count: 다시 읽을 집 수.

    Returns:
        ``"약 1~2분"`` 같은 한 마디. 셀 게 없으면 빈 문자열(화면이 아무 말도 안 한다).
    """
    if count <= 0:
        return ""
    low_seconds = count * REFRESH_ALL_SECONDS_PER_HOUSE
    high_seconds = count * REFRESH_ALL_SECONDS_PER_HOUSE_SLOW
    if high_seconds < 60:
        return "약 1분 안"
    # 올림으로 말한다 — 남는 시간은 사람이 견디지만 모자란 예고는 또 "멈췄나" 가 된다.
    low_minutes = max(1, int(-(-low_seconds // 60)))
    high_minutes = int(-(-high_seconds // 60))
    if high_minutes <= low_minutes:
        return f"약 {low_minutes}분"
    return f"약 {low_minutes}~{high_minutes}분"


def refreshed_household_counts(
    session: Session, since: datetime, *,
    order_nos: Optional[list[str]] = None,
) -> tuple[int, int]:
    """``since`` 이후 다시 읽힌 집을 센다 — 진행 표시 두 곳의 **하나뿐인** 판정.

    끝난 집의 정의는 하나다: 그 집의 상품주문이 **전부** ``since`` 이후에 다시 읽혔다.
    대표 링크 하나만 보면 안 되는 이유는 워커가 형제 상품주문을 같이 읽고 스탬프도
    형제마다 찍기 때문이고, 값이 없거나 깨진 스탬프를 **안 읽은 것**으로 세는 이유는
    진행 표시가 실제보다 앞서 가면 사람이 낡은 화면을 최신으로 믿기 때문이다.

    Args:
        session: DB 세션.
        since: 요청이 큐에 들어간 시각(UTC naive).
        order_nos: 셀 집(주문번호) 목록. ``None`` 이면 수집된 네이버 집 **전부**를 센다
            (남이 누른 요청은 어떤 집을 넣었는지 화면이 모르기 때문 — T1).

    Returns:
        ``(끝난 집, 센 집)``.
    """
    refreshed_at = ExternalOrderLink.triage_state[STATE_KEY]["refreshed_at"].as_string()
    query = (session.query(ExternalOrderLink.external_order_no, refreshed_at)
             .filter(ExternalOrderLink.channel == CHANNEL,
                     ExternalOrderLink.external_order_no.isnot(None)))
    if order_nos is not None:
        if not order_nos:
            return 0, 0
        query = query.filter(ExternalOrderLink.external_order_no.in_(order_nos))
    rows = query.all()  # perf-ok: 링크 단위 스칼라 투영(운영 200행), 관리자 전용 폴링

    done_by_house: dict[str, bool] = {}
    for order_no, stamp in rows:
        key = str(order_no)
        done_by_house[key] = done_by_house.get(key, True) and _refreshed_since(stamp, since)
    return sum(1 for value in done_by_house.values() if value), len(done_by_house)


def _refreshed_since(stamp: Optional[str], since: datetime) -> bool:
    """이 상품주문이 ``since`` 이후에 다시 읽혔는가.

    값이 없거나 깨졌으면 **아직 안 읽은 것**으로 본다 — 진행 표시가 실제보다 앞서 가면
    사람이 낡은 화면을 최신으로 믿는다.

    Args:
        stamp: ``claim_sync.refreshed_at`` 문자열(ISO) 또는 ``None``.
        since: 요청이 큐에 들어간 시각.

    Returns:
        ``since`` 이후에 읽혔으면 True.
    """
    if not stamp:
        return False
    try:
        parsed = datetime.fromisoformat(str(stamp))
    except (TypeError, ValueError):
        return False
    parsed = to_utc_naive(parsed)
    return parsed >= since


def running_refresh_all(
    session: Session, *, now: Optional[datetime] = None,
) -> Optional[dict[str, Any]]:
    """**지금 누가 전체 다시 읽기를 돌리고 있나** — 누구의 브라우저에서든 (NVREPAY-05 T1).

    왜 필요한가: 진행 표시는 누른 브라우저 안에만 있었다. 다른 관리자가 같은 목록을 열면
    돌고 있는 중인데도 `다시 읽기 45주문` 이라 적혀 있고, 그래서 또 누른다 — 2026-08-30
    운영에서 한 사람이 28초 만에 두 번 눌러 낭비된 것과 **같은 낭비를 두 사람이** 낸다.

    **새 상태 저장소를 만들지 않는다.** 요청은 이미 감사 원장에 남고(누가·언제·몇 집),
    처리 진행은 워커가 찍는 ``claim_sync.refreshed_at`` 가 이미 말한다. 둘을 붙이면
    "누가 언제 눌렀고 어디까지 왔나"가 나온다. 판정도 누른 사람 화면과 같은 함수
    (:func:`refreshed_household_counts`)를 쓴다 — 두 벌이면 조용히 갈린다.

    끝난 집 수는 요청이 넣은 집 수를 **넘지 않게 자른다**. 어떤 집을 넣었는지는 감사 행에
    없어서 수집된 집 전부를 세는데, 그 사이 단건 `다시 읽기` 나 자동 스윕이 찍은 스탬프가
    섞이면 진행이 100%를 넘을 수 있다.

    Args:
        session: DB 세션.
        now: 지금 시각(테스트 주입). 생략하면 UTC naive 현재.

    Returns:
        돌고 있으면 ``{"actor", "started_at", "elapsed_seconds", "total", "done",
        "pending", "eta"}``. 아무도 안 돌리고 있거나(창 밖) 이미 끝났으면 ``None``.
    """
    stamp = now or now_utc_naive()
    window_start = stamp - timedelta(seconds=REFRESH_ALL_RUN_WINDOW_SECONDS)
    row = (session.query(SecurityLog.timestamp, SecurityLog.user_id, SecurityLog.detail)
           .filter(SecurityLog.action == REFRESH_ALL_AUDIT_ACTION,
                   SecurityLog.timestamp >= window_start,
                   SecurityLog.timestamp <= stamp)
           .order_by(SecurityLog.timestamp.desc(), SecurityLog.id.desc())
           .first())  # perf-ok: (timestamp, id) 인덱스 + 창 5분
    if row is None:
        return None
    started_at, user_id, detail = row
    total = _audit_queued_count(detail)
    if total <= 0:
        # 대상 0으로 끝난 요청(쿨다운)은 돌고 있는 게 아니다.
        return None

    done = min(refreshed_household_counts(session, started_at)[0], total)
    if done >= total:
        return None
    return {"actor": _actor_name(session, user_id),
            "started_at": started_at.isoformat(),
            "elapsed_seconds": max(0, int((stamp - started_at).total_seconds())),
            "total": total, "done": done, "pending": total - done,
            "eta": refresh_all_eta_text(total)}


def _audit_queued_count(detail: Any) -> int:
    """감사 행의 ``detail`` 에서 큐에 넣은 집 수를 꺼낸다.

    ``detail`` 은 JSONB 라 보통 dict 로 오지만, 상한을 넘겨 잘린 행
    (:func:`audit_writer.normalize_security_detail`)은 ``{"truncated": True}`` 다.
    모양이 다르면 **0** 을 준다 — 모르는 요청을 진행 중이라고 그리지 않는다.

    Args:
        detail: 감사 행의 ``detail`` 값.

    Returns:
        큐에 넣은 집 수(모르면 0).
    """
    if not isinstance(detail, dict):
        return 0
    try:
        return max(0, int(detail.get("queued") or 0))
    except (TypeError, ValueError):
        return 0


def _actor_name(session: Session, user_id: Optional[int]) -> str:
    """요청을 누른 사람 이름. 모르면 빈 문자열(화면이 `다른 관리자` 라고 말한다).

    감사 행에 행위자가 없던 시절(2026-08-31 이전 요청)의 행도 그대로 읽힌다 — 이름이
    없다고 진행 표시를 통째로 접으면 그게 더 나쁘다.

    Args:
        session: DB 세션.
        user_id: 감사 행의 행위자 id(없으면 ``None``).

    Returns:
        사용자 이름 또는 빈 문자열.
    """
    if not user_id:
        return ""
    name = session.query(User.name).filter(User.id == int(user_id)).scalar()
    return str(name or "")


def _is_terminal_link(claim_status: str, order_status: str) -> bool:
    """이 상품주문이 **더 변하지 않는 자리**에 있는가 — 두 축 중 하나라도 종결이면 True.

    두 축을 함께 보는 이유: ``claimStatus`` 는 클레임이 걸린 건에만 있고
    ``productOrderStatus`` 는 클레임 없이 끝난 건(구매확정)까지 말한다. 한 축만 보면
    각각 반대쪽을 통째로 놓친다.

    **모르는 값은 종결이 아니다.** :data:`mapping.CLAIM_PHASES` 규율과 같다 — 모르면
    읽는 쪽으로 기운다(헛읽기는 조회 한 번, 못 읽으면 취소를 놓친다).

    Args:
        claim_status: 스냅샷 동기화가 남긴 ``claim_sync.last_status``.
        order_status: 스냅샷의 ``productOrderStatus``.

    Returns:
        종결이면 True.
    """

    if CLAIM_PHASES.get((claim_status or "").strip().upper()) == CLAIM_PHASE_DONE:
        return True
    return (order_status or "").strip().upper() in TERMINAL_ORDER_STATUSES


def refreshable_household_link_ids(
    session: Session, *,
    limit: int = REFRESH_ALL_LIMIT,
    now: Optional[datetime] = None,
) -> tuple[list[int], int, dict[str, int]]:
    """**다시 읽을 값어치가 있는 집**의 대표 링크 id 를 최신 순으로 준다 (NVREPAY-03).

    `다시 읽기` 는 집 1건짜리라 담당자가 그 집 pane 에 서 있어야 누른다. 그런데 자동
    스윕은 네이버가 **변경 이벤트를 준 건만** 다시 읽으므로(:func:`refresh_claims`),
    이벤트가 안 오는 집은 자동 경로로 영영 안 갱신된다. 화면 전체를 한 번에 최신화하는
    자리가 없어서, 사람이 "지금 이 목록이 진짜인가"를 확인할 방법이 목록을 하나씩 여는
    것뿐이었다.

    집 대표는 **가장 작은 링크 id** 하나면 된다 — :func:`refresh_household` 가 그 링크가
    속한 집 전체(형제 상품주문 전부)를 다시 읽기 때문이다. 집을 주문번호
    (``external_order_no``)로 묶는 규칙은 화면 목록과 같다.

    **집 전부를 읽지는 않는다**(2026-08-30 사용자 지적). 두 가지를 뺀다:

    * **종결** — 집의 **모든** 상품주문이 :func:`_is_terminal_link` 인 집. 다시 읽어도
      값이 안 바뀐다(운영 실측 58집 중 12집). 하나라도 살아 있으면 **읽는다** — 분할
      취소된 집에서 남은 건의 취소를 놓치지 않으려는 방향이다.
    * **쿨다운** — 집의 모든 상품주문을 :data:`REFRESH_ALL_COOLDOWN_SECONDS` 안에 이미
      읽었을 때. 연타가 같은 조회를 곱하는 것을 막는다.

    뺀 수는 **말해야 한다** — 조용히 줄이면 화면의 "전체"가 거짓이 된다.

    Args:
        session: DB 세션.
        limit: 돌려줄 최대 집 수.
        now: 쿨다운 기준 시각(테스트 주입). 생략하면 지금(UTC naive).

    Returns:
        ``(대표 link_id 목록, 대상 집 수, 뺀 수)``. 대상 집 수는 **제외를 거친 뒤**의
        수라 화면 라벨이 그대로 쓸 수 있고, 목록은 ``limit`` 에서 잘렸을 수 있다.
        뺀 수는 ``{"done": 종결로 뺀 집, "recent": 쿨다운으로 뺀 집}``.
    """
    stamp = now or now_utc_naive()
    cutoff = stamp - timedelta(seconds=REFRESH_ALL_COOLDOWN_SECONDS)

    # **`raw_snapshot` 을 건드리지 않는다**(NVMIRROR-01). 스칼라만 뽑아도 그 컬럼을 읽는 순간
    # 행마다 TOAST 를 한 번 더 읽는다 — 운영 실측(2,388행)에서 같은 스캔이 버퍼 14,736·50.5ms
    # 대 249·0.95ms 였다. 상태는 사본 컬럼에서, 클레임·갱신 시각은 `triage_state`(평균 280
    # bytes, 본체에 들어간다)에서 읽는다.
    order_status = ExternalOrderLink.product_order_status
    claim_status = ExternalOrderLink.triage_state[STATE_KEY]["last_status"].as_string()
    refreshed_at = ExternalOrderLink.triage_state[STATE_KEY]["refreshed_at"].as_string()

    rows = (session.query(ExternalOrderLink.id,
                          ExternalOrderLink.external_order_no,
                          ExternalOrderLink.created_at,
                          order_status, claim_status, refreshed_at)
            .filter(ExternalOrderLink.channel == CHANNEL,
                    ExternalOrderLink.external_order_no.isnot(None))
            .all())  # perf-ok: 사본 컬럼 스칼라 투영(TOAST 접근 없음), 관리자 전용 조작 경로

    # 사본이 NULL 인 행(백필 전)만 스냅샷에서 읽는다. 빈 문자열은 "값 없음" 이라 폴백하지
    # 않는다 — 그 구분이 없으면 백필 뒤에도 상태 없는 행이 스냅샷을 다시 읽는다.
    stale_ids = [int(link_id) for link_id, _no, _at, status, _c, _r in rows if status is None]
    stale_status: dict[int, str] = {}
    if stale_ids:
        nested = ExternalOrderLink.raw_snapshot["productOrder"]["productOrderStatus"].as_string()
        flat = ExternalOrderLink.raw_snapshot["productOrderStatus"].as_string()
        stale_status = {
            int(link_id): (nested_st or flat_st or "")
            for link_id, nested_st, flat_st in session.query(
                ExternalOrderLink.id, nested, flat)
            .filter(ExternalOrderLink.id.in_(stale_ids))  # perf-ok: 백필 전 행만
            .all()
        }

    households: dict[str, dict[str, Any]] = {}
    for link_id, order_no, created_at, order_st, claim_st, seen_at in rows:
        order_st = stale_status.get(int(link_id), "") if order_st is None else order_st
        house = households.setdefault(str(order_no), {
            "link_id": int(link_id), "seen_at": created_at,
            "all_terminal": True, "all_recent": True,
        })
        house["link_id"] = min(house["link_id"], int(link_id))
        if created_at is not None and (house["seen_at"] is None or created_at > house["seen_at"]):
            house["seen_at"] = created_at
        if not _is_terminal_link(claim_st, order_st):
            house["all_terminal"] = False
        if not _is_recent_refresh(seen_at, cutoff):
            house["all_recent"] = False

    skipped = {"done": 0, "recent": 0}
    live: list[dict[str, Any]] = []
    for house in households.values():
        if house["all_terminal"]:
            skipped["done"] += 1
        elif house["all_recent"]:
            skipped["recent"] += 1
        else:
            live.append(house)

    ordered = sorted(live, key=lambda h: (h["seen_at"] is not None, h["seen_at"]), reverse=True)
    return [int(h["link_id"]) for h in ordered[:limit]], len(live), skipped
