"""반품 · 취소를 보낼 수 있는 상태인지 가린다."""

from __future__ import annotations

import copy
from datetime import datetime
from typing import Any

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.naver.service.claim_blocks import MONEY_BACK_CLAIM_KINDS
from foms.areas.naver.service.claim_phase import (
    CLAIM_PHASE_DONE,
    CLAIM_PHASE_PROGRESS,
    CLAIM_PHASE_REQUESTED,
    blocks_irreversible,
    claim_kind,
    extract_claim,
)
from foms.areas.naver.service.claim_reasons import CANCEL_SCOPE_PARTIAL
from foms.areas.naver.service.link_state import _is_addon_link, _naver_dispatched_at, _state
from models import ExternalOrderLink


def _return_state(link: ExternalOrderLink) -> dict[str, Any]:
    """``triage_state['return']`` 을 준다(없으면 빈 dict) — T8-S1 자기표식.

    ``fulfillment`` 축과 **다른 키**를 쓴다. 발송처리 상태와 반품 접수 상태는 서로
    다른 축이고, 한 dict 에 섞으면 `clear_failure` 같은 기존 조작이 반품 표식을
    같이 지운다.

    Args:
        link: 읽을 링크.

    Returns:
        반품 축 상태 dict(사본이 아니라 읽기용 참조).
    """
    state = link.triage_state or {}
    value = state.get("return")
    return value if isinstance(value, dict) else {}


def _write_return_state(link: ExternalOrderLink, patch: dict[str, Any]) -> None:
    """``triage_state['return']`` 에 patch 를 병합한다 (JSONB 수정 규약).

    Args:
        link: 쓸 링크.
        patch: 병합할 키/값.
    """
    state = copy.deepcopy(link.triage_state or {})
    bucket = state.get("return")
    if not isinstance(bucket, dict):
        bucket = {}
    bucket.update(patch)
    state["return"] = bucket
    link.triage_state = state
    flag_modified(link, "triage_state")


def _mark_return_failures(rows: dict[str, ExternalOrderLink], failures: dict[str, str],
                          *, stamp: datetime) -> None:
    """반품 접수에 실패한 라인에 **반품 축 기록**을 남긴다 (NVCLAIM-ORDER-01 T3).

    :func:`_mark_failures` 와 **다른 축**이다. 그쪽은 ``fulfillment.last_error`` 로,
    실패 띠가 읽고 ``clear_failure`` 가 지우는 **닫을 수 있는 통지**다. 이쪽은 반품 축의
    **지워지지 않는 사실**이다 — 사람이 띠를 닫아도 "이 상품주문은 반품 접수가 실패한
    채다"가 DB 에 남는다.

    이 기록이 없던 것이 RC5 였다: 성공분만 ``return`` 축을 받아서, 실패한 라인은 축이
    비어 **"아직 안 보냄"과 구분되지 않았고**, ``확인함`` 한 번이면 유일한 흔적이던
    ``last_error`` 마저 사라졌다(황민철 집, ERP 5026). 그 때문에 임시로 걸어 둔
    ``확인함`` 잠금을 이 기록이 대체한다.

    ``requested_at`` 은 건드리지 않는다 — 실패는 접수가 아니고,
    :func:`is_return_pending` 은 그 키로 멱등을 판정한다. 실패한 라인은 다시 보낼
    대상으로 남아야 한다.

    Args:
        rows: ``productOrderId`` → 링크 행.
        failures: ``productOrderId`` → 실패 사유.
        stamp: 이번 작업 시각.

    Returns:
        None.
    """
    for pid, reason in failures.items():
        row = rows.get(pid)
        if row is None:
            continue
        _write_return_state(row, {"failed_at": stamp.isoformat(),
                                  "failed_reason": str(reason)[:500]})


def return_failure(link: ExternalOrderLink) -> dict[str, str]:
    """이 상품주문의 **반품 접수 실패 기록**(없으면 빈 값) — 화면과 서버의 공통 술어.

    Args:
        link: 수집 링크(상품주문 1건).

    Returns:
        ``{"failed_at", "failed_reason"}``. 접수에 성공했거나 한 번도 안 보냈으면
        두 값 모두 빈 문자열이다.
    """
    state = _return_state(link)
    return {"failed_at": str(state.get("failed_at") or ""),
            "failed_reason": str(state.get("failed_reason") or "")}


#: 네이버가 **클레임 창을 닫은** 상품주문 상태(``productOrderStatus``).
#:
#: 구매확정 뒤에는 반품·취소 API 가 아예 없다. 반품 요청 endpoint 문서가 진입 상태를
#: "발송완료·배송중·배송완료"로만 적고, 취소도 공식 답변(commerce-api Discussions #1618,
#: 커머스API 권현철)이 "'취소 요청API', '취소 요청 승인API'는 구매확정 이전의 주문에
#: 대해서만 정상 반영이 가능합니다. 구매확정 후 취소는 '구매자와 협의 후'
#: [판매관리 > 구매확정 내역]에서 취소 처리로 진행"이라고 못박는다.
PURCHASE_DECIDED_STATUS = "PURCHASE_DECIDED"

#: 구매확정 건에서 사람이 읽을 **다음 행동**. 버튼 안내·서버 거절 사유가 같은 문장을 쓴다 —
#: 두 벌로 적으면 화면과 실패 띠가 다른 곳을 가리킨다.
PURCHASE_DECIDED_BLOCK_TEXT = (
    "구매확정된 주문이라 네이버가 반품 접수를 받지 않습니다 — 판매자센터 "
    "[판매관리 > 구매확정 내역]에서 구매자와 협의 후 취소 처리해야 합니다."
)


def is_purchase_decided(link: ExternalOrderLink) -> bool:
    """이 상품주문이 **구매확정**인가 — 반품·취소 API 가 닫힌 상태.

    사본 컬럼(``product_order_status``)을 먼저 보고, 없으면 원본 스냅샷으로 떨어진다.
    사본이 아직 안 채워진 옛 행에서도 판정이 흔들리지 않게 두 자리를 같은 함수가 읽는다.

    왜 필요한가: 지금까지 화면은 이 상태를 보지 않아 **보낼 수 없는 건에 반품 접수 버튼이
    열려 있었다.** 눌러야만 네이버가 400 ``주문상태 확인 필요(반품 불가능 주문상태)`` 로
    거절했고, 그 실패가 워크벤치 실패 띠에 쌓였다(운영 2026090895141851 이가령 4건,
    2026-09-22).

    Args:
        link: 수집 링크(상품주문 1건).

    Returns:
        구매확정이면 True.
    """
    mirror = str(getattr(link, "product_order_status", "") or "").strip().upper()
    if mirror:
        return mirror == PURCHASE_DECIDED_STATUS
    snapshot = link.raw_snapshot if isinstance(link.raw_snapshot, dict) else {}
    product = snapshot.get("productOrder")
    nested = product.get("productOrderStatus") if isinstance(product, dict) else None
    flat = snapshot.get("productOrderStatus")
    return str(nested or flat or "").strip().upper() == PURCHASE_DECIDED_STATUS


def is_return_pending(link: ExternalOrderLink) -> bool:
    """이 상품주문에 **반품 접수를 보낼 것인가** — 화면 재진술과 서버 처리의 공통 술어.

    :func:`request_return` 이 실제로 보낼 대상(``todo``)을 고르는 조건 그대로다.
    :func:`is_place_pending` 과 같은 이유로 여기 한 벌만 둔다 — 화면이 집 전체 수로
    재진술하면 "3건 반품 접수합니다"라고 읽히는데 서버는 발송된 1건만 보낸다.
    **불가역 경로라 그 과대 진술이 그대로 사고다**(계약 §0-2, 2026-08-27 CEO 지적).

    두 조건이다:

    - **나간 물건이어야 한다.** 안 나간 것은 반품이 아니라 취소다. 우리 표식과 네이버
      원본(``delivery.sendDate``)을 함께 본다 — 판매자센터에서 손으로 발송한 건은
      우리 표식이 없다.
    - **아직 우리가 접수하지 않았어야 한다.** 멱등은 우리 표식으로만 판정한다.
      네이버 ``requestChannel`` 은 API 접수분과 판매자센터 수동분을 갈라 주지 않는다.

    Args:
        link: 수집 링크.

    Returns:
        반품 접수를 보낼 건이면 True.
    """
    if is_purchase_decided(link):
        # 구매확정은 네이버가 클레임 창을 닫은 상태다 — 보낼 수 있는 건이 아니다.
        # 여기서 빼야 화면 버튼·모달 건수·서버 ``todo`` 가 **한 술어로** 같이 닫힌다.
        return False
    dispatched = bool(_state(link).get("dispatched_at") or _naver_dispatched_at(link))
    return dispatched and not _return_state(link).get("requested_at")


def return_sendable(link: ExternalOrderLink) -> bool:
    """이 상품주문에 반품 접수를 **실제로 보낼 수 있는가** (NVCLAIM-ORDER-01 T4).

    :func:`is_return_pending`("보낼 것인가")에 **서버 가드가 통과시킬 것인가**를 더한 술어다.
    화면이 이 술어로 버튼을 열면, 형제가 반품 완료라는 이유로 남은 본품 버튼까지 닫히던
    집 단위 잠금(RC3)이 풀린다 — 그러면서도 이미 클레임이 걸린 라인에는 버튼이 안 열린다.
    :func:`_claim_guard` 와 **같은 판정**(:func:`mapping.blocks_irreversible`)을 쓰는 것이
    핵심이다. 술어가 갈리면 화면이 연 버튼을 서버가 거절한다.

    **좁히되 조용히 좁히지 않는다.** :func:`request_return` 은 ``is_return_pending`` 으로
    대상을 고른 뒤 이 술어로 막힌 라인을 빼는데, 뺀 라인마다 사유를 남기고 그 라인을
    **실패로 세어** 마지막에 예외를 올린다. 두 규율을 같이 지켜야 하기 때문이다:

    * 막힌 형제 하나 때문에 **멀쩡한 라인까지 못 보내면** RC3(집 단위 all-or-nothing)이
      한 단계 아래에서 되살아난다 — 담당자는 같은 막다른 길에 다시 선다.
    * 그렇다고 **말없이** 빼면 막힌 집이 ``{"returned": []}`` 로 성공처럼 돌아오고,
      그건 T3 가 없애는 바로 그 결함이다.

    화면 재진술도 이 술어로 한다 — 서버가 보내는 수와 모달이 말하는 수가 갈리면
    불가역 경로의 과대 진술이 된다(계약 §0-2, 2026-08-27 CEO).

    Args:
        link: 수집 링크(상품주문 1건).

    Returns:
        반품 접수를 보낼 대상이고 클레임 가드에도 안 걸리면 True.
    """

    return (is_return_pending(link)
            and not blocks_irreversible(extract_claim(link.raw_snapshot or {})))


def cancel_sendable(link: ExternalOrderLink) -> bool:
    """이 상품주문에 판매자 직접취소를 **실제로 보낼 수 있는가** (NVCLAIM-PARTIAL-01 T1).

    :func:`return_sendable` 의 거울이다. **화면(체크 가능)·모달 기본 건수(``cancel_sendable_count``)·
    서버 ``todo``(:func:`plan_claim_scope`)가 같은 술어를 쓴다** — 술어가 갈리면 화면이 연
    체크박스를 서버가 거절하고, 불가역 경로의 재진술이 처리와 어긋난다(계약 C1).

    세 조건이다: 우리가 아직 취소하지 않았고(멱등 표식 ``canceled_at``), 발송되지 않았고
    (우리 표식·네이버 ``delivery.sendDate`` 두 신호 — 나간 물건은 취소가 아니라 반품이다),
    네이버 클레임이 걸려 있지 않다(:func:`mapping.blocks_irreversible` — :func:`_claim_guard`
    와 같은 판정).

    Args:
        link: 수집 링크(상품주문 1건).

    Returns:
        취소를 보낼 수 있으면 True.
    """

    state = _state(link)
    if state.get("canceled_at"):
        return False
    if state.get("dispatched_at") or _naver_dispatched_at(link):
        return False
    return not blocks_irreversible(extract_claim(link.raw_snapshot or {}))


def is_partial_canceled(link: ExternalOrderLink) -> bool:
    """우리가 **일부 선택 취소**로 취소한 상품주문인가 (결정 5, 2026-09-11).

    이 행은 발주확인·발송처리 대상에서 **빠지되** 집을 잠그지 않는다(:func:`_cancel_guard`).
    화면의 클레임 가드·집 잠금 계산도 이 행을 제외한다.

    Args:
        link: 수집 링크(상품주문 1건).

    Returns:
        ``canceled_at`` 이 있고 ``cancel_scope == "partial"`` 이면 True.
    """
    state = _state(link)
    return bool(state.get("canceled_at")) and state.get("cancel_scope") == CANCEL_SCOPE_PARTIAL


def claim_blocked_rows(links: list[ExternalOrderLink]) -> list[ExternalOrderLink]:
    """네이버 클레임이 걸려 **불가역 호출을 보내면 안 되는** 상품주문 (판정 SSOT).

    판정은 :func:`mapping.blocks_irreversible` 한 벌이다 — :func:`_claim_guard` 와 같은 술어.
    우리가 낸 부분 취소(:func:`is_partial_canceled`)는 **여기서 빼지 않는다**: 호출자가
    두 목록을 각각 제외하므로, 여기서 빼면 다음 수집에서 그 행에 ``CANCEL_DONE`` 이 붙었을 때
    어느 목록에도 안 들어가 발송 대상에 그대로 남는다.

    Args:
        links: 한 집의 링크들(또는 그 부분집합).

    Returns:
        클레임이 걸려 대상에서 빼야 할 행 목록(입력 순서 보존).
    """

    return [row for row in links
            if blocks_irreversible(extract_claim(row.raw_snapshot or {}))]


def cancel_locks_household_state(state: dict[str, Any]) -> bool:
    """이 fulfillment 상태가 **집 전체를 잠그는 취소 표식**인가.

    ``cancel_scope`` 가 ``partial`` 이 아닌 취소 — ``household`` 또는 **키가 없는 옛 표식**
    (2026-09-11 이전 취소는 전부 집 단위였다) — 은 오늘처럼 집 전체를 막는다. 모르는 표식을
    부분으로 읽어 발송을 열면 취소한 상품주문에 불가역 호출이 나간다.

    Args:
        state: :func:`_state` 결과(``triage_state['fulfillment']``).

    Returns:
        집을 잠가야 하면 True.
    """
    return bool(state.get("canceled_at")) and state.get("cancel_scope") != CANCEL_SCOPE_PARTIAL


def cancel_lock(links: list[ExternalOrderLink]) -> bool:
    """이 집이 취소 때문에 **통째로 잠겼는가** — 화면 ``canceled`` 배지의 술어.

    집 단위 취소 표식이 하나라도 있거나, 부분 취소만으로도 **전부** 취소돼 남은 행이 없으면
    잠긴 것이다. 부분 취소 행이 섞였을 뿐 남은 행이 있으면 잠기지 않는다(결정 5).

    Args:
        links: 한 집의 링크 전부.

    Returns:
        잠겼으면 True. 빈 목록은 False.
    """
    if any(cancel_locks_household_state(_state(row)) for row in links):
        return True
    return bool(links) and all(_state(row).get("canceled_at") for row in links)


def addon_return_covered(link: ExternalOrderLink,
                         scope_ids: frozenset[str]) -> bool:
    """이 **추가구성상품**이 본품 반품의 선행조건을 이미 채웠는가 (규격 감사 F2).

    판매자센터 FAQ 3880 은 본상품을 반품하려면 그 본상품의 추가구성 상품을 **모두
    접수하여** 처리하라고 적는다. 커머스API 도 같은 말을 오류로 돌려준다 —
    ``추가상품 반품진행 후, 본 상품 반품진행을 할 수 있습니다.`` (2026-09-01 사고 원문).

    "채웠다"로 인정하는 축은 셋이고, 각각 다른 사실이라 합칠 수 없다:

    * **이번에 함께 나간다** — 지금 만드는 대상 목록(``scope_ids``) 안에 있다.
    * **우리가 이미 보냈다** — 반품 축 ``requested_at`` 또는 취소 축 ``canceled_at``.
      네이버 스냅샷은 수집 시점 사실이라, 접수 직후 재수집 전에는 클레임 상태가 아직
      비어 있다. 우리 표식을 안 보면 그 창에서 멀쩡한 본품이 막힌다.
    * **네이버에 돈이 되돌아가는 클레임이 걸려 있다** — 취소·반품이 요청·처리중·완료
      중 하나. 교환은 대체품이 다시 나가므로 인정하지 않는다(추가구성상품이 살아 있다).
      거부(``rejected``)와 **모르는 상태**(빈 단계)도 인정하지 않는다 — 불가역 경로에서
      모르는 값은 충족으로 읽지 않는다.

    Args:
        link: 추가구성상품 링크 1건.
        scope_ids: 이번에 반품 접수를 보낼 ``productOrderId`` 집합.

    Returns:
        선행조건을 채웠으면 True.
    """

    if str(link.external_id) in scope_ids:
        return True
    if _return_state(link).get("requested_at") or _state(link).get("canceled_at"):
        return True
    claim = extract_claim(link.raw_snapshot or {})
    if (claim.get("phase") or "") not in (CLAIM_PHASE_REQUESTED, CLAIM_PHASE_PROGRESS,
                                          CLAIM_PHASE_DONE):
        return False
    return claim_kind(claim) in MONEY_BACK_CLAIM_KINDS


def addon_return_gap(links: list[ExternalOrderLink],
                     scope: list[ExternalOrderLink]) -> list[ExternalOrderLink]:
    """본품을 반품하는데 **함께 가지 않는 추가구성상품**을 준다 (규격 감사 F2).

    :func:`claim_call_order` 는 순서만 세운다 — 대상에 든 것들 사이의 순서다. 규격은
    그 위에 **범위** 조건을 하나 더 건다: 본상품을 반품하려면 그 본상품의 추가구성
    상품이 전부 처리돼 있어야 한다(판매자센터 FAQ 3880). 그 검사가 없던 자리가
    감사 F2 다.

    **왜 미리 막는가.** 네이버가 어차피 거절할 텐데 왜 우리가 먼저 막느냐 — 거절이
    본품에만 오기 때문이다. 대상에 든 추가구성상품은 그사이 **접수에 성공**하고, 그건
    되돌릴 수 없다. 그 결과가 2026-09-01 사고의 모양 그대로다: 추가상품만 환불되고
    본품이 남는다. 그래서 이 검사에 걸리면 **한 건도 보내지 않는다** — 부분 전송이
    바로 그 사고다.

    **집 전체 all-or-nothing(RC3)의 부활이 아니다.** 축이 다르다. RC3 는 "형제가 이미
    끝났으니 남은 본품도 못 보낸다"였고 여기는 "함께 보내야 할 것이 빠졌다"다. 이미
    끝난 형제는 :func:`addon_return_covered` 가 충족으로 읽으므로, 사고 복구 경로
    (추가상품 3건 ``RETURN_DONE`` + 본품 하나 남음)는 그대로 열려 있다.

    **본품별로 나누지 않는다.** 어느 추가구성상품이 어느 본품의 것인지는
    :mod:`...attribution` 의 **추정**이라, 불가역 경로의 판정을 거기 묶지 않는다
    (:func:`claim_call_order` 의 같은 규율). 집 전체를 보는 것은 그 상위집합이다 —
    추정이 틀려도 규격 위반을 놓치지 않는다. 대신 **더 자주 막는다**: 반품과 무관한
    다른 본품의 추가구성상품이 미발송이어도 걸린다. 불가역 경로에서는 그쪽이 안전측이고,
    막힌 집은 판매자센터에서 처리한다.

    **취소 축도 검사한다**(결정 4, 2026-09-11, 안전측). FAQ 3880 은 반품 문서지만 인용
    문장이 "반품/취소 처리하셔야 합니다"로 취소를 함께 적고, 위반 시 거절은 본품에만 오며
    이미 나간 추가구성상품 취소는 되돌릴 수 없다. :func:`cancel_order` 와
    :func:`plan_claim_scope` 가 반품과 **같은 이 함수**를 부른다. 순서(:func:`claim_call_order`)는
    #1321 이 취소까지 함께 적으므로 이미 지켜진다.

    Args:
        links: 집 전체 링크.
        scope: 이번에 반품 접수를 보낼 링크 목록.

    Returns:
        선행조건을 못 채운 추가구성상품 목록(수집 순서). 대상에 본품이 없으면 빈 목록 —
        추가구성상품만 반품하는 것은 규격이 막지 않는다(사고가 그 반대 방향이었다).
    """
    if not any(not _is_addon_link(row) for row in scope):
        return []
    scope_ids = frozenset(str(row.external_id) for row in scope)
    return [row for row in links
            if _is_addon_link(row) and not addon_return_covered(row, scope_ids)]
