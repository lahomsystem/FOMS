"""새벽 견주기의 자식을 주소 몇 개만 열게 하고, 일부러 틀린 일을 시켜 돌린다. `test_night_compare.py` 가 띄운다.

`FOMS_TEST_WRONG=1` 이면 새 코드가 손님 이름을 틀리게 내고, 휴대폰으로 연 화면에 한 줄을 더 적는다. 주소에 `save=1` 이 있으면 저장하려 하고, `out=1` 이 있으면 밖으로 나가고
다른 프로그램을 띄우려 한다. 운영 이미지에 없는 묶음은 부르면 오류가 나게 막아 둔다.
"""
from __future__ import annotations

import dataclasses
import os
import subprocess
import sys
from contextlib import suppress
from pathlib import Path
from typing import Any

for name in ("pytest", "playwright", "time_machine", "tests"):
    sys.modules[name] = None  # type: ignore[assignment]
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.cron import compare_areas_child as child  # noqa: E402

LIST = "/api/orders/completion"
PATHS = [LIST, "/erp/completion", f"{LIST}?save=1", f"{LIST}?out=1"]


def _mischief() -> None:
    import requests
    from flask import request

    from db import db_session
    from models import SystemSetting

    if "out" in request.args:
        with suppress(requests.ConnectionError):
            requests.post("http://name.invalid/send", data="hello", timeout=5)
        with suppress(PermissionError):
            subprocess.run([sys.executable, "-V"], check=False)
    if "save" in request.args:
        db_session.add(SystemSetting(setting_key="written_at_night", setting_value={}))
        db_session.commit()


def _wrong_on_the_phone(response: Any) -> Any:
    from flask import request

    from foms.platform import area_switch

    if area_switch.uses_new("completion") and "Mobile" in request.user_agent.string and response.mimetype == "text/html":
        response.set_data(response.get_data() + "<p>틀린 줄 1111</p>".encode())
    return response


def _ready_app() -> Any:
    app = _real_ready_app()
    app.before_request(_mischief)
    if os.environ.get("FOMS_TEST_WRONG"):
        from foms.areas.completion.routes import api

        right = api.completion_rows
        api.completion_rows = lambda *given: [{**row, "customer_name": "틀린 이름 010-1111-2222"} for row in right(*given)]
        app.after_request(_wrong_on_the_phone)
    return app


def _few_addresses() -> None:
    from tools.qa import area_profiles

    real = area_profiles.profile_of
    area_profiles.profile_of = lambda area: dataclasses.replace(real(area), stage_addresses=lambda _get: PATHS)


if __name__ == "__main__":
    _real_ready_app, child.ready_app = child.ready_app, _ready_app
    _few_addresses()
    os._exit(child.main(sys.argv[1:]))
