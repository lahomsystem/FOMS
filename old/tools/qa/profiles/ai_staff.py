"""AI 직원 구역에서 견줄 것. 이 구역은 답만 준다. 화면(뇌 화면의 AI 직원 탭)은 10번 구역이 옮긴다."""
from __future__ import annotations

from tools.qa.area_profiles import ApiRun, AreaProfile

PROFILE = AreaProfile(
    page="/brain?tab=agents",
    root="[data-ai-staff]",
    new_mark=None,
    fixture="ai_staff",
    tests="ai_staff.txt",
    api=(
        ApiRun("read", "ai_staff_read.txt"),
        ApiRun("read-pg", "ai_staff_read.txt", pg=True),
        ApiRun("write", "ai_staff_write.txt"),
        ApiRun("write-pg", "ai_staff_write.txt", pg=True)))
