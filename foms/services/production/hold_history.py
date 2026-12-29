"""생산 보류를 풀 때 까닭을 이력에 남긴다. 전이 엔진도 읽는 파일이라 생산의 다른 코드를 가져다 쓰지 않는다."""

from __future__ import annotations

from typing import Any

from foms.services.datetime_kst import now_utc_naive

#: 보류 이력(hold_history) 캡 — 완료 후에도 보존되는 해제된 보류 기록(최근 20건 유지).
PRODUCTION_HOLD_HISTORY_CAP = 20


def append_hold_history(production: dict[str, Any], released_by: str | None) -> None:
    """보류 해제 직전, active hold 를 hold_history 에 보존한다(완료 후 이력 소실 방지).

    보류 해제 2경로(hold API 직접 해제 · 전이 게이트 release)가 공유한다. 호출 시점의
    ``production['hold']`` 가 active 면 ``{reason, at(보류 시작), released_at(now),
    released_by}`` 를 ``production['hold_history']`` 리스트에 append 하고 최근
    ``PRODUCTION_HOLD_HISTORY_CAP`` 건만 유지한다. active 가 아니면 아무것도 하지
    않는다(빈 해제·중복 append 방지). 호출부가 이 함수 뒤에 hold 를 초기화한다.

    :param production: ``sd['production']`` dict(호출부의 deepcopy 작업 사본 내부 참조).
    :param released_by: 해제자 이름(``user.name`` 또는 None).
    """
    hold = production.get("hold")
    if not (isinstance(hold, dict) and hold.get("active")):
        return
    history = production.get("hold_history")
    if not isinstance(history, list):
        history = []
    history.append(
        {
            "reason": hold.get("reason") or "",
            "at": hold.get("at"),
            "released_at": now_utc_naive().isoformat(),
            "released_by": released_by,
        }
    )
    if len(history) > PRODUCTION_HOLD_HISTORY_CAP:
        history = history[-PRODUCTION_HOLD_HISTORY_CAP:]
    production["hold_history"] = history
