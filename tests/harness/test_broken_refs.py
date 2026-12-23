"""끊어진 이름 검사(tools/qa/broken_refs.py)가 정말 잡는지 본다.

코드 사본에 13가지를 일부러 망가뜨리고, 검사가 그것을 모두, 그리고 그것만 짚는지 확인한다.
멀쩡한 코드에서 통과하는지는 harness-ci.yml 의 '끊어진 이름 검사' 단계가 푸시마다 본다.
"""
from __future__ import annotations

import io
import os
import re
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "tools/qa/broken_refs.py"
LOST_NAME = "\n\ndef _plant():\n    from foms.services.datetime_kst import no_such_name\n    return no_such_name\n"
# (파일, 원래 글자, 바꿀 글자, 검사가 짚어야 할 글자). 원래 글자가 비어 있으면 파일 끝에 붙인다.
BREAKS = [
    ("foms/services/datetime_kst.py", "", LOST_NAME, r"datetime_kst\.no_such_name"),
    ("foms/services/jobs/tasks.py", "def create_list_thumb_for_key(", "def create_list_thumb_for_key2(",
     r"tasks\.create_list_thumb_for_key "),
    ("scripts/maintenance/run_cs_loop.py", "import resolve_environment ", "import resolve_environment_x ", r"resolve_environment_x"),
    ("foms/services/notifications/installer_pay_inquiry_notice.py", "def notify_inquiry_created(", "def notify_inquiry_created2(",
     r"\.notify_inquiry_created "),
    ("foms/services/shipment/packing_access.py", "def can_write_packing(", "def can_write_packing2(", r"\.can_write_packing "),
    ("foms/web/auth/routes.py", "fallback = url_for('order_pages.index')", "fallback = url_for('no.such')", r"url_for\('no\.such'\)"),
    ("templates/auth/login.html", "url_for('auth.register')", "url_for('no.such2')", r"url_for\('no\.such2'\)"),
    ("templates/orders/dashboard.html", "dashboard_main.html", "dashboard_mainx.html", r"dashboard_mainx\.html"),
    ("templates/brain/ds/item.html", "import type_icons", "import type_iconsx", r"매크로 type_iconsx"),
    ("templates/admin/admin.html", "notices.css", "noticesx.css", r"noticesx\.css"),
    ("templates/admin/notices/form.html", "", "{% if %}", r"form\.html:\d+ 컴파일 실패"),
    ("static/js/orders/erp-as-cancel.js", "", "\nfunction ( {\n", r"erp-as-cancel\.js:\d+ "),
]


def copy_of_head(folder: Path) -> None:
    """커밋된 코드를 빈 폴더에 푼다(작업 폴더는 건드리지 않는다)."""
    packed = subprocess.run(["git", "archive", "HEAD", ".", ":!tests"], cwd=ROOT, capture_output=True, check=True)
    with tarfile.open(fileobj=io.BytesIO(packed.stdout)) as archive:
        archive.extractall(folder, filter="data")


def plant(root: Path) -> list[str]:
    """13가지를 망가뜨리고, 검사가 짚어야 할 글자를 돌려준다."""
    for name, old, new, _ in BREAKS:
        text = (root / name).read_text(encoding="utf-8")
        assert old in text, f"망가뜨릴 자리가 없어졌습니다. 이 시험의 표를 지금 코드에 맞춰 주세요: {name} — {old}"
        (root / name).write_text(text.replace(old, new, 1) if old else text + new, encoding="utf-8")
    for sheet in sorted((root / "static/css").rglob("*.css")):
        text = sheet.read_text(encoding="utf-8")
        broken, count = re.subn(r"^(@import[^\n]*?)\.css", r"\1_lost.css", text, count=1, flags=re.M)
        if count:
            sheet.write_text(broken, encoding="utf-8")
            return [found for *_, found in BREAKS] + [r"_lost\.css"]
    raise AssertionError("@import 가 있는 css 가 하나도 없습니다.")


def test_every_planted_break_is_found(tmp_path: Path) -> None:
    copy_of_head(tmp_path)
    expected = plant(tmp_path)
    env = {**os.environ, "DATABASE_URL": "sqlite:///:memory:", "SECRET_KEY": "probe"}
    done = subprocess.run([sys.executable, "-X", "utf8", "-W", "ignore", str(CHECKER), "--root", str(tmp_path)],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=600)
    report = [line for line in done.stdout.splitlines() if line.startswith("    ")]
    assert len(expected) == 13
    assert [found for found in expected if not re.search(found, "\n".join(report))] == [], done.stdout[-4000:] + done.stderr[-2000:]
    assert [line for line in report if not re.search("|".join(expected), line)] == []
    assert done.returncode == 1
