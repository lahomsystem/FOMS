"""실패한 줄과 반품을 보낼 수 있는 줄을 가린다."""

from __future__ import annotations

from typing import Any

from foms.areas.naver.service.claim_state import return_sendable
from foms.areas.naver.service.link_state import household_key
from foms.areas.naver.service.link_summary import summarize_snapshot
from foms.areas.naver.service.place_order import failure_action
from foms.areas.naver.service.run_view import _dispatch_time_text
from foms.areas.naver_desk.schemas.labels import FULFILLMENT_ACTION_LABELS, QUEUE_LINK_FETCH_LIMIT
from models import ExternalOrderLink


def _failure_rows(db) -> list[dict[str, Any]]:
    """마지막 실행에서 실패한 집 (설계 결정 7 — 실패 4단계의 데이터 원천).

    정본은 링크의 ``triage_state['fulfillment']['last_error']`` 다. 워커가 실패 사유를
    거기 적고(``fulfillment.py``), 성공하면 지운다. 예전에는 워커가 예외에 통째로
    rollback 해서 이 기록이 사라졌다 — 그래서 화면이 실패를 아예 보여줄 수 없었다.

    집 단위로 접는다 — 한 집의 상품주문 3건이 같은 이유로 실패하면 3줄이 아니라 1줄이다.

    Args:
        db: 요청 스코프 DB 세션.

    Returns:
        ``link_id``·``customer_name``·``external_order_no``·``reason``·``action``·
        ``action_label``·``at`` 목록(최근 순).
    """
    # 실패는 **실패했다는 사실로** 찾는다. 최근 수집분 N건을 읽어 파이썬으로 거르면,
    # 그 뒤로 수집이 쌓인 집의 실패가 조회 창 밖으로 밀려 화면에서 사라진다
    # (오래된 수집분이 오늘 발주확인에 실패하는 일은 흔하다).
    reason_col = ExternalOrderLink.triage_state["fulfillment"]["last_error"].as_string()
    links = (
        db.query(ExternalOrderLink)
        .filter(ExternalOrderLink.channel == "NAVER",
                reason_col.isnot(None), reason_col != "")
        .order_by(ExternalOrderLink.created_at.desc(), ExternalOrderLink.id.desc())
        .limit(QUEUE_LINK_FETCH_LIMIT)
        .all()
    )

    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for link in links:
        state = (link.triage_state or {}).get("fulfillment") or {}
        reason = str(state.get("last_error") or "").strip()
        if not reason:
            continue
        # 접는 규칙은 **재시도·확인함이 처리하는 단위와 같아야 한다**(둘 다 원본 3-튜플).
        # 컬럼(group_key)으로 접으면 백필 전 분할배송에서 두 집이 한 줄로 붙어, 건수가
        # 낮게 뜨고 한 번 눌러 한 집만 처리된다.
        key = f"{(link.external_order_no or '').strip()}|{household_key(link)}"
        action_now = str(state.get("last_error_action") or "").strip().lower()
        if key in seen:
            # 집당 1행으로 접되, **취소·반품 거절은 다른 실패에 가려지면 안 된다**
            # (2026-08-23 리뷰 F4, 반품은 T8-S1 에서 같은 규율로 추가). 가려지면 사람이
            # 방금 누른 조작의 사유를 못 보고, 남은 행은 retryable 이라 재시도 버튼이
            # 그 집에 반대 조작(발주확인·발송처리)을 쏜다.
            if action_now in ("cancel", "return"):
                rows[:] = [row for row in rows if row["_key"] != key]
                seen.discard(key)
            else:
                continue
        seen.add(key)
        summary = summarize_snapshot(link.raw_snapshot)
        # 어느 작업이 실패했는지 워커가 함께 적는다. 없으면(옛 기록) 발주확인으로 본다 —
        # 재시도를 항상 발주확인으로 보내면 발송처리 실패는 멱등 규칙에 걸려 조용히
        # 넘어가고 실패 띠만 영원히 남는다. 읽는 규칙은 :func:`fulfillment.failure_action`
        # 한 벌이다 — `확인함` 의 범위가 이 값으로 정해지므로(RC5 2차), 여기서 따로 읽으면
        # 띠에 보이는 줄과 지워지는 줄이 갈린다.
        action = failure_action(link)
        action = action if action in FULFILLMENT_ACTION_LABELS else "confirm"
        rows.append({
            "_key": key,
            "link_id": link.id,
            "customer_name": summary["customer_name"] or link.external_id,
            "external_order_no": link.external_order_no or "",
            "reason": reason,
            "action": action,
            "action_label": FULFILLMENT_ACTION_LABELS[action],
            # 취소·반품은 사유를 다시 골라야 해서 버튼 하나로 되보낼 수 없다. 재시도
            # 목록에 넣으면 그 집이 **발주확인**으로 나간다 — 취소·반품하려던 집에
            # 되돌릴 수 없는 반대 조작이 나가는 자리다. 상세 pane 에서 사유와 함께 다시 보낸다.
            "retryable": action in ("confirm", "dispatch"),
            # 시각 파서는 한 벌이다. 원문을 슬라이스하면 ① UTC 를 그대로 찍어
            # 같은 칸의 발송 시각(KST)과 9시간 어긋나고 ② 못 읽는 값도 잘라 낸다.
            "at": _dispatch_time_text(state.get("last_error_at")),
        })
    _mark_return_sendable(db, rows)
    return rows


def _mark_return_sendable(db, rows: list[dict[str, Any]]) -> None:
    """실패 행마다 **아직 안 보낸 반품 접수 건수**를 달아 준다 (NVCLAIM-ORDER-01 T7).

    반품 접수에 실패한 라인에는 ``return`` 축 기록이 **아예 없다** — 성공분만 기록을 받는다.
    그래서 그 라인의 ``last_error`` 가 "본품이 반품되지 않았다"는 유일한 DB 흔적이다(RC5).

    2차 배에서 ``fulfillment.clear_failure`` 를 작업 단위로 좁혔지만 **이 잠금은 남긴다.**
    좁히기가 막는 것은 "안 본 형제의 실패까지 함께 지우는 것"이고, 여기서 잃는 것은
    **사람이 실제로 보고 누른 그 줄**이다 — 반품 실패 줄에서 `확인함` 을 누르면 여전히
    그 유일한 흔적이 (강등되긴 해도) 화면에서 사라진다. 실패 라인에 ``return`` 축
    실패 기록을 남기는 일(설계서 T3)이 아직 배포되지 않은 한, 잠금이 마지막 문이다.

    술어는 :func:`fulfillment.return_sendable` 이다. ``is_return_pending`` 으로 세면
    판매자센터에서 사람이 손으로 끝낸 집까지 영원히 잠긴다 — 그쪽은 **우리 표식으로만**
    멱등을 판정하기 때문이다.

    조회는 실패 행이 있을 때만 1회다(집 형제는 실패 표식이 없어 위 조회에 안 잡힌다).

    Args:
        db: 요청 스코프 DB 세션.
        rows: :func:`_failure_rows` 가 만든 행 목록(**제자리에서** 필드를 올린다).

    Returns:
        None.
    """

    for row in rows:
        row["return_sendable_count"] = 0
    order_nos = sorted({row["external_order_no"] for row in rows if row["external_order_no"]})
    if not order_nos:
        return
    siblings = (
        db.query(ExternalOrderLink)
        .filter(ExternalOrderLink.channel == "NAVER",
                ExternalOrderLink.external_order_no.in_(order_nos))
        .all()
    )
    counts: dict[str, int] = {}
    for sibling in siblings:
        if not return_sendable(sibling):
            continue
        # 접는 키는 :func:`_failure_rows` 와 **글자 그대로 같아야** 한다 — 다르면 카운트가
        # 엉뚱한 줄에 붙어 잠글 집을 안 잠근다.
        key = f"{(sibling.external_order_no or '').strip()}|{household_key(sibling)}"
        counts[key] = counts.get(key, 0) + 1
    for row in rows:
        row["return_sendable_count"] = counts.get(row["_key"], 0)
