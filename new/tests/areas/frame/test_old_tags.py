"""새 묶음의 이름을 옛 파일 이름으로 되돌리는 표가 맞는지 본다.

옛 파일 이름으로 화면을 보는 시험이 모두 이 표를 거치므로, 표가 틀리면 그 시험들이 엉뚱한 것을 보고 통과한다.
"""

from __future__ import annotations

import json
import re
from collections import Counter

import pytest

from db import db_session
from foms.core.area import one_job
from models import PARTNER_ROLE, PartnerOrg, User
from tests.support.asset_urls import REPO_ROOT, STATIC_ROOT
from tests.support.frame_paths import INLINE_BEFORE, OLD_FILES, with_old_tags
from tests.support.v3_shell_cohort import login_cohort_admin

SRC = re.compile(r'<(?:script|link)\b[^>]*?\b(?:src|href)="/static/([^"?]+)\?v=')
PHONE = {"foms_ptr": "coarse", "foms_vw": "narrow", "foms_scr": "915"}
TABLET = {"foms_ptr": "coarse", "foms_vw": "wide", "foms_scr": "1180"}


def test_every_bundle_is_listed():
    """새로 내보내는 묶음은 모두 표에 있고, 표가 가리키는 옛 파일은 모두 있다."""
    entries = json.loads((REPO_ROOT / "frontend/frame/entries.json").read_text(encoding="utf-8"))
    made = {name if name.endswith(".css") else f"{name}.js" for group in entries.values() for name in group}
    assert {f"frame-{name}" for name in [*OLD_FILES, *INLINE_BEFORE]} == made
    assert not [old for olds in OLD_FILES.values() for old in olds if not (STATIC_ROOT / old).is_file()]


def _files(client, path: str, switches: str, monkeypatch: pytest.MonkeyPatch) -> Counter[str]:
    monkeypatch.setenv("FOMS_NEW_AREAS", switches)
    with one_job():
        response = client.get(path)
    assert response.status_code == 200, path
    html = response.get_data(as_text=True)
    assert ("dist/frame-" in html) is bool(switches)
    return Counter(SRC.findall(with_old_tags(html)))


@pytest.mark.parametrize("cookies", [{}, PHONE, TABLET], ids=["pc", "phone", "tablet"])
@pytest.mark.parametrize("path", [
    "/erp/dashboard", "/erp/measurement", "/erp/drawing-workbench", "/erp/production/home", "/erp/construction/dashboard",
    "/erp/shipment", "/erp/as", "/erp/completion", "/add", "/wdcalculator",
])
def test_new_page_loads_the_same_old_files(client, monkeypatch, path, cookies):
    """새 화면의 묶음을 옛 이름으로 펼치면 옛 화면이 싣는 파일과 수까지 같다."""
    login_cohort_admin(client, monkeypatch, "old-tags")
    for name, value in cookies.items():
        client.set_cookie(name, value, domain="localhost")
    _assert_same_files(client, path, monkeypatch)


def test_partner_page_loads_the_same_old_files(client, monkeypatch):
    """협력사 화면은 우리 메뉴 없이 따로 뜨지만 바탕 모양은 같은 옛 파일을 싣는다."""
    org = PartnerOrg(name="시험 협력사", is_active=True)
    db_session.add(org)
    db_session.flush()
    person = User(username="old-tags-partner", password="x", role=PARTNER_ROLE, team=None, name="홍길동", partner_org_id=org.id)
    db_session.add(person)
    db_session.commit()
    with client.session_transaction() as session:
        session["user_id"] = person.id
    _assert_same_files(client, "/partner", monkeypatch)


def _assert_same_files(client, path: str, monkeypatch: pytest.MonkeyPatch) -> None:
    old, new = (_files(client, path, switches, monkeypatch) for switches in ("", "frame"))
    kept = {f"dist/frame-{name}" for name in INLINE_BEFORE}
    assert {name: count for name, count in new.items() if name not in kept} == dict(old)
