"""채널톡 연결이 준비됐는지 살핀다."""

import logging
import os
import traceback

from foms.areas.channel_push.queries.delivery import (
    check_legacy_only_success_after_cutover,
    get_delivery_metrics,
    get_queue_backlog,
)
from foms.core.db import get_db
from foms.core.jobs import get_rq_runtime_status

logger = logging.getLogger("foms.api.channel.channel_integration")


#: 켜고 끄는 기능과, 그것을 정하는 환경변수.
_FLAG_ENVS = {
    'push': 'CHANNEL_PUSH_ENABLED',
    'command': 'CHANNEL_COMMAND_ENABLED',
    'wam': 'CHANNEL_WAM_ENABLED',
    'webhook': 'CHANNEL_WEBHOOK_ENABLED',
    'inbound_create': 'CHANNEL_INBOUND_CREATE_ENABLED',
    'write_action': 'CHANNEL_WRITE_ACTION_ENABLED',
}
#: 채널톡과 이어지려면 있어야 하는 환경변수.
_NEEDED_ENVS = ('CHANNEL_APP_SECRET', 'CHANNEL_ID', 'CHANNEL_SIGNING_KEY', 'FOMS_BASE_URL')


def _raw_env(name: str, default: str) -> str:
    """환경변수를 적힌 그대로 읽는다. 빈칸만 적힌 값도 적힌 것으로 치고, 빈 글도 기본값으로 바꾸지 않는다."""
    return os.environ.get(name, default)  # noqa: FOMS1 — env_text 는 앞뒤 빈칸을 떼고 빈 글을 기본값으로 바꾸어 답이 달라진다


def _early_violations(flags: dict) -> list[str]:
    """함께 켜야 하는 기능을 빠뜨린 것."""
    violations = []
    if flags['inbound_create'] and not flags['webhook']:
        violations.append('INBOUND_CREATE_REQUIRES_WEBHOOK')
    if flags['write_action'] and not (flags['command'] or flags['wam']):
        violations.append('WRITE_ACTION_REQUIRES_COMMAND_OR_WAM')
    return violations


def _worker_verdict(flags: dict, worker_count: int, is_known: bool) -> str | None:
    """뒷일을 맡는 워커가 모자라면 ``fail``, 세지 못했으면 ``degraded``, 문제가 없으면 None.

    세는 일은 잠깐씩 실패한다. 세지 못한 것을 0대로 읽으면 멀쩡한 연결이 고장으로 나온다.
    """
    if not (flags['push'] or flags['webhook']):
        return None
    if not is_known:
        return 'degraded'
    return 'fail' if worker_count < 1 else None


def _verdict(flags: dict, environment: dict, worker_count: int, is_known: bool, drift: int) -> tuple[str, list[str]]:
    """연결 상태(``ready`` · ``degraded`` · ``fail``)와 어긴 것의 이름."""
    violations = _early_violations(flags)
    if not environment['FOMS_BASE_URL']:
        return 'fail', violations
    if (flags['command'] or flags['webhook']) and not environment['CHANNEL_SIGNING_KEY']:
        return 'fail', [*violations, 'INBOUND_FEATURES_REQUIRE_SIGNING_KEY']
    worker = _worker_verdict(flags, worker_count, is_known)
    if worker == 'fail' or violations:
        return 'fail', violations
    if worker == 'degraded' or drift > 0:
        return 'degraded', violations
    return 'ready', violations


def _measured(flags: dict, environment: dict, security: dict) -> dict:
    """대기열과 DB 를 살펴 상태 답을 만든다."""
    db = get_db()
    queue_runtime = get_rq_runtime_status()
    queue_state = queue_runtime['state']
    worker_count = queue_runtime['worker_count']
    # 셀 수 있었는지 적혀 있지 않으면 센 것으로 본다.
    is_known = bool(queue_runtime.get('worker_count_known', True))

    backlog_count = get_queue_backlog(db)
    drift = check_legacy_only_success_after_cutover(db)
    metrics = get_delivery_metrics(db)
    readiness, violations = _verdict(flags, environment, worker_count, is_known, drift)
    return {
        'readiness': readiness,
        'environment': environment,
        'flags': flags,
        'flag_violations': violations,
        'queue': {
            'state': queue_state,
            'worker_count': worker_count,
            'worker_count_known': is_known,
            'backlog_count': backlog_count,
        },
        'metrics': metrics,
        'security': security,
        'legacy_only_success_after_cutover': drift,
    }


def _unmeasured(flags: dict, environment: dict, security: dict) -> dict:
    """살피다가 오류가 났을 때의 상태 답."""
    return {
        'readiness': 'fail',
        'environment': environment,
        'flags': flags,
        'flag_violations': ['CHANNEL_HEALTH_CHECK_FAILED'],
        'queue': {
            'state': 'unknown',
            'worker_count': 0,
            'worker_count_known': False,
            'backlog_count': 0,
        },
        'metrics': {},
        'security': security,
        'legacy_only_success_after_cutover': 0,
        'error': '상태를 확인하지 못했습니다. 잠시 뒤 다시 해 주세요.',
    }


def _evaluate_channel_readiness() -> tuple[dict, int]:
    """채널톡 연결이 준비됐는지와 그 까닭을 모은다.

    환경변수가 있는지, 어떤 기능을 켰는지, 워커와 밀린 일이 얼마나 되는지까지 담는다. 로그인하지 않은
    사람에게 무엇을 가릴지는 부르는 쪽이 정한다. 워커를 세지 못했으면 ``fail`` 대신 ``degraded`` 로 답하고,
    세지 못했다는 것은 ``queue.worker_count_known`` 에 적는다.

    Returns:
        ``(답, 상태 번호)``. ``ready`` · ``degraded`` 는 200, ``fail`` 은 503.
    """
    flags = {name: _raw_env(env, 'false').lower() == 'true' for name, env in _FLAG_ENVS.items()}
    environment = {name: bool(_raw_env(name, '')) for name in _NEEDED_ENVS}
    security = {
        'signature_verification': True,
        'replay_window_seconds': int(_raw_env('CHANNEL_REPLAY_WINDOW_SECONDS', '300')),
    }
    try:
        payload = _measured(flags, environment, security)
        return payload, 200 if payload['readiness'] != 'fail' else 503
    except Exception as e:  # noqa: BLE001 — 상태를 보는 주소는 무엇이 고장 나도 답을 해야 한다
        logger.error("[ChannelTalk Health] failed: %s\n%s", e, traceback.format_exc())
        return _unmeasured(flags, environment, security), 503
