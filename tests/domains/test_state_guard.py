"""STATE-GUARD-01 — main-stage / overlay direct-writer inventory + release gate.

Seals order state mutation behind the canonical engine. The scanner
(:mod:`tools.harness.state_writer_scan`) finds every *direct* assignment to the
order main axis (``order.status`` / ``workflow.stage`` / ``erp_stage_code``
mirror) or its overlays (``shipment.logistics_status`` / ``workflow.hold``) and
classifies each against the canonical allowlist. This suite enforces:

- the scanner detects each main/overlay write shape and ignores look-alikes
  (another model's ``.status``, the ``production["hold"]`` sub-overlay);
- every writer is classified CANONICAL / CONSTRUCTOR / AUDITED_BACKFILL /
  EXTERNAL — no writer is un-classified;
- the inventory is built in place from a fresh scan (not committed since
  2026-11-30);
- the EXTERNAL count is pinned by ``_EXTERNAL_BASELINE`` — a new direct writer
  that a STATE packet has not migrated to the canonical engine fails the
  release gate;
- canonical/constructor/backfill files carry no EXTERNAL writer.

Release target (SSOT report ~line 1073): ``EXTERNAL == 0`` — every state write
routes through the canonical engine. The current baseline is the residual count
reported to owner packets; the no-growth gate keeps it from growing.
"""

import ast
import importlib.util
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SCANNER_PATH = _REPO_ROOT / "tools" / "harness" / "state_writer_scan.py"
_ALLOWLIST_PATH = _REPO_ROOT / "docs" / "harness" / "foms_state_writer_allowlist.json"

#: 무성장 게이트 기준선 — 정본 엔진을 거치지 않고 주문 단계 · 상태를 직접 고치는 자리(EXTERNAL)의 수.
#: **줄이는 것은 언제나 허용**(줄었으면 이 상수를 새 값으로 내려 잠근다), 늘리는 것은 red 다.
#: 새 쓰기는 정본 엔진(transition_order / stage_override / as_cycle_service)으로 보낸다.
#: 그래도 EXTERNAL 로 둬야 하면 이 숫자를 **일부러** 올리고 까닭을 이 주석에 한 줄 남긴다.
#: 2026-11-30: 커밋해 둔 인벤토리(JSON)와 `(경로, 줄 번호, 종류)` 로 견주던 것을 이 상수로 바꿨다 —
#: 줄 번호가 밀릴 때마다 JSON 을 다시 커밋해야 했고, 자동 재생성이 새 EXTERNAL 을 기준으로 삼았다.
#: 19 에서 22 로 올린 까닭: 수정 제작이 단계를 쓰는 세 자리가 새 코드
#: ``production_steps/service/rework.py`` 에도 있다. 옛 ``foms/api/production/orders.py`` 를
#: 지우면 다시 19 로 내린다.
#: 22 → 41 (2026-12-27): 새 주문 구역이 옛 코드와 나란히 있어 같은 쓰기 19건이 두 벌이다. 옛 코드를 지우면 열아홉을 도로 뺀다.
_EXTERNAL_BASELINE = 41


def _load_scanner():
    """Import the standalone scanner module (``tools/`` is not a package)."""
    spec = importlib.util.spec_from_file_location("state_writer_scan", _SCANNER_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


scan_mod = _load_scanner()


@pytest.fixture(scope="module")
def fresh_scan():
    return scan_mod.scan()


@pytest.fixture(scope="module")
def inventory(fresh_scan):
    """``fresh_scan`` 으로 만든 인벤토리 문서(커밋본은 2026-11-30 에 없앴다)."""
    return scan_mod.build_inventory(fresh_scan)


# --------------------------------------------------------------------------- #
# Scanner correctness (synthetic).
# --------------------------------------------------------------------------- #

def _classify_src(source: str) -> list:
    """Classify every assignment target in a source snippet."""
    tree = ast.parse(source)
    out = []
    for node in ast.walk(tree):
        for target in scan_mod._assignment_targets(node):
            out.append(scan_mod._classify_target(target))
    return out


def test_scanner_detects_main_axis_writes():
    """order.status / erp_stage_code mirror / workflow.stage subscript are main."""
    assert _classify_src("order.status = 'X'") == [("attr_status", "MAIN")]
    assert _classify_src("order.original_status = 'X'") == [("attr_status", "MAIN")]
    assert _classify_src("order.erp_stage_code = v") == [("attr_stage_mirror", "MAIN")]
    assert _classify_src("order.erp_stage_updated_at = v") == [("attr_stage_mirror", "MAIN")]
    assert _classify_src("wf['stage'] = v") == [("subscript_stage", "MAIN")]
    assert _classify_src("workflow['stage_updated_at'] = v") == [("subscript_stage", "MAIN")]
    assert _classify_src("structured_data['workflow']['stage'] = v") == [("subscript_stage", "MAIN")]


def test_scanner_detects_overlay_writes():
    """logistics_status and workflow.hold subscripts are the two overlays."""
    assert _classify_src("shipment['logistics_status'] = v") == [("subscript_logistics", "LOGISTICS")]
    assert _classify_src("workflow['hold'] = {}") == [("subscript_hold", "HOLD")]
    assert _classify_src("wf['hold'] = {}") == [("subscript_hold", "HOLD")]


def test_scanner_ignores_lookalikes():
    """Other models' .status and the production['hold'] sub-overlay are not order state."""
    assert _classify_src("run.status = 'COMPLETED'") == [None]
    assert _classify_src("attempt.status = 'READY'") == [None]
    assert _classify_src("log.status = 'accepted'") == [None]
    assert _classify_src("production['hold'] = {}") == [None]  # production sub-overlay, not workflow.hold
    assert _classify_src("cfg['stage_name'] = v") == [None]  # different key
    assert _classify_src("row['logistics'] = v") == [None]  # partial key, not logistics_status


def test_classify_site_allowlist_vs_external():
    """A canonical path inherits its classification; any other path is EXTERNAL."""
    allow = scan_mod.load_allowlist()
    canon, owner, _ = scan_mod._classify_site(
        "foms/services/orders/order_transition_service.py", allow
    )
    assert canon == "CANONICAL" and owner
    ext, ext_owner, _ = scan_mod._classify_site(
        "foms/api/some/new_endpoint.py", allow
    )
    assert ext == "EXTERNAL" and ext_owner  # synthetic external is caught + owner-tagged


# --------------------------------------------------------------------------- #
# Inventory drift + classification completeness.
# --------------------------------------------------------------------------- #

def test_every_writer_is_classified(fresh_scan):
    """No writer may be un-classified (every site carries a valid classification)."""
    valid = set(scan_mod.CLASSIFICATIONS)
    for r in fresh_scan:
        assert r["classification"] in valid, f"bad classification: {r}"
        assert r["axis"] in (scan_mod.AXIS_MAIN, scan_mod.AXIS_LOGISTICS, scan_mod.AXIS_HOLD)


def test_canonical_files_have_no_external(fresh_scan):
    """Every writer in an allowlisted file is canonical/constructor/backfill, never EXTERNAL."""
    allow_paths = {e["path"] for e in scan_mod.load_allowlist()}
    for r in fresh_scan:
        if r["path"] in allow_paths:
            assert r["classification"] != "EXTERNAL", (
                f"allowlisted file yielded EXTERNAL: {r['path']}:{r['lineno']}"
            )


def test_allowlisted_sites_are_canonical(fresh_scan):
    """The canonical engine's own writes are classified CANONICAL (allowlist wired)."""
    engine = [
        r for r in fresh_scan
        if r["path"] == "foms/services/orders/order_transition_service.py"
    ]
    assert engine, "expected the canonical engine to contain state writes"
    assert all(r["classification"] == "CANONICAL" for r in engine)
    create = [r for r in fresh_scan if r["path"] == "foms/services/orders/order_create.py"]
    assert create and all(r["classification"] == "CONSTRUCTOR" for r in create)


# --------------------------------------------------------------------------- #
# Release gate.
# --------------------------------------------------------------------------- #

def test_no_new_external_writers(fresh_scan):
    """EXTERNAL writers must not grow (release gate, no-growth baseline).

    A new direct state write that bypasses the canonical engine turns this suite
    red. Shrinking is always allowed -- lock the win in by lowering the constant.
    """
    external = [r for r in fresh_scan if r["classification"] == "EXTERNAL"]
    sites = ", ".join(f"{r['path']}:{r['lineno']}" for r in external)
    assert len(external) <= _EXTERNAL_BASELINE, (
        f"EXTERNAL state writers grew {_EXTERNAL_BASELINE} -> {len(external)}. "
        "Migrate the new write to the canonical engine (transition_order / "
        "stage_override / as_cycle_service), or -- only if it is genuinely "
        "canonical-equivalent -- allowlist its file with a justified reason. "
        f"Current EXTERNAL sites: {sites}"
    )
    assert len(external) == _EXTERNAL_BASELINE, (
        f"EXTERNAL state writers shrank {_EXTERNAL_BASELINE} -> {len(external)}. "
        f"Good -- lock the win in: set _EXTERNAL_BASELINE = {len(external)}."
    )


def test_every_external_site_has_owner(inventory):
    """Each residual EXTERNAL writer names the STATE packet responsible for it."""
    for s in inventory["external_sites"]:
        assert s["owner"], f"EXTERNAL without owner: {s['path']}:{s['lineno']}"


def test_baselines_present(inventory):
    """Inventory records scan size + classification distribution for auditing."""
    assert inventory["packet"] == "STATE-GUARD-01"
    assert inventory["baselines"]["total"] == len(inventory["writers"])
    assert inventory["baselines"]["external"] == len(inventory["external_sites"])
    assert sum(inventory["classification_counts"].values()) == len(inventory["writers"])
