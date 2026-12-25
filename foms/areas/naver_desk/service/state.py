"""한 집의 처리 상태와 진행을 화면에 줄 값으로 만든다."""

from __future__ import annotations

import hashlib
from typing import Any

from sqlalchemy import distinct

from foms.areas.naver.service.grouping import group_key_expression
from foms.areas.naver.service.household import is_place_pending
from foms.areas.naver_desk.schemas.labels import FULFILLMENT_ACTION_LABELS, WORK_GROUP_LIMIT
from foms.areas.naver_desk.service.siblings import _household_of_link
from models import ExternalOrderLink


def _fulfillment_state(db, link: ExternalOrderLink) -> dict[str, Any]:
    """집의 **워커 처리 표식**만 요약한다 — 화면 판정은 하지 않는다.

    web 라우트는 큐에 넣고 바로 답한다(네이버 HTTP 는 WORKER 단일 출구). 그래서 버튼을
    누른 직후의 화면은 아직 옛 상태다. 화면이 "언제 뒤집혔는지" 알려면 물어볼 곳이
    있어야 하는데, 그 자리에서 ``can_confirm``·``can_dispatch`` 같은 **판정을 다시 만들면
    모집단이 두 벌이 된다**(v3 리뷰 H1 이 그 갈라짐에서 나왔다). 여기서는 워커가 쓴 원시
    표식과 그 지문만 돌려주고, 무엇을 눌러도 되는지는 :func:`_pane_context` 가 그대로
    혼자 정한다.

    집 정의도 :func:`_household_of_link`(주문번호 + ``household_key``)를 그대로 쓴다 —
    모달이 재진술하는 집과 폴링이 보는 집이 갈리면 안 된다(계약 §0-2).

    Args:
        db: 요청 스코프 DB 세션.
        link: 기준 링크(이 링크가 속한 **집 전체**를 센다).

    Returns:
        ``link_id``·``total``·``confirmed``·``dispatched``·``canceled``·``returned``·
        ``last_error``·``last_error_at``·``last_error_action``·``action_label``·
        ``sync_at``·``rev``.
        ``sync_at`` 은 집 안 **가장 최근 다시 읽기 시각**이다. 지금까지 이 값은 ``rev``
        해시 안에만 섞여 있어 화면이 밖에서 못 읽었다 — 조작 뒤 자동 다시 읽기
        (:func:`jobs.tasks._enqueue_refresh_after`)가 **별도 잡**이라, 화면이 조작
        표식만 보고 손을 떼면 스냅샷 갱신 전 화면에서 멈춘다(2026-09-04 사용자 제보:
        반품 접수 뒤 승인 버튼이 새로고침해야 나타났다).
        ``rev`` 는 표식 지문이다 — 성공이든 실패든 표식이 바뀌면 값이 바뀐다(워커는 성공
        시 ``last_error*`` 를 지우므로 그것도 변화다). ``hash()`` 는 쓰지 않는다
        (PYTHONHASHSEED 로 프로세스마다 달라져 워커·웹 사이에서 못 쓴다).
    """
    group, rows = _household_of_link(db, link)
    member_ids = set(group["link_ids"]) if group else {link.id}
    members = sorted((row for row in rows if row.id in member_ids), key=lambda row: row.id)
    if not members:
        members = [link]
    marks: list[str] = []
    confirmed = dispatched = canceled = returned = 0
    last_error = last_error_at = last_error_action = ""
    sync_at = ""
    for row in members:
        state = (row.triage_state or {}).get("fulfillment") or {}
        at_confirm = str(state.get("place_confirmed_at") or "")
        at_dispatch = str(state.get("dispatched_at") or "")
        at_cancel = str(state.get("canceled_at") or "")
        at_error = str(state.get("last_error_at") or "")
        confirmed += 1 if at_confirm else 0
        dispatched += 1 if at_dispatch else 0
        canceled += 1 if at_cancel else 0
        returned += 1 if ((row.triage_state or {}).get("return") or {}).get("requested_at") else 0
        # 형제마다 따로 실패할 수 있다(발송처리는 건별로 성공/실패한다) — 가장 최근 것을
        # 대표로 보인다. 사유를 삼키지 않는 자리는 전체 렌더의 실패 띠가 계속 맡는다.
        if at_error and at_error > last_error_at:
            last_error_at = at_error
            last_error = str(state.get("last_error") or "")
            last_error_action = str(state.get("last_error_action") or "")
        # 다시 읽기(T4)는 fulfillment 표식을 하나도 안 건드린다 — 그 축(`claim_sync`)의
        # 시각을 지문에 함께 넣어야 화면이 "다시 읽기가 끝났다"를 볼 수 있다. 안 넣으면
        # 눌러도 화면이 영원히 안 바뀐다(사용자에게는 "아무 일도 안 일어남"으로 보인다).
        at_sync = str(((row.triage_state or {}).get("claim_sync") or {}).get("refreshed_at") or "")
        # 집 안 **최댓값**을 밖으로 낸다 — 화면이 "다시 읽기까지 끝났나"를 지문이 아니라
        # 이 값으로 판정한다(지문은 어느 축이 바뀌었는지 구분하지 못한다).
        if at_sync > sync_at:
            sync_at = at_sync
        # 반품 접수(T8-S1)는 **다른 축**(`triage_state['return']`)에 찍힌다 — 여기 안 넣으면
        # 접수 버튼을 눌러도 지문이 안 바뀌어 화면이 영원히 "아직 안 끝났다"로 폴링한다.
        # 새 엔드포인트를 만들지 않는 이유이기도 하다(다시 읽기가 `claim_sync` 로 한 수법).
        at_return = str(((row.triage_state or {}).get("return") or {}).get("requested_at") or "")
        # 승인·거부(T8-S2/S3·T9)도 **또 다른 축**이다. 승인은 접수 표식을 안 찍고,
        # 거부는 반품 축의 다른 키에 찍는다 — 지문에 안 넣으면 버튼을 눌러도 화면이
        # 타임아웃까지 "기다리는 중"으로 남는다. 자동 다시 읽기에 기대면 안 된다:
        # 그 경로는 큐가 없으면 로그만 남기는 fail-open 이다.
        return_axis = (row.triage_state or {}).get("return") or {}
        cancel_axis = (row.triage_state or {}).get("cancel") or {}
        at_claim = "{0}~{1}~{2}".format(
            str(return_axis.get("approved_at") or ""),
            str(return_axis.get("rejected_at") or ""),
            str(cancel_axis.get("approved_at") or ""))
        marks.append(
            f"{row.id}|{at_confirm}|{at_dispatch}|{at_cancel}|{at_error}|{at_sync}"
            f"|{at_return}|{at_claim}")
    action = last_error_action.strip().lower()
    action = action if action in FULFILLMENT_ACTION_LABELS else ""
    return {
        "link_id": link.id,
        "total": len(members),
        "confirmed": confirmed,
        "dispatched": dispatched,
        "canceled": canceled,
        # 반품 접수가 나간 상품주문 수 — 화면이 "접수 끝났다"를 말하는 근거다.
        "returned": returned,
        "last_error": last_error,
        "last_error_at": last_error_at,
        "last_error_action": action,
        "action_label": FULFILLMENT_ACTION_LABELS.get(action, ""),
        # 조작 뒤 자동 다시 읽기가 끝났는지 화면이 보는 축(2026-09-04).
        "sync_at": sync_at,
        "rev": hashlib.sha1(";".join(marks).encode("utf-8")).hexdigest()[:16],
    }


#: 벌크 진행 조회가 한 번에 볼 수 있는 집(대표 링크) 수 상한. 화면 목록 캡
#: (:data:`WORK_GROUP_LIMIT`)과 같은 수 — 벌크 대상은 정의상 화면 목록의 부분집합이다
#: (계약 §0-5). 넘어오면 자른다(조용히 늘어난 요청으로 조회가 커지지 않게).
PROGRESS_LINK_ID_LIMIT = WORK_GROUP_LIMIT


def _fulfillment_progress(db, link_ids: list[int]) -> dict[str, Any]:
    """벌크 대상 **집들 전체**의 발주확인 진행 상황 — 조회 2회(집 수와 무관).

    집마다 따로 물으면 조회가 집 수만큼 곱해진다(33집 × 30회 폴링 × 2 = 1980회).
    nav 뱃지 부하 실측(2026-08-24)에서 이 화면의 조회 비용이 이미 드러난 터라, 벌크는
    묶음키 SSOT(:func:`grouping.group_key_expression`)로 **한 번에** 걷는다.

    남은 건수 술어는 :func:`fulfillment.is_place_pending` **하나**다 — 모달이 재진술한
    건수와 같은 술어여야 "상품주문 119건 중 47건 완료"가 거짓이 되지 않는다(계약 §0-2).
    여기서도 화면 판정(무엇을 눌러도 되는지)은 하지 않는다.

    Args:
        db: 요청 스코프 DB 세션.
        link_ids: 벌크로 보낸 집들의 대표 링크 id.

    Returns:
        ``links``(대상 상품주문 수)·``place_pending``(아직 발주확인 남은 수)·
        ``failed_links``·``last_error``·``rev``.
    """

    empty = {"links": 0, "place_pending": 0, "failed_links": 0, "last_error": "", "rev": ""}
    if not link_ids:
        return empty

    gk = group_key_expression()
    keys = [row[0] for row in
            db.query(distinct(gk)).filter(ExternalOrderLink.id.in_(link_ids)).all()]
    if not keys:
        return empty
    rows = (
        db.query(ExternalOrderLink)
        .filter(ExternalOrderLink.channel == "NAVER", gk.in_(keys))  # perf-ok: 묶음키 IN 배치
        .order_by(ExternalOrderLink.id)
        .all()
    )

    marks: list[str] = []
    pending = failed = 0
    last_error = last_error_at = ""
    for row in rows:
        state = (row.triage_state or {}).get("fulfillment") or {}
        at_error = str(state.get("last_error_at") or "")
        if is_place_pending(row):
            pending += 1
        if str(state.get("last_error") or "").strip():
            failed += 1
            if at_error > last_error_at:
                last_error_at = at_error
                last_error = str(state.get("last_error") or "")
        marks.append(f"{row.id}|{state.get('place_confirmed_at') or ''}|{at_error}")
    return {
        "links": len(rows),
        "place_pending": pending,
        "failed_links": failed,
        "last_error": last_error,
        "rev": hashlib.sha1(";".join(marks).encode("utf-8")).hexdigest()[:16],
    }
