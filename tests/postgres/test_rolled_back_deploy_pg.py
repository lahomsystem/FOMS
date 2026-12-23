"""PG 레인: 앞 버전으로 되돌린 web 은 DB 가 앞서 있어도 켜지고, 다른 갈래의 리비전을 만난 배포는 멈춘다.

설계서 ``docs/specs/2026-12-23-web-rollback-across-migration_SPEC.md``.

리비전 폴더 하나를 한 버전의 코드로 보고, web 의 배포 전 단계(``tools/ops/run_migrations.py``)를
진짜 ``migrations/env.py`` 까지 그대로 돌린다. 시험마다 제 DB 를 만들고 지운다.
"""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Callable

import pytest
from sqlalchemy import text
from sqlalchemy.engine.url import URL

from tests.postgres.test_migration_timeouts_pg import (
    _config_for,
    _plain_engine,
    _runner,
    _show,
    _url_str,
    _write_revisions,
    fresh_db_url,  # noqa: F401
)

FAILS = "op.execute('SELECT 1 / 0')"


@pytest.fixture
def deploy(fresh_db_url: URL, monkeypatch: pytest.MonkeyPatch) -> Callable[[Path], int]:
    """리비전 폴더 하나를 배포하고 종료 코드를 돌려주는 함수. Sentry 로는 아무것도 보내지 않는다."""
    monkeypatch.setenv("DATABASE_URL", _url_str(fresh_db_url))
    monkeypatch.setenv("SENTRY_DSN", "")  # 지우면 migrations/env.py 가 .env 의 값을 다시 읽는다

    def run(versions: Path) -> int:
        monkeypatch.setattr(_runner, "_alembic_config", lambda: _config_for(versions))
        return _runner.main()

    return run


def _query(url: URL, sql: str):
    """확인용 한 줄 조회."""
    with _plain_engine(url).begin() as conn:
        return conn.execute(text(sql)).scalar()


def _db_revision(url: URL) -> str:
    return _query(url, "SELECT version_num FROM alembic_version")


def test_rolled_back_web_passes_and_can_go_forward_again(
    deploy: Callable[[Path], int], fresh_db_url: URL, tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    old, new = tmp_path / "old", tmp_path / "new"
    [first] = _write_revisions(old, ["pass"])
    assert deploy(old) == 0
    shutil.copytree(old, new)
    last = _write_revisions(new, ["pass", "pass"], after=first)[-1]
    assert deploy(new) == 0
    assert _runner.DB_AHEAD_WARNING not in capsys.readouterr().out

    assert deploy(old) == 0  # 되돌리기
    assert _runner.DB_AHEAD_WARNING in capsys.readouterr().out
    assert _db_revision(fresh_db_url) == last  # DB 는 그대로 둔다

    [newest] = _write_revisions(new, ["pass"], after=last)
    assert deploy(new) == 0
    assert _db_revision(fresh_db_url) == newest


def test_web_can_roll_back_from_a_half_finished_migration(
    deploy: Callable[[Path], int], fresh_db_url: URL, tmp_path: Path
) -> None:
    old, new = tmp_path / "old", tmp_path / "new"
    [first] = _write_revisions(old, ["pass"])
    assert deploy(old) == 0
    shutil.copytree(old, new)
    halfway, _broken = _write_revisions(new, ["pass", FAILS], after=first)
    assert deploy(new) == 1
    assert _db_revision(fresh_db_url) == halfway
    assert deploy(old) == 0


def test_rollback_from_a_merge_passes_on_either_side(deploy: Callable[[Path], int], tmp_path: Path) -> None:
    """갈라진 두 마이그레이션을 합치는 배포는, 합치다 멈췄든 끝났든 어느 쪽 갈래로도 되돌아간다."""
    left_side, right_side, new = tmp_path / "left", tmp_path / "right", tmp_path / "new"
    [first] = _write_revisions(left_side, ["pass"])
    shutil.copytree(left_side, right_side)
    [left] = _write_revisions(left_side, ["pass"], after=first)
    [right] = _write_revisions(right_side, ["pass"], after=first)
    assert deploy(left_side) == 0

    shutil.copytree(left_side, new)
    shutil.copytree(right_side, new, dirs_exist_ok=True)
    [merge] = _write_revisions(new, [FAILS], after=(left, right))
    assert deploy(new) == 1  # 두 갈래까지만 끝나 DB 에 리비전이 둘이다
    assert [deploy(left_side), deploy(right_side)] == [0, 0]

    merge_file = new / f"{merge}.py"
    merge_file.write_text(merge_file.read_text(encoding="utf-8").replace(FAILS, "pass"), encoding="utf-8")
    assert deploy(new) == 0
    assert [deploy(left_side), deploy(right_side)] == [0, 0]


def test_rechained_revision_is_judged_by_its_latest_parent(deploy: Callable[[Path], int], tmp_path: Path) -> None:
    """갈래가 둘이라 멈춘 배포를 한 줄로 이어 다시 냈으면, 이은 뒤의 순서로 가린다."""
    old, forked, fixed = tmp_path / "old", tmp_path / "forked", tmp_path / "fixed"
    first, left = _write_revisions(old, ["pass", "pass"])
    assert deploy(old) == 0
    shutil.copytree(old, forked)
    [right] = _write_revisions(forked, ["pass"], after=first)
    assert deploy(forked) == 1  # 멈추지만 이력은 그 전에 적혔다

    shutil.copytree(old, fixed)
    source = (forked / f"{right}.py").read_text(encoding="utf-8")
    (fixed / f"{right}.py").write_text(source.replace(repr(first), repr(left)), encoding="utf-8")
    assert deploy(fixed) == 0
    assert deploy(old) == 0


def test_revision_from_another_branch_still_stops_the_deploy(
    deploy: Callable[[Path], int], tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """앞 버전에 새 마이그레이션을 얹은 코드는 DB 에 없는 칸을 쓰므로 통과하면 안 된다."""
    old, new, other = tmp_path / "old", tmp_path / "new", tmp_path / "other"
    [first] = _write_revisions(old, ["pass"])
    assert deploy(old) == 0
    shutil.copytree(old, new)
    _write_revisions(new, ["pass"], after=first)
    assert deploy(new) == 0

    shutil.copytree(old, other)
    _write_revisions(other, ["pass"], after=first)
    assert deploy(other) == 1
    assert _runner.MISSING_REVISION_HINT in capsys.readouterr().out


def test_table_comment_written_by_someone_else_is_kept(
    deploy: Callable[[Path], int], fresh_db_url: URL, tmp_path: Path
) -> None:
    old, new = tmp_path / "old", tmp_path / "new"
    [first] = _write_revisions(old, ["pass"])
    assert deploy(old) == 0
    with _plain_engine(fresh_db_url).begin() as conn:
        conn.execute(text("COMMENT ON TABLE alembic_version IS '사람이 적은 글'"))
    shutil.copytree(old, new)
    _write_revisions(new, ["pass"], after=first)
    assert deploy(new) == 0
    assert _query(fresh_db_url, "SELECT obj_description('alembic_version'::regclass)") == "사람이 적은 글"
    assert deploy(old) == 1  # 이력이 없으니 여느 실패처럼 멈춘다


def test_side_connection_gives_up_quickly(fresh_db_url: URL, monkeypatch: pytest.MonkeyPatch) -> None:
    """이력을 적고 읽는 연결이 잠금에 막혀도 배포를 오래 붙들지 않는다."""
    monkeypatch.setenv("DATABASE_URL", _url_str(fresh_db_url))
    with _runner._side_connection() as conn:
        assert (_show(conn, "lock_timeout"), _show(conn, "statement_timeout")) == ("5s", "10s")
