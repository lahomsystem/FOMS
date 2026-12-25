"""실측 현황에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import AreaProfile

PROFILE = AreaProfile(
    page="/erp/measurement",
    root=".erp-measurement-dashboard",
    fixture="measure",
    tests="measure.txt",
)
