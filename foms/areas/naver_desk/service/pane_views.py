"""워크벤치 위쪽 띠와 옆 창에 보일 값을 만든다."""

from __future__ import annotations

import logging

from typing import Any, Optional

from flask import url_for
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.naver.service.dispatch_preview import build_preview
from foms.areas.naver.service.ghost_orders import find_ghost_orders, find_partial_claim_orders
from foms.areas.naver.service.order_discard import attach_repay_candidates, judge_order_discard
from foms.areas.naver.service.origin_facts import origin_facts, pending_origin_cleanup
from foms.areas.naver.service.refresh_all import (
    refresh_all_eta_text,
    refreshable_household_link_ids,
    running_refresh_all,
)
from foms.areas.naver.service.run_view import _dispatch_time_text
from foms.areas.naver.service.watermark import read_state
from foms.areas.naver_desk.queries.counts import _history_group_key
from foms.areas.naver_desk.routes.viewer import _request_role
from foms.services.datetime_kst import format_datetime_kst, get_today_kst
from foms.services.orders.soft_delete import read_order_trash
from models import ExternalOrderLink, Order

logger = logging.getLogger("foms.web.admin.naver_ingest")


def _ghost_view(db) -> dict[str, Any]:
    """유령 주문 띠 데이터 (R-2 · 2026-08-25).

    네이버 결제가 **전부 취소**됐는데 살아 있는 ERP 주문이다. 지금까지 이 사실을 말하는
    화면이 하나도 없어서 스테이징에 3건이 아무에게도 안 보인 채 남아 있었다.

    Args:
        db: 요청 스코프 DB 세션.

    Returns:
        ``{"count": n, "rows": [...]}``. 조회가 실패해도 화면을 죽이지 않는다 —
        띠는 보조 정보고, 이게 목록을 막으면 본업이 멈춘다.
    """

    try:
        ghosts = find_ghost_orders(db)
        attach_repay_candidates(db, ghosts)
        return ghosts
    except SQLAlchemyError as exc:  # 보조 정보라 흐름을 막지 않는다(failopen — 로그로 남긴다)
        logger.warning("[NAVER] 유령 주문 조회 실패(띠 생략): %s", exc, exc_info=True)
        return {"count": 0, "rows": []}


def _partial_claim_view(db) -> dict[str, Any]:
    """부분 취소 띠 데이터 (2026-09-21).

    집 하나가 통째로 취소·반품됐는데 **살아 있는 집이 남은** 주문이다. 유령 띠는 그런
    주문을 일부러 뺀다(부분 취소는 정상 진행 중일 수 있다) — 그 제외가 운영 #5268
    (김현정)의 본품 반품 5건을 화면 어디에도 안 보이게 만들었다. 판정은
    :func:`ghost_orders.find_partial_claim_orders` 한 곳에만 둔다.

    Args:
        db: 요청 스코프 DB 세션.

    Returns:
        ``{"count": n, "rows": [...]}``. 유령 띠와 같은 규율로 **실패해도 화면을 죽이지
        않는다**(failopen — 로그로 남긴다).
    """

    try:
        return find_partial_claim_orders(db)
    except SQLAlchemyError as exc:  # 보조 정보라 흐름을 막지 않는다(failopen — 로그로 남긴다)
        logger.warning("[NAVER] 부분 취소 조회 실패(띠 생략): %s", exc, exc_info=True)
        return {"count": 0, "rows": []}


def _origin_cleanup_view(db) -> dict[str, Any]:
    """재결제 뒤 **정리 안 된 옛 네이버 주문** 띠 데이터 (NVREPAY-02).

    관계 블록(:func:`_origin_view`)은 그 주문 pane 을 연 사람에게만 말한다. 그런데 옛
    주문을 취소·반품하지 않으면 고객 돈이 두 번 묶이고 옛 주문은 네이버에서 그대로 돈다.
    **아무도 pane 을 안 열면 아무도 모른다** — 그 수를 목록 화면이 늘 말하게 하는 자리다.

    Args:
        db: 요청 스코프 DB 세션.

    Returns:
        ``{"count", "rows", "truncated"}``. 유령 띠와 같은 규율로 **실패해도 화면을
        죽이지 않는다**(failopen — 로그로 남긴다). 이게 목록을 막으면 본업이 멈춘다.
    """

    try:
        view = pending_origin_cleanup(db)
        for row in view.get("rows") or []:
            # ``read_at`` 은 naive UTC ISO 다. 그대로 찍으면 화면이 **9시간 전**을
            # 말한다(2026-09-22 사용자 보고: 오후 1시 22분인데 `04:18`). pane 의 같은
            # 값(:func:`_origin_view` 의 ``read_at_text``)과 한 함수를 쓴다.
            row["read_at_text"] = _dispatch_time_text(row.get("read_at"))
        return view
    except SQLAlchemyError as exc:  # 보조 정보라 흐름을 막지 않는다(failopen — 로그로 남긴다)
        logger.warning("[NAVER] 옛 주문 정리 대기 조회 실패(띠 생략): %s", exc, exc_info=True)
        return {"count": 0, "rows": [], "truncated": False}


def _bulk_dispatch_view(db) -> dict[str, Any]:
    """**오늘 실측한 네이버 건** 띠가 말할 값 (NAVER-BULKDISPATCH-01 T2) — 읽기 전용.

    아직 버튼이 없다. 이 띠의 일은 "5시에 무엇이 나갈 것인가"를 **미리 보여주는 것**이다.

    조립은 :func:`bulk_dispatch.build_preview` 가 한다 — 실측 대시보드의 같은 띠와 **한
    함수를 공유**한다. 화면마다 따로 세면 두 화면이 다른 수를 말한다.

    Args:
        db: 요청 스코프 DB 세션.

    Returns:
        ``{"date", "count", "eligible", "blocked", "rows"}``.
    """

    # 워크벤치는 언제나 오늘만 본다 — 실행 버튼이 열려도 되는 날이라는 뜻이다.
    return {**build_preview(db, on_date=get_today_kst().strftime("%Y-%m-%d")),
            "is_today": True}


def _refresh_all_view(db) -> dict[str, Any]:
    """**전체 다시 읽기** 버튼이 말할 집 수 (NVREPAY-03).

    ADMIN 화면 조작이라 여기서만 센다 — STAFF·MANAGER 에게는 버튼 자체가 없다
    (수집 운영 조작은 '지금 수집'과 같은 기준).

    Args:
        db: 요청 스코프 DB 세션.

    Returns:
        ``{"count": 대상 집 수, "skipped_done": 종결로 뺀 집, "skipped_recent":
        쿨다운으로 뺀 집, "eta": 걸릴 시간 한 마디}``. ``count`` 는 **제외를 거친 뒤**의
        수라 버튼이 그대로 쓴다 — "전체"라 적고 덜 읽으면 그게 조용한 절단이다.
        ``eta`` 는 툴팁·모달·라벨이 **같은 값**을 말하도록 서버에서 한 번만 만든다
        (NVREPAY-05 T2 — 세 자리가 따로 계산하면 같은 화면이 세 말을 한다).
        실패해도 화면을 죽이지 않는다(버튼만 빠진다).
    """

    try:
        _link_ids, total, skipped = refreshable_household_link_ids(db)
        return {"count": int(total),
                "skipped_done": int(skipped.get("done", 0)),
                "skipped_recent": int(skipped.get("recent", 0)),
                "eta": refresh_all_eta_text(int(total))}
    except SQLAlchemyError as exc:  # 보조 정보라 흐름을 막지 않는다(failopen — 로그로 남긴다)
        logger.warning("[NAVER] 전체 다시 읽기 대상 조회 실패(버튼 생략): %s", exc, exc_info=True)
        return {"count": 0, "skipped_done": 0, "skipped_recent": 0, "eta": ""}


def _refresh_running_view(db) -> dict[str, Any]:
    """지금 **누가** 전체 다시 읽기를 돌리고 있나 (NVREPAY-05 T1).

    진행 표시가 누른 브라우저 안에만 있어서, 다른 관리자에게는 돌고 있는 중에도
    `다시 읽기 45주문` 으로 보였다 — 그래서 또 누른다. 감사 원장의 최근 요청과 워커
    스탬프만으로 세므로 새 저장소가 없다(:func:`claim_watch.running_refresh_all`).

    Args:
        db: 요청 스코프 DB 세션.

    Returns:
        돌고 있으면 ``{"running": True, "actor", "total", "done", "pending", "eta",
        "elapsed_seconds", "started_at"}``, 아니면 ``{"running": False}``. 실패해도
        화면을 죽이지 않는다(띠만 빠지고 버튼은 평소대로 보인다).
    """

    try:
        running = running_refresh_all(db)
    except SQLAlchemyError as exc:  # 보조 정보라 흐름을 막지 않는다(failopen — 로그로 남긴다)
        logger.warning("[NAVER] 전체 다시 읽기 진행 조회 실패(띠 생략): %s", exc, exc_info=True)
        return {"running": False}
    return {"running": True, **running} if running else {"running": False}


def _selected_offlist(link: Optional[ExternalOrderLink],
                      household: Optional[dict[str, Any]],
                      visible: Optional[list[dict[str, Any]]]) -> bool:
    """지금 상세에 연 집이 **왼쪽 목록에 없는** 집인가 (리뷰 M-3).

    ``?link_id=`` 는 목록 밖 집도 완전무장 상태로 연다 — 이력 탭의 `워크벤치` 링크가
    실제로 그 경로다(막으면 안 된다: 이력에서 찾은 집을 처리하러 가는 유일한 길이다).
    다만 화면이 그 사실을 말하지 않으면, 왼쪽에 없는 집에 불가역 버튼 4종이 열려 있는
    상태가 된다 — 사람은 "방금 누른 그 집" 을 목록에서 찾다가 다른 집을 누른다.

    판정은 **실제 목록 멤버십**으로 한다. 모집단 술어를 여기서 다시 구현하면
    (:func:`_work_groups` 의 원천 1·2 조건) 판정이 두 벌이 되어 조용히 갈린다 —
    v3 리뷰 H1 이 정확히 그 갈라짐에서 나왔다.

    Args:
        link: 상세에 띄운 링크(없으면 판정 불가 → False).
        household: 그 링크가 속한 집(:func:`_group_of_link` 결과).
        visible: 지금 화면에 그린 집 목록. ``None`` 이면 목록을 모르는 호출(pane
            프래그먼트)이라 판정하지 않는다 — 그 경로는 목록의 행을 눌러야 도달하므로
            **정의상 목록 안**이다.

    Returns:
        목록 밖 집이면 True.
    """
    if link is None or visible is None or household is None:
        return False
    # **집 단위**로 본다. 링크 id 로 비교하면 큐 모집단(COLLECTED|LINKED +
    # reviewed_at NULL)에 없는 형제(예: 매핑 실패로 PENDING_REVIEW 인 옵션 건)를 열었을 때
    # 그 집이 왼쪽에 멀쩡히 그려져 있는데도 "목록에 없는 집"이라고 말한다 — 왼쪽 행은
    # 심지어 aria-current 로 하이라이트까지 된다(2026-08-23 CEO 검수 높음-2).
    # 그러면 경고를 아무도 안 믿게 되고, 진짜 목록 밖 집에서 같은 문구가 흘러간다.
    house = set(household.get("link_ids") or [])
    return not any(house & set(group["link_ids"]) for group in visible)


def _origin_view(db, link: Optional[ExternalOrderLink],
                 household: Optional[dict[str, Any]]) -> dict[str, Any]:
    """붙어 있는 주문의 **옛 네이버 주문** 사실 — 관계 블록이 쓴다 (2026-08-28 NVREPAY-01).

    재결제로 붙인 뒤 담당자가 해야 할 다음 일은 **옛 주문을 네이버에서 취소(발송 전) 또는
    반품(발송 후)** 하는 것이다. 그런데 지금까지 화면은 붙이는 순간 옛 결제 정보를 통째로
    감췄다 — 그 정보가 `아직 안 붙은 집` 갈래에만 있었기 때문이다. 담당자는 판매자센터를
    따로 열어 주문번호로 찾아 들어가고 있었다.

    링크가 0건일 때 화면이 **"없습니다"라고 단정하지 않는** 이유는
    :func:`order_candidates.origin_facts` 의 docstring 과 설계서 §4.1 에 있다 — 수집이
    ``PAYED`` 만 가져오므로 첫 스윕 전에 이미 처리가 끝난 주문은 영영 안 들어오고,
    그 관측이 "정말 없음"과 똑같다.

    Args:
        db: 요청 스코프 DB 세션.
        link: pane 에 띄운 링크.
        household: 그 링크가 속한 집(:func:`_group_of_link` 결과).

    Returns:
        ``{link_count, claim_code, claim_label, alive_rows, stale_any, sweep}``.
        붙은 주문이 없으면 빈 값 — 템플릿은 관계 블록에서만 이걸 읽는다.
    """

    empty = {"link_count": 0, "claim_code": "", "claim_label": "",
             "alive_rows": [], "stale_any": False, "sweep": {},
             "claim_stamp": ""}
    if link is None or not link.order_id:
        return empty
    exclude = set(int(i) for i in ((household or {}).get("link_ids") or []))
    exclude.add(int(link.id))
    facts = origin_facts(db, link.order_id, exclude_link_ids=exclude,
                         since_at=link.created_at)
    for row in facts["alive_rows"]:
        row["read_at_text"] = _dispatch_time_text(row.get("read_at"))
        # 옛 집 pane 주소. 새 라우트가 아니라 **같은 트리아지 화면**이다 — 확인 큐에서
        # 빠진 집도 link_id 주소로 열리고(:func:`_selected_link`), pane 이 "목록에 없는
        # 집"이라고 말하되 버튼을 막지 않는다(:func:`_selected_offlist`). 그래서 옛 주문의
        # 취소·반품은 **그 집 자신의 화면에서** 기존 모달·기존 가드로 나간다.
        row["pane_url"] = url_for("admin.naver_ingest_triage", link_id=row["link_id"])
    # 링크가 0건일 때만 수집 상태를 곁들인다 — "안 보이는 이유"를 말할 수 있는 유일한 자리다.
    # 있는 건에 붙이면 화면만 시끄러워진다.
    sweep: dict[str, Any] = {}
    if not facts["link_count"]:
        try:
            state = read_state(db) or {}
            sweep = {"last_error": str(state.get("last_error") or "")[:200],
                     "last_run_at": _dispatch_time_text(state.get("last_run_at"))}
        except (ValueError, TypeError, AttributeError) as exc:  # 보조 정보라 흐름을 막지 않는다
            logger.warning("[NAVER] 수집 상태 조회 실패: %s", exc)
    facts["sweep"] = sweep
    facts["claim_stamp"] = _claim_stamp_text(facts)
    return facts


def _claim_stamp_text(facts: dict[str, Any]) -> str:
    """확정된 옛 클레임의 도장 한 줄 — ``09-08 15:27 · 환불 1,156,500원`` (2026-09-09 P-4).

    담당자는 `옛 주문 반품 완료 — 할 일 없습니다` 만 보고 **언제 끝났고 얼마가 돌아갔는지**
    를 판매자센터에서 따로 확인하고 있었다. 두 값 다 수집해 둔 원본에 있다
    (:func:`mapping.extract_claim_settlement_facts`).

    **모르는 조각은 아예 안 낸다.** 시각이 없으면 시각을, 금액을 못 읽었으면 금액을 뺀다 —
    빈 칸이나 ``0원`` 으로 채우면 "값이 없다"와 "우리가 모른다"가 같은 모양이 된다
    (반품 축 ``known`` 규율과 같다). 둘 다 없으면 빈 문자열이라 화면이 도장을 안 찍는다.

    Args:
        facts: :func:`order_candidates.origin_facts` 결과.

    Returns:
        가운뎃점으로 이은 한 줄(``MM-DD HH:MM · 환불 N원``). 낼 것이 없으면 빈 문자열.
    """
    parts: list[str] = []
    done_at = str(facts.get("claim_done_at") or "")
    if done_at:
        # 연도는 목록·머리줄 규칙과 같이 뗀다 — 옛 주문은 전부 올해다.
        parts.append(format_datetime_kst(done_at, "%m-%d %H:%M") or done_at)
    if facts.get("refund_known"):
        parts.append(f"환불 {int(facts.get('refund_total') or 0):,}원")
    return " · ".join(parts)


def _ghost_discard_view(db, link: Optional[ExternalOrderLink]) -> dict[str, Any]:
    """pane 휴지통 블록 컨텍스트 — **판정은 서비스가, 권한은 여기가**.

    판정식을 이 파일에 두지 않는 이유는 하나다: pane 은 집 화면인데 휴지통은 주문을
    접는다. 집 단위로 다시 세면 :func:`ghost_orders.find_ghost_orders` 가 지키던 안전
    (살아 있는 추가결제 집이 붙은 주문은 모집단에서 빠진다)이 사라진다.

    권한만 여기서 겹친다 — 사유가 필요한 단계인데 관리자가 아니면 **버튼을 닫고 이유를
    말한다**(사용자 결정: 비관리자에게는 사유 칸을 아예 띄우지 않는다). 라우트도 같은
    조건으로 403 을 낸다 — 한쪽만 좁히면 열린 버튼이 403 을 받는다.

    Args:
        db: 요청 스코프 DB 세션.
        link: pane 에 띄운 링크(None 이거나 주문이 없으면 블록을 그리지 않는다).

    Returns:
        :func:`ghost_orders.judge_order_discard` 의 결과 + 권한 반영.
    """

    if link is None or not link.order_id:
        # blank 는 :func:`ghost_orders.judge_order_discard` 의 blank 와 **같은 모양**이어야
        # 한다. 휴지통 3키가 빠지면 템플릿이 `applicable` 게이트에 우연히 가려 살아날 뿐,
        # 계약으로는 보호되지 않는다(키 하나만 읽는 자리가 생기면 그때 터진다).
        # 표기 키만 더한 것이라 판정 축은 그대로다.
        return {"applicable": False, "can_discard": False,
                "discard_needs_reason": False, "discard_block": "",
                "repay_candidates": [], "repay_expected": None, "repay_settled": None,
                "trashed": False, "trashed_at_text": "", "trashed_note": ""}
    view = judge_order_discard(db, int(link.order_id),
                               group_key=_history_group_key(link))
    if (view["can_discard"] and view["discard_needs_reason"]
            and _request_role() != "ADMIN"):
        view["can_discard"] = False
        view["discard_block"] = (
            f"{view['status_label']} 단계라 실측·도면 이력이 붙어 있습니다 — "
            "관리자만 사유를 적고 접을 수 있습니다")
    return view


def _order_trash_view(db, link: Optional[ExternalOrderLink]) -> dict[str, Any]:
    """pane 머리줄용 휴지통 사실 — **클레임과 무관한 독립 축**.

    폐기 블록(``ghost_discard``)은 클레임이 1건이라도 있어야 그려진다. 그런데 "이 주문을
    휴지통에 넣었다"는 사실은 클레임 유무와 아무 상관이 없다 — 그 블록에 얹으면 클레임
    0건 집에서는 접힌 주문이 살아 있는 것처럼 보인다(2026-09-07 담당자 보고: 버튼을
    눌렀는데 화면에 한 글자도 안 남았다). 그래서 머리줄은 **독립 키**로 받는다.

    사실 판정은 :func:`orders.soft_delete.read_order_trash` 한 벌만 쓴다. 여기서 다시 세면
    후보 표·검색 표·머리줄이 서로를 반박한다.

    ``perf-ok``: 같은 세션에서 :func:`_ghost_discard_view` 가 이미 같은 ``Order`` 를
    잡아 두면 identity map 이 돌려주므로 대개 SQL 0회다. 클레임 0건 pane 에서만 PK
    조회가 1회 더 난다. 휴지통 주문도 ``Session.get`` 으로 잡힌다 — soft delete 필터는
    목록 쪽에만 있다.

    ``order_trashed`` 는 pane 의 **붙이기 칸** 조건 하나에만 쓰인다(2026-11-12 운영 #6098):
    휴지통 주문에 묶인 수집분은 기존 주문에 다시 붙일 수 있어야 한다. 그 밖의 버튼은 읽지 않는다.

    Args:
        db: 요청 스코프 DB 세션.
        link: pane 에 띄운 링크(None 이거나 주문이 안 붙었으면 사실이 없다).

    Returns:
        ``order_trashed``(bool) · ``order_trashed_at_text``(``MM-DD HH:MM``, 모르면 빈 문자열).
    """

    if link is None or not link.order_id:
        return {"order_trashed": False, "order_trashed_at_text": ""}
    trash = read_order_trash(db.get(Order, int(link.order_id)))
    return {"order_trashed": bool(trash["trashed"]),
            "order_trashed_at_text": trash["trashed_at_text"]}
