"""여러 상품주문의 클레임을 한 집의 한 가지 상태로 모은다."""

from __future__ import annotations

from typing import Any

from foms.areas.naver.service.claim_blocks import MONEY_BACK_CLAIM_KINDS
from foms.areas.naver.service.claim_phase import (
    CLAIM_PHASE_DONE,
    CLAIM_PHASE_PROGRESS,
    CLAIM_PHASE_REQUESTED,
    claim_kind,
)

#: ``claim_code`` → 화면 글자. **코드가 판정 축이고 라벨은 표시 축이다** — 템플릿이
#: 한국어 문자열을 ``==`` 로 비교하던 시절에는 라벨 한 낱말만 바꿔도 분기가 조용히 죽어
#: 취소 건이 전부 `살아 있음` 으로 떨어졌다(2026-08-28).
CLAIM_CODE_LABELS = {
    "alive": "살아 있음",
    "partial": "일부 취소",
    "all_done": "전부 취소 완료",
    "all_pending": "전부 취소 요청 — 확정 전",
    "all_mixed": "전부 취소 — 확정 전 포함",
}

#: 같은 코드의 **반품 어휘**. 위 표는 취소 낱말이라 반품 집에 그대로 쓰면 `전부 취소 완료`
#: 가 된다. **코드는 공유하고 낱말만 종류별로 가른다** — 코드가 판정 축이라, 낱말이 갈려도
#: 분기는 한 벌로 남는다(NVCLAIM-ORDER-01 T5).
#:
#: ``all_done`` 이 `전부 반품 완료` 가 아니라 `반품 완료` 인 이유: 집 전체가 같은 단계면
#: 라인 라벨(:data:`mapping.CLAIM_STATUS_LABELS`)이 이미 그 낱말이고, 두 화면이 같은 집을
#: 다른 말로 부르면 사람이 다른 사건으로 읽는다.
RETURN_CLAIM_CODE_LABELS = {
    "alive": "살아 있음",
    "partial": "일부 반품",
    "all_done": "반품 완료",
    "all_pending": "전부 반품 요청 — 확정 전",
    "all_mixed": "전부 반품 — 확정 전 포함",
}

#: 클레임 종류 → 낱말표. 집계는 **돈이 되돌아가는** 종류(:data:`mapping.MONEY_BACK_CLAIM_KINDS`)
#: 만 세므로 여기 오는 종류는 사실상 둘뿐이다 — 모르는 종류는 취소 어휘로 떨어진다.
CLAIM_CODE_LABEL_SETS = {
    "CANCEL": CLAIM_CODE_LABELS,
    "RETURN": RETURN_CLAIM_CODE_LABELS,
}

#: ``(지금 집 코드, 후보 주문 코드)`` → **권장 관계**. 후보 표는 예전부터 `재결제 신호`/
#: `추가결제 신호` 라는 말을 화면에 적었지만, 그 판정이 템플릿 안에만 있어서 정작 **버튼의
#: 순서와 강조색은 그 말과 반대**였다(추가결제가 먼저·강조색). 눈이 가는 쪽이 권고와
#: 어긋나면 관계를 잘못 고르고, 그 어긋남은 :func:`repay_reconcile.deposit_guidance` 에서
#: '바꾸기' 와 '더하기' 로 갈려 **고객 청구액**까지 흘러간다(2026-09-04).
#:
#: **키가 쌍인 이유**(2026-09-07 운영 사고). 예전 표는 입력이 후보 쪽 코드 하나였다.
#: 그래서 지금 붙이려는 집이 전부 취소 확정인데도 후보 쪽이 살아 있기만 하면 `살아 있음 ·
#: 추가결제 신호` 라고 적었다 — 고객 이광헌, 지금 집 ``2026090658033751``(6건 전부
#: ``CANCEL_DONE``) × 후보 주문 #5168(붙은 링크 전부 ``PAYED``). 그 집은 **옛 결제**이므로
#: 실제 관계는 재결제다. 판정 축에 '지금 집'이 없었던 것이 근본 원인이다.
#:
#: **두 축은 세는 단위가 다르다** — 이름을 믿고 표를 읽으면 오독한다. 지금 집 쪽
#: (:func:`household_facts`)은 ``channel`` + ``group_key`` 로 접은 **진짜 집** 하나다.
#: 후보 쪽(:func:`_naver_facts`)은 ``ExternalOrderLink.order_id.in_(order_ids)`` 로 접어
#: ``group_key`` 축이 아예 없다 — **후보 주문에 붙은 네이버 링크 전체의 집계**다. 그래서
#: 재결제가 이미 한 번 붙은 주문은 옛 집(전부 취소)과 새 집(살아 있음)이 한 주문에 같이
#: 매달려 주문 단위로는 ``partial`` 로 나온다.
#:
#: 여기 없는 쌍은 **권하지 않는다**(빈 문자열). 어느 쪽이든 ``partial``·``all_pending``·
#: ``all_mixed`` 면 일부만 취소됐거나 네이버가 아직 확정하지 않은 상태라 사람이 봐야 한다.
#: 후보에 네이버 링크가 아예 없을 때(코드 ``""``)도 마찬가지다 — 네이버 수집분이 없는 ERP
#: 수기 주문에 재결제를 권하면 ``deposit_guidance`` 가 '바꾸기'로 갈려 **고객 청구액**을
#: 건드린다.
RELATION_BY_CLAIM_PAIR = {
    # 지금 집이 전부 취소 확정 = 지금 집이 **옛 결제**다. 그래도 후보 쪽이 확정 전
    # (``all_pending``·``all_mixed``)이거나 일부 취소(``partial``)면 **권하지 않는다** —
    # 권고 축과 실행 축이 같은 칸에서 서로 어긋나면 안 되기 때문이다.
    #   · 실행은 :func:`repay_reconcile.run_gate` 가
    #     :data:`repay_reconcile.UNSETTLED_CLAIM_CODES` 로 막는다. 권고만 ``REPAY`` 로 두면
    #     pane ②열 **한 칸 안에서** 칩 층은 `네이버가 아직 확정하지 않았습니다` 라고 적고
    #     신호 층은 `재결제 신호` 라고 적는다. 게다가 그 강조 버튼이 여는 정리 계획의
    #     `정리 실행`(``naver_workbench_pane.html`` 의 ``wb-plan-run``)은 같은 값으로
    #     애초에 ``disabled`` 다 — 화면이 자기 말을 안 지킨다.
    #   · 더 나쁜 쪽: 검색 경로의 붙이기 라우트(``foms/web/admin/naver_ingest.py``
    #     :func:`naver_ingest_attach_order`)에는 ``run_gate`` 가 없다 — 화면이 권한
    #     ``REPAY`` 가 아무것도 안 막힌 채 그대로 실행된다.
    ("all_done", "alive"): "REPAY",
    ("all_done", "all_done"): "REPAY",
    # 지금 집은 살아 있고 후보의 옛 결제가 취소됐다 — 예전부터의 재결제 신호(무변경).
    ("alive", "all_done"): "REPAY",
    # 둘 다 살아 있으면 차액(추가) 결제다(무변경).
    ("alive", "alive"): "ADDON",
}


def recommended_relation(*, current_claim_code: str, candidate_claim_code: str) -> str:
    """후보 1건에 **권할 관계**(``REPAY``/``ADDON``). 권할 수 없으면 빈 문자열.

    판정은 **쌍**이다 — 지금 붙이려는 집과 후보 주문에 붙은 네이버 링크 전체를 함께
    본다(2026-09-07):

    ===================== ============================== =========================
    지금 집               후보 주문                      권고
    ===================== ============================== =========================
    ``all_done``          ``alive``/``all_done``         ``REPAY`` (지금 집이 옛 결제)
    ``alive``             ``all_done``                   ``REPAY`` (후보의 옛 결제가 취소됨)
    ``alive``             ``alive``                      ``ADDON`` (둘 다 살아 있음)
    그 밖                 어느 쪽이든 ``partial``·       ``""`` (사람이 본다)
                          ``all_pending``·``all_mixed``
    ===================== ============================== =========================

    지금 집이 ``all_done`` 이어도 후보 쪽이 ``partial``·``all_pending``·``all_mixed`` 면
    권하지 않는다 — 실행 축(:func:`repay_reconcile.run_gate`)이 막는 칸을 권고 축이
    권하면 화면이 자기 자신과 어긋난다(사유는 :data:`RELATION_BY_CLAIM_PAIR` 주석).

    화면의 신호 문구와 버튼 강조가 **같은 함수**를 읽게 하려고 둔다. 두 벌로 두면
    한쪽만 손봤을 때 화면이 자기 자신과 어긋난다.

    두 인자를 **키워드 전용·기본값 없음**으로 둔다. 옛 1인자 호출이 어딘가 남아 있으면
    ``TypeError`` 로 즉시 터지게 하려는 것이다 — 기본값을 주면 낡은 호출이 조용히 살아남아
    후보 집만 보고 판정하던 그 사고가 그대로 재발한다.

    Args:
        current_claim_code: **지금 집**(붙이려는 수집분, ``channel`` + ``group_key`` 로 접은
            진짜 집)의 :func:`claim_aggregate_code` 코드.
        candidate_claim_code: **후보 주문에 붙은 네이버 링크 전체**의 같은 코드. 집이 아니라
            **주문 단위** 집계다(:func:`_naver_facts` 에 ``group_key`` 축이 없다) — 재결제가
            이미 붙은 주문은 옛 집과 새 집이 섞여 ``partial`` 로 나온다. 붙은 링크가 하나도
            없으면 빈 문자열.

    Returns:
        ``"REPAY"`` · ``"ADDON"`` · ``""``(권하지 않음).
    """
    return RELATION_BY_CLAIM_PAIR.get(
        (str(current_claim_code or ""), str(candidate_claim_code or "")), "")


def claim_aggregate_code(*, done: int, pending: int, alive: int) -> str:
    """집 안 상품주문 수를 **부분/전부 코드** 하나로 접는다.

    이 다섯 줄이 취소 띠(:func:`candidate_claim_facts`)와 트리아지 집 배지
    (:func:`foms.web.admin.naver_ingest._household_claim`)의 **공통 판정**이다. 두 벌로
    두면 같은 집을 한 화면은 `일부 반품`, 다른 화면은 `반품 완료` 로 부른다 — 실제로
    그렇게 갈려서 본품 1건이 미환불로 남은 채 집이 닫혔다(2026-09-01 황민철 사고).

    Args:
        done: 네이버가 **확정한** 취소·반품 상품주문 수.
        pending: 요청·처리중(확정 전) 상품주문 수.
        alive: 클레임이 없거나 거부·철회된, **살아 있는** 상품주문 수.

    Returns:
        :data:`CLAIM_CODE_LABELS` 의 키 하나
        (``alive``·``partial``·``all_done``·``all_pending``·``all_mixed``).
    """
    if alive and (done or pending):
        return "partial"
    if not done and not pending:
        return "alive"
    if done and pending:
        return "all_mixed"
    if pending:
        return "all_pending"
    return "all_done"


def aggregate_claim(claims: list[dict[str, Any]]) -> dict[str, str]:
    """집(묶음) 안 클레임들을 **한 줄로 집계**한다 (NVCLAIM-ORDER-01 T5).

    첫 라벨 채택(first-non-empty-wins)을 대신하는 자리다. 4건 중 3건만 반품된 집에서
    그 방식은 `반품 완료` 를 내놓고 담당자가 집을 끝난 것으로 읽었다 — 본품은 아직
    ``DELIVERING`` 이었다.

    세는 규칙은 취소 띠와 같다: **돈이 되돌아가는 종류**(취소·반품)의 요청·처리중·완료만
    세고, 교환·거부·클레임 없음은 `살아 있는` 쪽이다. 교환을 취소로 세면 대체품을 기다리는
    주문이 `전부 취소 완료` 가 된다(R-2, 2026-08-28).

    Args:
        claims: :func:`mapping.extract_claim` 결과 목록(집 멤버 **표시 순서 그대로**).
            ``{"phase": ..., "type": ...}`` 만 읽으므로, 이미 풀린 종류를 ``type`` 에
            그대로 넣어도 :func:`mapping.claim_kind` 가 같은 값을 낸다.

    Returns:
        ``{"claim_code", "claim_kind", "claim_label"}``. ``claim_kind`` 는 집계에 **실제로
        센 것들**의 종류다(섞이면 ``RETURN`` — 반품은 발송 뒤에만 생기므로 그 집은
        이미 반품 흐름에 있다). 셀 것이 없으면 종류는 빈 문자열이고 코드는 ``alive`` 다.
    """

    done = pending = alive = 0
    kinds: set[str] = set()
    for claim in claims:
        phase = (claim or {}).get("phase") or ""
        kind = claim_kind(claim or {})
        counted = (phase in (CLAIM_PHASE_DONE, CLAIM_PHASE_REQUESTED, CLAIM_PHASE_PROGRESS)
                   and kind in MONEY_BACK_CLAIM_KINDS)
        if not counted:
            alive += 1
            continue
        kinds.add(kind)
        if phase == CLAIM_PHASE_DONE:
            done += 1
        else:
            pending += 1
    code = claim_aggregate_code(done=done, pending=pending, alive=alive)
    kind = "" if not kinds else ("RETURN" if "RETURN" in kinds else sorted(kinds)[0])
    labels = CLAIM_CODE_LABEL_SETS.get(kind, CLAIM_CODE_LABELS)
    return {"claim_code": code, "claim_kind": kind, "claim_label": labels[code]}
