"""워커 정지 감시 — 큐가 멎은 것을 사람이 화면에서 먼저 발견하지 않게 한다.

2026-09-08 운영 사고: WORKER 컨테이너가 죽어 큐가 11분 멎는 동안 아무도 몰랐다. 사용자가
반응 없는 [발주확인] 버튼을 6번 누르고 나서야 발견됐다. 같은 일이 2026-02(워커 offline),
2026-08-31(SIDEFX 미배포)에도 있었고 **세 번 다 사용자가 먼저 찾았다**.

**감시자가 어디서 도는가가 이 모듈의 핵심 결정이다.** WORKER 안에서 돌면 워커가 죽을 때
같이 죽어 아무 말도 못 한다. 그래서 별도 컨테이너인 SIDEFX(``run_domain_side_effect_outbox``)
에 얹었다 — 5초 루프를 이미 돌고 있고, 판정 재료인 ``side_effect_worker_heartbeats`` 를
이미 읽는다. web 에 얹지 않은 이유는 replica 가 둘이라 같은 알림이 두 번 나가기 때문이다.

판정은 새 규칙을 만들지 않는다. 예산의 정본은
:func:`foms.services.sidefx_worker.effective_heartbeat_budget` 하나다 — readiness 게이트도
이 감시자도 그 함수만 부른다. 각자 등록부를 읽던 시절 감시자는 등록부 900 고정, readiness 는
신고 간격 x 3(5400)으로 같은 하트비트를 보고 반대로 말했고, 그것이 2026-09-08 15분 주기
헛알림 왕복의 원인이었다.
"""
from __future__ import annotations

import datetime
import logging
import os
from typing import Any, Optional

from foms.services.datetime_kst import now_utc_naive
from foms.services.notifications.recipients import fan_out_new_notification
from foms.services.sidefx_worker import (
    SERVICE_WORKER,
    WORKER_KIND_GEOCODE_SWEEP,
    WORKER_KIND_NAVER_AUTO_DISPATCH,
    WORKER_KIND_NAVER_ORDER_SYNC,
    WORKER_KIND_NAVER_SETTLE_SYNC,
    WORKER_KIND_NOTIFICATION_ESCALATION,
    WORKER_KIND_RQ_WORKER,
    _declared_interval,
    effective_heartbeat_budget,
    kinds_for_service,
)
from models import Notification, SideEffectWorkerHeartbeat, SystemSetting

logger = logging.getLogger(__name__)

#: WORKER 컨테이너 소속 루프 전부 — 등록부(:data:`~foms.services.sidefx_worker.WORKER_KIND_SPECS`)의
#: ``service="worker"`` 표시에서 뽑는다. 손으로 적던 시절 4종이 빠졌다(새 루프를 등록해도 감시
#: 목록에 안 넣었다). 이 컨테이너가 죽으면 이들이 **함께** 멎는다 — 그래서 묶어서 본다.
#: SIDEFX 소속(DELIVERY/EXPIRY_SCAN/RETENTION)은 감시자 자신이 사는 컨테이너라, 밤 작업(cron)은
#: 하루 한 번이라 이 1분 감시 대상이 아니다(밤 작업은 하트비트 조회 ops 가 본다).
WATCHED_KINDS: tuple[str, ...] = kinds_for_service(SERVICE_WORKER)

#: 원래부터 감시하던 여섯 종류. 이들은 하트비트가 아무리 묵어도 "꺼진 루프" 로 빼지 않고 늘 엄격하게
#: 본다(멎은 것을 놓치면 안 되는 핵심 루프). 목록이 열 종류로 늘 때 뒤에 붙은 나머지(SHARE_CONSULT_SMS ·
#: CS_LOOP · CS_REALTIME · CS_IMAGE_READ)만 폐기 문턱을 적용한다.
CORE_WATCHED_KINDS: tuple[str, ...] = (
    WORKER_KIND_RQ_WORKER,
    WORKER_KIND_NAVER_ORDER_SYNC,
    WORKER_KIND_NAVER_AUTO_DISPATCH,
    WORKER_KIND_NAVER_SETTLE_SYNC,
    WORKER_KIND_NOTIFICATION_ESCALATION,
    WORKER_KIND_GEOCODE_SWEEP,
)

#: 폐기 문턱(초). 핵심 여섯 밖의 루프가 이보다 오래 하트비트를 안 남겼으면 예전에 돌다 꺼진 것으로 보고
#: 멈춤 판정에서 뺀다. 묵은 행이 늘 stale 로 세어져 "멈춤" 상태에 붙어 있으면, 상태가 바뀔 때만 알리는
#: 이 감시가 진짜 멈춤(전이 없음)을 놓친다. 기본 7일.
RETIRED_AFTER_ENV = "FOMS_WORKER_WATCHDOG_RETIRED_AFTER_SECONDS"
DEFAULT_RETIRED_AFTER_SECONDS = 7 * 24 * 3600

#: 이 프로세스가 이미 로그에 남긴 폐기 종류 — 1분마다 같은 줄을 찍지 않는다.
_LOGGED_RETIRED: set[str] = set()

#: 마지막으로 알린 상태를 담는 SystemSetting 키. 이 값이 있어야 **전이에서만** 알린다.
SETTING_KEY = "worker_watchdog_state"

#: 알림 유형(멎음). push P1 집합에 등재해야 화면을 안 보고 있어도 닿는다(push_sender).
#: 상수 이름은 그대로 둔다 — 밖에서 이 이름을 "멎음 유형"으로 읽고 있다.
NOTIFICATION_TYPE = "WORKER_STALLED"

#: 알림 유형(복구). 멎음과 **다른 유형**이어야 push 제목·본문이 갈린다 — push_sender 가
#: Notification 에서 볼 수 있는 축은 is_urgent(둘 다 False)와 notification_type 뿐이라,
#: 같은 유형을 쓰면 복구 push 가 "멈췄습니다" 를 그대로 반복한다(2026-09-08).
#: 이 유형도 P1 집합에 들어간다 — 같은 tag 로 잠금화면의 "멈췄다" 배너를 교체해야
#: 그 배너가 거짓인 채 남지 않는다.
NOTIFICATION_TYPE_RECOVERED = "WORKER_RECOVERED"

#: 게이트 env. 기본은 **켬** — ``0`` 같은 끄는 값을 줘야 꺼진다(2026-12-21 · 꺼져 있던 동안
#: 켜는 것을 잊은 것이 빈틈이었다).
ENABLED_ENV = "FOMS_WORKER_WATCHDOG_ENABLED"

_FALSY = frozenset({"0", "false", "no", "off"})

_TITLE_STALLED = "자동 처리가 멈췄습니다"
_TITLE_RECOVERED = "자동 처리가 다시 시작됐습니다"


def is_enabled() -> bool:
    """감시자가 켜져 있는가(기본 켬 — ``FOMS_WORKER_WATCHDOG_ENABLED=0`` 이어야 꺼진다)."""
    return (os.environ.get(ENABLED_ENV) or "").strip().lower() not in _FALSY


def retired_after_seconds() -> int:
    """폐기 문턱(초). env 가 없거나 숫자가 아니거나 0 이하면 기본 7일."""
    try:
        value = int((os.environ.get(RETIRED_AFTER_ENV) or "").strip())
    except ValueError:
        return DEFAULT_RETIRED_AFTER_SECONDS
    return value if value > 0 else DEFAULT_RETIRED_AFTER_SECONDS


def evaluate_worker_health(session: Any, *,
                           now: Optional[datetime.datetime] = None) -> dict:
    """WORKER 소속 루프의 생존을 판정한다(읽기 전용).

    하트비트 **행이 아예 없는** kind 는 stale 로 세지 않는다. 그 루프가 게이트 off 라
    한 번도 안 뜬 경우와 죽은 경우를 표만 보고 구분할 수 없기 때문이다 — 죽은 것으로
    치면 게이트를 꺼 둔 기능마다 알림이 나간다.

    Args:
        session: SQLAlchemy 세션.
        now: 판정 기준 시각(UTC naive). 생략하면 지금.

    핵심 여섯 종류(:data:`CORE_WATCHED_KINDS`) 밖의 루프는 하트비트가 폐기 문턱(:func:`retired_after_seconds`)
    보다 오래 묵었으면 꺼진 루프로 보고 멈춤 판정에서 뺀다(``retired_kinds`` 에 싣고 로그에 한 번 남긴다).

    Returns:
        ``{"stalled": bool, "stale_kinds": [...], "retired_kinds": [...], "ages": {kind: seconds},
        "checked_at": iso}``.
    """
    now = now or now_utc_naive()
    rows = {hb.worker_kind: hb for hb in session.query(SideEffectWorkerHeartbeat).all()}
    ages: dict[str, int] = {}
    stale: list[str] = []
    retired: list[str] = []
    retired_after = retired_after_seconds()
    for kind in WATCHED_KINDS:
        hb = rows.get(kind)
        if hb is None or hb.last_heartbeat_at is None:
            continue
        age = max(0, int((now - hb.last_heartbeat_at).total_seconds()))
        ages[kind] = age
        if age >= effective_heartbeat_budget(kind, _declared_interval(hb.metadata_json)):
            if kind not in CORE_WATCHED_KINDS and age >= retired_after:
                retired.append(kind)
                if kind not in _LOGGED_RETIRED:
                    _LOGGED_RETIRED.add(kind)
                    logger.warning("[worker-watchdog] %s 하트비트가 %d초째 없어 꺼진 루프로 보고 감시에서 뺍니다"
                                   "(폐기 문턱 %d초 · %s)", kind, age, retired_after, RETIRED_AFTER_ENV)
                continue
            stale.append(kind)
    return {"stalled": bool(stale), "stale_kinds": stale, "retired_kinds": retired,
            "ages": ages, "checked_at": now.isoformat()}


def _read_state(session: Any) -> dict:
    """마지막으로 알린 상태."""
    row = session.get(SystemSetting, SETTING_KEY)
    value = row.setting_value if row is not None else None
    return value if isinstance(value, dict) else {}


def _write_state(session: Any, value: dict) -> None:
    """알린 상태를 남긴다(다음 회차가 전이인지 판정하는 근거)."""
    row = session.get(SystemSetting, SETTING_KEY)
    if row is None:
        session.add(SystemSetting(setting_key=SETTING_KEY, setting_value=value,
                                  description="워커 정지 감시가 마지막으로 알린 상태"))
        return
    row.setting_value = value


def _message(health: dict, *, stalled: bool) -> str:
    """사람이 읽는 한 줄. 무엇이 몇 분째 멎었는지까지 말한다."""
    if not stalled:
        return "멈췄던 자동 처리가 다시 시작됐습니다. 밀려 있던 요청은 순서대로 처리됩니다."
    parts = []
    for kind in health["stale_kinds"]:
        minutes = max(1, round(health["ages"].get(kind, 0) / 60))
        parts.append(f"{kind}({minutes}분째)")
    return ("워커가 응답하지 않아 발주확인·발송처리·정산 동기화 같은 작업이 처리되지 않고 "
            "쌓이는 중입니다 — " + ", ".join(parts) + ". 버튼을 다시 눌러도 소용없습니다.")


def _notify(session: Any, health: dict, *, stalled: bool,
            now: datetime.datetime) -> Optional[int]:
    """관리자 전원에게 알림 1건. 사건 1건 = Notification 1행 + 수신자별 state.

    멎음과 복구는 **서로 다른 유형**으로 남긴다. 휴대폰 push 는 알림 행에서
    notification_type 말고는 둘을 가를 재료가 없어, 같은 유형이면 복구 알림까지
    "멈췄습니다" 로 나간다.

    Args:
        session: SQLAlchemy 세션(커밋은 호출부).
        health: :func:`evaluate_worker_health` 결과.
        stalled: 멈춘 상태로 전이했으면 True, 다시 돌기 시작했으면 False.
        now: 기준 시각.

    Returns:
        만든 알림 id.
    """
    notif = Notification(
        order_id=None,
        notification_type=NOTIFICATION_TYPE if stalled else NOTIFICATION_TYPE_RECOVERED,
        target_type="ROLE",
        target_role="ADMIN",
        # is_urgent=True 는 에스컬레이션 스윕을 부른다 — 사람이 아니라 인프라 사건이라
        # 상급자 에스컬레이션 대상이 아니다. 대신 push P1 집합으로 화면 밖까지 닿게 한다.
        is_urgent=False,
        title=_TITLE_STALLED if stalled else _TITLE_RECOVERED,
        message=_message(health, stalled=stalled),
        is_read=False,
        created_at=now,
    )
    session.add(notif)
    session.flush()
    fan_out_new_notification(session, notif, actor_user_id=None)
    return int(notif.id)


def run_watchdog_once(session: Any, *, now: Optional[datetime.datetime] = None,
                      notify: bool = True) -> dict:
    """1회 판정. **상태가 바뀔 때만** 알린다.

    같은 상태가 이어지는 동안 조용한 것이 계약이다 — 1분마다 "아직 멎어 있음"을 보내면
    알림 센터가 그 한 종류로 덮여 다른 알림이 안 보인다([[알림 단위]] 함정과 같은 결).

    Args:
        session: SQLAlchemy 세션. 커밋은 **호출부**가 한다.
        now: 판정 기준 시각.
        notify: False 면 판정만 하고 알림을 만들지 않는다(점검·테스트용).

    Returns:
        ``{"health": {...}, "changed": bool, "notification_id": int|None}``.
    """
    now = now or now_utc_naive()
    health = evaluate_worker_health(session, now=now)
    previous = _read_state(session)
    was_stalled = bool(previous.get("stalled"))
    changed = was_stalled != health["stalled"]

    notification_id = None
    if changed and notify:
        notification_id = _notify(session, health, stalled=health["stalled"], now=now)
        logger.warning("[worker-watchdog] 상태 전이: stalled=%s kinds=%s",
                       health["stalled"], health["stale_kinds"])

    # **매 회차 기록한다.** 전이 때만 쓰면 모든 게 정상인 동안 이 감시자가 도는지 아닌지
    # 아무 흔적이 없다 — 게이트를 켰는지, 배포가 됐는지, 프로세스가 살았는지를 확인할
    # 길이 사라진다(감시자가 자기 생존을 안 남기는 것은 감시 대상의 결함과 같은 결함이다).
    # ``changed_at`` 은 전이 때만 움직인다 — "언제부터 이 상태인가" 를 잃지 않는다.
    _write_state(session, {
        "stalled": health["stalled"],
        "stale_kinds": health["stale_kinds"],
        "changed_at": now.isoformat() if changed else previous.get("changed_at"),
        "checked_at": now.isoformat(),
    })
    return {"health": health, "changed": changed, "notification_id": notification_id}
