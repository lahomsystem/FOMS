"""제작 단계 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 제작 단계의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import ApiRun, AreaProfile, Get

PAGE = "/erp/production/home"


def stage_addresses(_get: Get) -> list[str]:
    """주문 번호가 드는 주소는 스테이징의 자료를 몰라 빼고 화면만 연다."""
    return [PAGE]


PROFILE = AreaProfile(
    page=PAGE,
    root="[data-foms-production-home]",
    windows=".modal.show, dialog[open]",
    fixture="production_floor",
    tests="production_steps.txt",
    away="/erp/dashboard",
    api=(
        ApiRun("write", "production_steps_write.txt"),
        ApiRun("write-pg", "production_steps_write.txt", pg=True)),
    stage_addresses=stage_addresses)
