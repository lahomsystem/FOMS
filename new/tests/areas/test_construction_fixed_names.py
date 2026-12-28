"""시공 구역에서 바꾸면 안 되는 이름을 글자 그대로 굳힌다.

여기 있는 글자는 이미 저장된 주문 · 영수증 · 캐시와 열려 있는 화면이 읽는다. 하나라도 달라지면 앞서 저장한 것을
못 알아보거나, 옛 코드로 되돌렸을 때 새 코드가 적은 값을 못 읽는다.
"""

from __future__ import annotations

import importlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from foms.areas.construction_home.service import counts
from foms.areas.construction_work.schemas import policy, undo
from foms.areas.construction_work.service import requests, undo_record, visit_fail, visit_partial, visit_parts
from foms.services.orders.item_construction_done import DONE_KEY, apply_done_marks

ROOT = Path(__file__).resolve().parents[2]

ENDPOINTS = {
    "construction_home": {"erp_construction_page.erp_construction_dashboard"},
    "construction_work": {
        "erp_orders_construction.api_construction_start",
        "erp_orders_construction.api_construction_complete",
        "erp_orders_construction.api_construction_evidence",
        "erp_orders_construction.api_construction_evidence_remove",
        "erp_orders_construction.api_construction_fail",
        "erp_orders_construction.api_construction_undo",
        "erp_orders_construction.api_construction_visit_items",
    },
    "as_installer": {
        "as_installer_board.api_as_installer_board",
        "erp_as_page.erp_as_installer_detail",
        "erp_orders_as.api_as_installer_done",
        "erp_orders_as.api_as_installer_done_patch",
        "erp_orders_as.api_as_installer_done_cancel",
        "erp_orders_as.api_as_installer_verdict",
    },
}


@pytest.mark.parametrize("area", sorted(ENDPOINTS))
def test_endpoints(area: str) -> None:
    """주소의 이름. 권한표와 다른 화면의 링크가 이 이름으로 찾는다."""
    assert set(importlib.import_module(f"foms.areas.{area}.routes").NEW_VIEWS) == ENDPOINTS[area]


def test_names_written_on_receipts_and_events() -> None:
    """영수증 · 이벤트 · 관리자 기록에 적히는 이름."""
    assert (policy.POLICY_START, policy.POLICY_COMPLETE, policy.POLICY_REWORK) == (
        "STATE_CONSTRUCTION_START", "STATE_CONSTRUCTION_COMPLETE", "STATE_CONSTRUCTION_REWORK")
    assert (undo.POLICY_CONSTRUCTION_UNDO, undo.EVENT_CONSTRUCTION_UNDONE) == ("STATE_CONSTRUCTION_UNDO", "CONSTRUCTION_UNDONE")
    assert visit_parts.POLICY_VISIT == "STATE_CONSTRUCTION_VISIT"
    assert visit_fail._POLICY_CONSTRUCTION_VISIT_FAIL == "STATE_CONSTRUCTION_VISIT_FAIL"
    assert visit_parts._RESPONSE_KEY == "construction_response"
    assert visit_parts.ITEM_CONSTRUCTION_DONE == "ITEM_CONSTRUCTION_DONE"
    assert visit_partial.CONSTRUCTION_VISIT_DONE == "CONSTRUCTION_VISIT_DONE"
    assert (policy.START_ROUTE, policy.COMPLETE_ROUTE) == (
        "erp_orders_construction.api_construction_start", "erp_orders_construction.api_construction_complete")


def test_names_on_undo_records() -> None:
    """취소 기록에 적히는 처리 이름과 되돌리는 칸. 이미 저장된 기록을 이 이름으로 읽는다."""
    assert set(undo.LABELS) == {"start", "visit", "complete", "fail", "as", "as_again"}
    assert (undo.KEEP, undo.KEEP_EVIDENCE) == (5, "keep_evidence")
    assert undo.PATHS == (
        ("construction", "evidence"), ("schedule", "construction", "date"), ("schedule", "construction", "rescheduled"),
        ("schedule", "construction", "reschedule_reason"), ("workflow", "rework_reason"))


def test_shape_of_an_undo_record(monkeypatch: Any) -> None:
    """취소 기록 한 줄의 칸 이름."""
    monkeypatch.setattr(undo_record, "last_event_id", lambda _db, _order_id: 3)
    monkeypatch.setattr(undo_record, "read_main_stage", lambda _order: "COMPLETED")
    doc: dict[str, Any] = {}
    row = undo_record._entry(None, SimpleNamespace(id=7), doc, {"stage": "CONSTRUCTION"}, action="complete", user_id=1,
                             day="2026-12-16", attempt_id="a")
    undo_record._push(doc, row)
    assert set(row) == {"id", "action", "at", "by_id", "attempt_id", "stage_before", "stage_after", "day", "before", "after",
                        "marked", "as_count", "remake_id", "event_id"}
    assert doc == {"construction": {"undo": [row]}}


def test_shape_of_evidence_and_done_marks() -> None:
    """시공 사진 칸과 제품마다의 '시공 끝' 표시. 수당 계산도 이 값을 읽는다."""
    assert requests.fresh_evidence() == {"before": [], "after": []}
    doc = {"items": [{"item_uid": "u1", "product_name": "붙박이장"}]}
    apply_done_marks(doc, ["idx:0", "u1"], day_iso="2026-12-16", at_iso="2026-12-16T14:00:00+09:00", user_id=1,
                     user_name="홍길동", attempt_id=9)
    assert DONE_KEY == "item_construction_done"
    ((_uid, mark),) = doc[DONE_KEY].items()
    assert mark == {"date": "2026-12-16", "at": "2026-12-16T14:00:00+09:00", "by_user_id": 1, "by_name": "홍길동",
                    "source": visit_parts.SOURCE_VISIT, "attempt_id": 9}


def test_request_fingerprints() -> None:
    """같은 요청이 또 왔는지 알아보는 지문. 달라지면 배포 직전에 누른 요청이 한 번 더 처리된다."""
    assert requests.scope_hash("CONSTRUCTION_START", 7) == "c30fe50e281ccbeeb5ad28b832d510dcb79110a4ca83304c1a0a5b32e0523670"
    assert requests.request_hash({"나": 1, "a": None}) == "863fa465bb22cb29f1a5fffb0a96220d1b1c976cd6a71553cbe1e053a83d60d6"


def test_cache_names(monkeypatch: Any) -> None:
    """캐시 칸의 이름과 지문. 옛 화면과 새 화면이 같은 숫자를 함께 쓴다."""
    asked: list[tuple[Any, ...]] = []
    monkeypatch.setattr(counts, "build_dashboard_cache_key", lambda *parts: asked.append(parts) or "칸")
    monkeypatch.setattr(counts, "get_or_compute_dashboard_slice",
                        lambda _key, _ttl, _count, **names: asked.append(tuple(names.values())) or {})
    monkeypatch.setattr(counts, "apply_construction_list_scope_filter", lambda *_parts: None)
    everyone = SimpleNamespace(mine_only=False, partner_org=None, user=None)
    mine = SimpleNamespace(mine_only=True, partner_org=None, user=SimpleNamespace(id=4, role="STAFF", team="CONSTRUCTION"))
    monkeypatch.setattr(counts, "is_list_freelancer", lambda _user: False)
    counts.read_summary(None, everyone, [])  # type: ignore[arg-type]
    counts.read_summary(None, mine, [9, 2])  # type: ignore[arg-type]
    counts.read_attachment_counts(None, [SimpleNamespace(id=5), SimpleNamespace(id=1)])
    version = counts.KEY_VERSION
    shared = {"v": version, "scope": "construction_stage", "partner_org": None}
    assert asked == [
        ("construction", "summary_counts", {**shared, "mine": False}), ("construction", "summary_counts"),
        ("construction", "summary_counts", {**shared, "mine": True, "uid": 4, "role": "STAFF", "split": [2, 9]}),
        ("construction", "summary_counts"),
        ("construction", "attachment_counts", {"v": version, "ids": [1, 5]}), ("construction", "attachment_counts"),
    ]


COMMANDS = {
    "CONSTRUCTION_COMPLETE": ["STATE_CONSTRUCTION_COMPLETE", "CONSTRUCTION_COMPLETED", ["CONSTRUCTION"], ["COMPLETED"]],
    "CONSTRUCTION_REWORK": ["STATE_CONSTRUCTION_REWORK", "CONSTRUCTION_REWORKED", ["CONSTRUCTION"],
                            ["DRAWING", "MEASURE", "PRODUCTION", "CONSTRUCTION"]],
}
OLD_MODULES = ("foms.api.construction.orders", "foms.api.construction.undo", "foms.api.construction.visit_fail")


@pytest.mark.parametrize("new_first", [True, False])
def test_commands_do_not_depend_on_import_order(new_first: bool) -> None:
    """옛 파일과 새 파일을 어느 쪽부터 읽어도 명령이 같은 값으로 한 번만 등록된다."""
    groups = [["foms.areas.construction_work.routes"], list(OLD_MODULES)]
    # 채널톡 파일 둘은 옛날부터 서로를 불러서, 이 파일을 먼저 읽어야 한다. 앱도 늘 이 차례로 읽는다.
    names = ["foms.services.channel_client"] + [name for group in (groups if new_first else groups[::-1]) for name in group]
    code = (f"import importlib, json\nfor name in {names!r}: importlib.import_module(name)\n"
            "from foms.services.orders.order_transition_service import COMMAND_REGISTRY as R\n"
            "print('등록 ' + json.dumps({k: [c.policy_id, c.event_type, c.from_values, c.to_values]"
            " for k, c in R.items() if k.startswith('CONSTRUCTION')}))")
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", cwd=ROOT,
                          env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=180, check=False)
    line = next((row for row in done.stdout.splitlines() if row.startswith("등록 ")), None)
    assert line, done.stderr[-2000:]
    found = json.loads(line.removeprefix("등록 "))
    assert {name: found[name] for name in COMMANDS} == COMMANDS
    assert found["CONSTRUCTION_UNDO"][:2] == ["STATE_CONSTRUCTION_UNDO_STAGE", "CONSTRUCTION_STAGE_RESTORED"]


def test_name_kept_in_the_browser() -> None:
    """AS 를 끝낸 뒤 다시 연 화면이 읽는 칸. 열려 있던 옛 화면과 새 화면이 같은 이름을 쓴다."""
    text = (ROOT / "frontend/construction_home/site/as-send.ts").read_text(encoding="utf-8")
    assert re.search(r"MSG_KEY = '([^']+)'", text).group(1) == "foms-asdone-msg"  # type: ignore[union-attr]
