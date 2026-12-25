"""배포 직전 켜 보기(tools/ops/start_check.py): 코드가 끊어졌을 때만 배포를 막는다."""
from __future__ import annotations

from pathlib import Path

import pytest

from tools.ops import start_check


@pytest.mark.parametrize(("code", "expected"), [
    ("def later():\n    from json import no_such_name\n", 1),          # 함수 안 import 가 끊어짐
    ("import no_such_module_here\n", 1),
    ("def broken(:\n", 1),
    ("raise RuntimeError('postgresql://user:secret@host/db')\n", 0),   # 환경 문제는 알리기만 한다
    ("def later():\n    from json import loads\n", 0),
])
def test_only_broken_code_blocks_deploy(tmp_path: Path, monkeypatch, capsys, code: str, expected: int) -> None:
    (tmp_path / "entry.py").write_text(code, encoding="utf-8")
    monkeypatch.setattr(start_check, "REPO_ROOT", tmp_path)
    monkeypatch.setitem(start_check.STARTS, "sidefx", (("entry.py",), ()))

    assert start_check.main("sidefx") == expected
    said = capsys.readouterr()
    assert "secret" not in said.out + said.err
    assert ("알림" in said.err) == ("RuntimeError" in code)


def test_broken_area_is_told_once_but_does_not_block(tmp_path: Path, monkeypatch, capsys) -> None:
    (tmp_path / "foms/platform").mkdir(parents=True)
    (tmp_path / "foms/platform/new_areas.py").write_text(
        "def failures(app): return {'sample': 'ImportError: postgresql://user:secret@host/db'}", encoding="utf-8")
    (tmp_path / "app.py").write_text("from foms.platform import new_areas\napp = object()\n", encoding="utf-8")
    for name in ("one.py", "two.py"):
        (tmp_path / name).write_text("def later():\n    import app\n", encoding="utf-8")
    monkeypatch.setattr(start_check, "REPO_ROOT", tmp_path)
    monkeypatch.setitem(start_check.STARTS, "sidefx", (("one.py", "two.py", "app.py"), ()))

    assert start_check.main("sidefx") == 0
    said = capsys.readouterr().err
    assert said.count("sample") == 1 and "(ImportError)" in said
    assert "secret" not in said


def test_every_service_lists_what_it_starts() -> None:
    root = start_check.REPO_ROOT
    worker, cron = (start_check.entry_points(root, (name,)) for name in ("worker", "cron"))
    assert "tools/ops/run_rq_worker.py" in worker and "scripts/maintenance/run_naver_order_sync.py" in worker
    assert "tools/cron/cleanup_order_drafts.py" in cron and len(cron) > 15
    assert set(start_check.CALLED_BY_TEXT) <= set(worker)
