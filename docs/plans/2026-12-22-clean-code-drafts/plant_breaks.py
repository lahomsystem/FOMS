"""코드 사본에 이름 끊어짐 13가지를 일부러 심는다. ``broken_refs.py`` 가 모두 잡는지 볼 때 쓴다.

쓰는 법: ``git archive`` 로 떠 둔 빈 폴더의 사본 경로를 준다. 작업 폴더(.git 이 있는 곳)에는 심지 않는다.
"""
import re
import sys
from pathlib import Path

LOST_NAME = "\n\ndef _plant():\n    from foms.services.datetime_kst import no_such_name\n    return no_such_name\n"
# (파일, 원래 글자, 바꿀 글자). 원래 글자가 비어 있으면 파일 끝에 붙인다.
BREAKS = [
    ("foms/services/datetime_kst.py", "", LOST_NAME),
    ("foms/services/jobs/tasks.py", "def create_list_thumb_for_key(", "def create_list_thumb_for_key2("),
    ("scripts/maintenance/run_cs_loop.py", "import resolve_environment ", "import resolve_environment_x "),
    ("foms/services/notifications/installer_pay_inquiry_notice.py", "def notify_inquiry_created(", "def notify_inquiry_created2("),
    ("foms/services/shipment/packing_access.py", "def can_write_packing(", "def can_write_packing2("),
    ("foms/web/auth/routes.py", "fallback = url_for('order_pages.index')", "fallback = url_for('no.such')"),
    ("templates/auth/login.html", "url_for('auth.register')", "url_for('no.such2')"),
    ("templates/orders/dashboard.html", "dashboard_main.html", "dashboard_mainx.html"),
    ("templates/brain/ds/item.html", "import type_icons", "import type_iconsx"),
    ("templates/admin/admin.html", "notices.css", "noticesx.css"),
    ("templates/admin/notices/form.html", "", "{% if %}"),
    ("static/js/orders/erp-as-cancel.js", "", "\nfunction ( {\n"),
]


def plant(root: Path) -> int:
    """사본에 심고 심은 개수를 돌려준다. 심을 자리가 없으면 멈춘다."""
    if (root / ".git").exists():
        raise SystemExit("작업 폴더에는 심지 않습니다. git archive 로 뜬 사본을 주세요.")
    for name, old, new in BREAKS:
        text = (root / name).read_text(encoding="utf-8")
        if old not in text:
            raise SystemExit(f"심을 자리를 찾지 못했습니다: {name} — {old}")
        (root / name).write_text(text.replace(old, new, 1) if old else text + new, encoding="utf-8")
    sheets = sorted((root / "static/css").rglob("*.css"))
    sheet = next(p for p in sheets if re.search(r"^@import", p.read_text(encoding="utf-8"), re.M))
    text = sheet.read_text(encoding="utf-8")
    sheet.write_text(re.sub(r"^(@import[^\n]*?)\.css", r"\1x.css", text, count=1, flags=re.M), encoding="utf-8")
    return len(BREAKS) + 1


if __name__ == "__main__":
    print(f"{plant(Path(sys.argv[1]))}가지를 심었습니다.")
