"""EDIT_LOG Session 컬럼 계약 테스트.

커버:
  - append_edit_row 4컬럼 기록 / 구세대 3컬럼 행 혼재 시 기존 소비자 파싱 무손상
  - dedup: 같은 파일·같은 세션은 skip 유지, 같은 파일·다른 세션은 기록
  (Claude `track_edits` 는 2026-11-30 부터 EDIT_LOG 를 쓰지 않는다 — 그 시험은 뺐다)

모든 파일 I/O는 tmp_path 안에서만 일어난다(실 EDIT_LOG 불가침).
"""

from __future__ import annotations

import importlib.util
import sys
from datetime import datetime, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

NOW = datetime(2026, 7, 29, 12, 0, 0)
LEGACY_HEADER = "# Edit Log\n\n| Time | File | Tool |\n|------|------|------|\n"

# hook_log_utils를 sys.path 오염 없이 격리 로드 (고유 모듈명 사용).
_HLU_PATH = REPO_ROOT / "tools" / "harness" / "hook_log_utils.py"
_spec = importlib.util.spec_from_file_location("hook_log_utils_editlog_test", _HLU_PATH)
assert _spec is not None and _spec.loader is not None
hlu = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hlu)


def _row(minutes_ago: int, rel_path: str, session: str | None = None, tool: str = "Edit") -> str:
    """NOW 기준 `minutes_ago`분 전 EDIT_LOG 행(session=None이면 구세대 3컬럼)."""
    stamp = (NOW - timedelta(minutes=minutes_ago)).strftime("%Y-%m-%d %H:%M:%S")
    if session is None:
        return f"| {stamp} | `{rel_path}` | {tool} |\n"
    return f"| {stamp} | `{rel_path}` | {tool} | {session} |\n"


def _write_log(tmp_path: Path, rows: list[str], *, legacy_header: bool = False) -> Path:
    """헤더 + 주어진 행으로 EDIT_LOG를 만들고 경로를 반환한다."""
    path = tmp_path / "EDIT_LOG.md"
    header = LEGACY_HEADER if legacy_header else "\n".join(hlu.EDIT_LOG_HEADER_LINES) + "\n"
    path.write_text(header + "".join(rows), encoding="utf-8")
    return path


# --- 1. 4컬럼 기록 · 구세대 행 혼재 시 소비자 무손상 -----------------------
def test_append_adds_session_column_and_keeps_consumers_intact(tmp_path: Path) -> None:
    """새 행은 4컬럼, 구세대 3컬럼 행과 혼재해도 기존 파서가 그대로 동작한다."""
    log = _write_log(tmp_path, [_row(5, "legacy/old.py")], legacy_header=True)
    stamp = (NOW - timedelta(minutes=1)).strftime("%Y-%m-%d %H:%M:%S")

    assert hlu.append_edit_row(
        str(log), "apps/api/new.py", "Edit", timestamp=stamp, session="s2bbbbbb"
    ) is True

    content = log.read_text(encoding="utf-8")
    assert "| Time | File | Tool | Session |" in content, "헤더에 Session 컬럼이 없다"
    assert f"| {stamp} | `apps/api/new.py` | Edit | s2bbbbbb |" in content
    # cols[0]/cols[1]만 쓰는 기존 소비자(guard_shell·quality_check 계열) 무손상
    assert hlu.read_recent_edited_files(str(log)) == ["apps/api/new.py", "legacy/old.py"]


# --- 2. dedup: 세션이 다르면 기록돼야 감지가 가능하다 ----------------------
def test_dedup_skips_same_session_but_records_other_session(tmp_path: Path) -> None:
    """같은 파일 300초 내: 같은 세션은 skip, 다른 세션은 기록(감지 전제 조건)."""
    log = tmp_path / "EDIT_LOG.md"

    assert hlu.append_edit_row(str(log), "app.py", "Edit", session="s1aaaaaa") is True
    assert hlu.append_edit_row(str(log), "app.py", "Edit", session="s1aaaaaa") is False
    assert hlu.append_edit_row(str(log), "app.py", "Edit", session="s2bbbbbb") is True

    rows = [ln for ln in log.read_text(encoding="utf-8").splitlines() if ln.startswith("| 20")]
    assert len(rows) == 2, f"세션별 1행씩 남아야 한다: {rows}"


def test_dedup_treats_legacy_row_as_dash_session(tmp_path: Path) -> None:
    """세션 컬럼 없는 구세대 행은 "-" 세션으로 간주해 기본 호출과 dedup된다."""
    log = tmp_path / "EDIT_LOG.md"
    log.write_text(
        "\n".join(hlu.EDIT_LOG_HEADER_LINES) + "\n" + f"| {hlu._now()} | `app.py` | Cursor |\n",
        encoding="utf-8",
    )

    assert hlu.append_edit_row(str(log), "app.py", "Edit") is False
