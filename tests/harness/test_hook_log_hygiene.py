"""런타임 로그 위생 회귀 테스트.

커버:
  - CLAUDE_HOOK_LOG: 동시 writer 유실 0 · 캡 로테이션 (`hook_log_utils.append_with_rotation`)
  - track_edits: 트리밖 편집은 EDIT_LOG·pending_verify 모두 미기록 (commonpath 판정)
  - track_edits: 트리 안 .py는 pending_verify 에만 기록 (EDIT_LOG 는 2026-11-30 부터 안 쓴다)
  - AI_STATUS 상단 소비 예산 · "진행 중" 섹션 사망 항목 금지 (v2 T4)

SESSION_LOG · EDIT_LOG 포맷 시험은 2026-11-30 걷어내기 3차로 그 기록과 함께 없앴다.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

# session_start 훅이 지시하는 AI_STATUS 소비 범위(Read limit) 및 그 문자 예산.
AI_STATUS_HEAD_LINES = 40
AI_STATUS_HEAD_MAX_CHARS = 4000

# hook_log_utils를 sys.path 오염 없이 격리 로드 (고유 모듈명 사용).
_HLU_PATH = REPO_ROOT / "tools" / "harness" / "hook_log_utils.py"
_spec = importlib.util.spec_from_file_location("hook_log_utils_hygiene_test", _HLU_PATH)
assert _spec is not None and _spec.loader is not None
hlu = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hlu)


def _load_hook(module_name: str, relative_path: str):
    """`.claude/hooks/*` 모듈을 fresh 로드하고 sys.path/shared_utils를 복원한다."""
    module_path = REPO_ROOT / relative_path
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    saved_path = list(sys.path)
    saved_shared = sys.modules.get("shared_utils")
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path[:] = saved_path
        if saved_shared is not None:
            sys.modules["shared_utils"] = saved_shared
        else:
            sys.modules.pop("shared_utils", None)
    return module


# --- 훅 로그 동시 쓰기 ------------------------------------------------------
def test_concurrent_append_loses_no_line(tmp_path: Path) -> None:
    """동시 12 writer 유실 0 — 무잠금 RMW 유실 회귀 방지(파일락 + 원자 교체)."""
    log = tmp_path / "CLAUDE_HOOK_LOG.md"
    ids = [f"c{i:03d}" for i in range(12)]

    with ThreadPoolExecutor(max_workers=12) as pool:
        list(pool.map(lambda sid: hlu.append_with_rotation(str(log), f"- line {sid}", 300), ids))

    found = set(re.findall(r"- line (\S+)", log.read_text(encoding="utf-8")))
    assert found == set(ids), f"유실/중복 발생: missing={set(ids) - found}"
    assert (tmp_path / "CLAUDE_HOOK_LOG.md.lock").exists(), "파일락이 사용되지 않았다"


def test_append_with_rotation_keeps_newest_lines(tmp_path: Path) -> None:
    """캡을 넘기면 오래된 앞줄부터 잘리고 최신 줄이 남는다."""
    log = tmp_path / "CLAUDE_HOOK_LOG.md"
    for i in range(8):
        hlu.append_with_rotation(str(log), f"- line {i}", 5)

    lines = log.read_text(encoding="utf-8").splitlines()
    assert lines == [f"- line {i}" for i in range(3, 8)]


# --- v2 T4: AI_STATUS 소비 예산 --------------------------------------------
def _ai_status_lines() -> list[str]:
    """docs/AI_STATUS.md 전체 라인을 반환한다."""
    return (REPO_ROOT / "docs" / "AI_STATUS.md").read_text(encoding="utf-8").splitlines()


def test_ai_status_head_budget() -> None:
    """session_start가 지시하는 상단 40줄이 4,000자를 넘으면 안 된다(컨텍스트 예산)."""
    head = _ai_status_lines()[:AI_STATUS_HEAD_LINES]
    size = sum(len(line) + 1 for line in head)
    assert size <= AI_STATUS_HEAD_MAX_CHARS, (
        f"AI_STATUS 상단 {AI_STATUS_HEAD_LINES}줄이 {size}자 "
        f"(예산 {AI_STATUS_HEAD_MAX_CHARS}자) — live 섹션을 상단으로 올리고 "
        f"장문 블롭은 '## 기록 보관'으로 이관하라"
    )


def test_no_dead_tasks_in_active_section() -> None:
    """`## 진행 중` 섹션에 종료된 항목(`**종료**` 포함 라인)이 남아 있으면 안 된다."""
    dead: list[str] = []
    in_section = False
    for line in _ai_status_lines():
        if line.startswith("## "):
            in_section = line.strip() == "## 진행 중"
            continue
        if in_section and "**종료**" in line:
            dead.append(line.strip())
    assert not dead, f"'진행 중'에 종료 항목 잔존: {dead}"


# --- track_edits 트리밖 누수 ----------------------------------------------
def _setup_proj(tmp_path: Path):
    """tmp 프로젝트 트리 + runtime 디렉터리를 만들어 반환한다."""
    proj = tmp_path / "proj"
    runtime = proj / "docs" / "harness" / "runtime"
    runtime.mkdir(parents=True, exist_ok=True)
    return proj, runtime


def test_track_edits_skips_out_of_tree(tmp_path: Path, monkeypatch) -> None:
    """트리밖 .py 편집은 EDIT_LOG·pending_verify 모두 기록하지 않는다."""
    module = _load_hook("track_edits_tree_out", ".claude/hooks/track_edits.py")
    proj, runtime = _setup_proj(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    outfile = outside / "global_memory.py"
    outfile.write_text("x = 1", encoding="utf-8")

    monkeypatch.setattr(module, "get_project_root", lambda: str(proj))
    monkeypatch.setattr(module, "harness_runtime_path", lambda *p: str(runtime.joinpath(*p)))
    monkeypatch.setattr(
        module,
        "read_stdin_json",
        lambda: {
            "tool_name": "Edit",
            "session_id": "sess0001",
            "tool_input": {"file_path": str(outfile)},
        },
    )

    module.main()

    assert not (runtime / "EDIT_LOG.md").exists(), "out-of-tree edit must not touch EDIT_LOG"
    assert not (runtime / ".claude_pending_verify.json").exists(), (
        "out-of-tree .py must not pollute the Stop gate pending file"
    )


def test_track_edits_records_in_tree_py(tmp_path: Path, monkeypatch) -> None:
    """트리 안 .py 편집은 pending_verify 에 기록되고 EDIT_LOG 는 만들지 않는다."""
    module = _load_hook("track_edits_in_tree", ".claude/hooks/track_edits.py")
    proj, runtime = _setup_proj(tmp_path)
    infile = proj / "foms" / "api" / "thing.py"
    infile.parent.mkdir(parents=True, exist_ok=True)
    infile.write_text("y = 2", encoding="utf-8")

    monkeypatch.setattr(module, "get_project_root", lambda: str(proj))
    monkeypatch.setattr(module, "harness_runtime_path", lambda *p: str(runtime.joinpath(*p)))
    monkeypatch.setattr(
        module,
        "read_stdin_json",
        lambda: {
            "tool_name": "Write",
            "session_id": "sess0001",
            "tool_input": {"file_path": str(infile)},
        },
    )

    module.main()

    pending = runtime / ".claude_pending_verify.json"
    assert not (runtime / "EDIT_LOG.md").exists(), "Claude track_edits 는 EDIT_LOG 를 쓰지 않는다"
    assert pending.exists()
    state = json.loads(pending.read_text(encoding="utf-8"))
    assert "foms/api/thing.py" in state["files"]
    assert state["session_id"] == "sess0001"
