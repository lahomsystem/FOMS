"""태블릿 실측 양식에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다.

양식은 눕힌 태블릿에서만 보인다. 저장하는 주소는 다른 구역의 것이라 답을 따로 견주지 않고, 눌러서 저장된 주문을 견준다.
"""
from __future__ import annotations

from tools.qa.area_profiles import AreaProfile, BehaveRun, ScreenRun

PROFILE = AreaProfile(
    page="/erp/measurement",
    root=".foms-tablet-measure-split",
    fixture="measure",
    tests="measure_form.txt",
    new_mark="dist/measure-form.js",
    screens=(ScreenRun("main", "measure_form_screens.txt"),),
    behave=(
        BehaveRun("look", "measure_form", ("lists", "tabs", "cards")),
        BehaveRun("save", "measure_form", ("order_fields", "items", "conversion", "save_and_done", "refused", "leave_unsaved"))))
