"""전화번호를 끊는 모양이 서버 · 주문 화면 · 협력사 발주 화면에서 같다.

화면 두 곳은 10자리를 늘 3-3-4 로 끊어, 02 번호 주문을 열고 다른 칸만 저장해도 ``02-0000-0000`` 이 ``020-000-0000`` 으로
바뀌었다(2026-12-25). 서버(``format_phone_filter``)는 2026-11-08 에 고쳤는데 화면은 그대로였다.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from foms.services.erp_template_filters import format_phone_filter

ROOT = Path(__file__).resolve().parents[2]
NUMBERS = ["0200000000", "020-000-0000", "01000000000", "0100000000", "0310000000", "03100000000", "050700000000"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node 필요")
def test_screens_split_phone_numbers_like_the_server() -> None:
    done = subprocess.run(
        ["node", str(ROOT / "tests/support/erp_order_phone_node_checks.js"), json.dumps(NUMBERS)],
        capture_output=True, encoding="utf-8", timeout=60, check=False,
    )
    assert done.returncode == 0, done.stderr
    shown = json.loads(done.stdout.strip().splitlines()[-1])
    assert shown == [[format_phone_filter(number)] * 2 for number in NUMBERS]


def test_order_screen_has_one_phone_formatter() -> None:
    """주문 수정 화면이 같은 함수를 따로 두면 한쪽만 고쳐진다."""
    page = (ROOT / "templates/orders/edit_order.html").read_text(encoding="utf-8")
    assert "function formatPhoneAuto" not in page
