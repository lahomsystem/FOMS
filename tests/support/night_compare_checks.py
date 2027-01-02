"""새벽 견주기를 자료가 든 DB 하나에서 처음부터 끝까지 돌려 본다. SQLite 와 PostgreSQL 시험이 함께 쓴다."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
from sqlalchemy import MetaData, create_engine

from tests.support.night_compare_seed import SECRETS
from tools.cron import compare_areas

ROOT = Path(__file__).resolve().parents[2]


def rows_of(url: str) -> dict[str, list[str]]:
    """모든 표의 모든 줄."""
    engine, tables = create_engine(url), MetaData()
    tables.reflect(engine)
    with engine.connect() as connection:
        found = {name: sorted(map(repr, connection.execute(table.select()))) for name, table in tables.tables.items()}
    engine.dispose()
    return found


def seed(url: str) -> None:
    done = subprocess.run([sys.executable, str(ROOT / "tests/support/night_compare_seed.py")], cwd=ROOT, check=False,
                          env={**os.environ, "DATABASE_URL": url, "PYTHONUTF8": "1"}, capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]


def run(url: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str], wrong: str) -> str:
    """견주기를 돌리고 로그를 돌려준다. 종료 코드 · 남은 파일 · 달라진 줄 · 새어 나온 자료는 여기서 함께 본다."""
    for name, value in {"DATABASE_URL": url, "WD_CALCULATOR_DATABASE_URL": url, compare_areas.AREAS_ENV: "completion",
                        "FOMS_TEST_WRONG": wrong}.items():
        monkeypatch.setenv(name, value)
    # 웹 서버에서 켜 두면, 열쇠가 없을 때 앱이 뜨지 않는 스위치들.
    for name in ("CHANNEL_FUNCTION_ENABLED", "CHANNEL_INBOUND_ENABLED"):
        monkeypatch.setenv(f"{compare_areas.WEB_PREFIX}{name}", "true")
    monkeypatch.setattr(compare_areas, "CHILD", ROOT / "tests/support/night_compare_child.py")
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    before = rows_of(url)
    assert before["orders"] and before["system_settings"]
    left = set(tmp_path.iterdir())
    capfd.readouterr()
    code = compare_areas.main()
    said = "".join(capfd.readouterr())
    assert code == 0, said
    assert rows_of(url) == before
    assert set(tmp_path.iterdir()) == left
    assert not [word for word in SECRETS if word in said], said
    return said


def check(url: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]) -> None:
    """같으면 0, 새 코드가 틀리면 그 주소만 '다름'. 두 번 다 저장과 바깥 연결은 막힌다."""
    seed(url)
    same = run(url, tmp_path, monkeypatch, capfd, wrong="")
    assert "미리 견주기 completion: 비교 4 · 다름 0 · 그사이 바뀜 0 · 못 봄 0 · 저장하려 함 1\n" in same
    assert "  열림/막힘/오류: 관리자 3/0/1\n" in same
    assert "저장하려다 거절됨: /api/orders/completion?save=…\n" in same
    # 두 쪽이 여는 동안 한 번에 하나씩: 이름 찾기 · 다른 프로그램 띄우기.
    assert "밖으로 나가려다 막힘: 4번\n" in same
    assert "미리 견주기 모음: 비교 4 · 같음 1(completion) · 본 만큼 같음 0() · 열린 것 없음 0() · 다름 0() · 다 못 봄 0() · 견주지 못함 0()\n" in same

    broken = run(url, tmp_path, monkeypatch, capfd, wrong="1")
    assert re.search(r"비교 4 · 다름 3 · .* 저장하려 함 1\n", broken)
    assert "다름 관리자 200 -> 200 · 2줄 · /api/orders/completion\n" in broken
    assert "다름 관리자 200 -> 200 · 1줄 · /erp/completion\n" in broken  # 휴대폰 화면만 틀린 것도 잡는다
    assert '- "customer_name": "가",\n' in broken and '+ "customer_name": "가 가 0-0-0",\n' in broken
