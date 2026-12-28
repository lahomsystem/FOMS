"""요청 하나가 어떤 조각을 캐시에서 읽고 어떤 조각을 다시 셈했는지 적어 두는 진단."""

from __future__ import annotations

import logging
from typing import Final

from flask import g, has_request_context

logger = logging.getLogger("foms.services.common.dashboard_cache")

# 슬라이스 관측(진단) — 요청 하나가 어떤 슬라이스를 hit/miss 했고 재계산에 몇 ms 를
# 썼는지 모은다. 로그만으로는 배포 환경별 로그 접근 권한에 막혀 확인이 어려워, 라우트가
# 이 값을 진단 헤더로 노출할 수 있게 한다(진단용이며 권한 판정에 쓰지 않는다). 값은 슬라이스명·결과·ms 뿐이라 업무 데이터가 없다.
_SLICE_OBS_KEY: Final[str] = "_foms_dash_slice_obs"


def record_slice_observation(slice_name: str, result: str, compute_ms: int) -> None:
    """요청 컨텍스트에 슬라이스 관측을 누적한다(진단 전용, 실패 무시).

    요청 밖(잡·스크립트)에서 호출되면 Flask 컨텍스트가 없으므로 조용히 건너뛴다 —
    관측 실패가 대시보드 응답을 깨뜨려선 안 된다.

    Args:
        slice_name: summary_counts 등 슬라이스 이름.
        result: hit | miss | bypass | ...
        compute_ms: 재계산에 쓴 밀리초(hit 은 0).
    """
    try:
        if not has_request_context():
            return
        observations = getattr(g, _SLICE_OBS_KEY, None)
        if observations is None:
            observations = []
            setattr(g, _SLICE_OBS_KEY, observations)
        observations.append((slice_name, result, int(compute_ms)))
    except Exception:  # noqa: BLE001 — 진단 실패는 응답에 영향을 주지 않는다
        logger.debug("[DashCache] slice observation skipped", exc_info=True)


def format_slice_observations() -> str:
    """이번 요청의 슬라이스 관측을 헤더 값 한 줄로 만든다.

    Returns:
        ``summary_counts=miss:87;attachment_counts=hit:0`` 형태. 관측이 없으면 빈 문자열.
    """
    try:
        if not has_request_context():
            return ""
        observations = getattr(g, _SLICE_OBS_KEY, None) or []
        return ";".join(f"{name}={result}:{ms}" for name, result, ms in observations)
    except Exception:  # noqa: BLE001 — 진단 실패는 응답에 영향을 주지 않는다
        logger.debug("[DashCache] slice observation format skipped", exc_info=True)
        return ""
