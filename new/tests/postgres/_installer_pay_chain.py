"""설치 시공비 마이그레이션(``instpay_01`` ~) PG 왕복 시험이 함께 쓰는 사슬.

뒤 마이그레이션도 같은 종류 제약을 다시 만든다. 가운데 하나만 내렸다 올리면 모델(create_all)과 어긋나므로,
맨 끝에서부터 차례로 내리고 다시 끝까지 올린다. 새 ``instpay_NN`` 은 파일 이름만 맞으면 저절로 들어온다.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

from tests.postgres._helpers import run_migration

VERSIONS = Path(__file__).resolve().parents[2] / "migrations" / "versions"


def _load(path: Path):
    spec = importlib.util.spec_from_file_location(f"{path.stem}_pg_chain", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def chain_from(number: int) -> list:
    """``instpay_<number>`` 부터 맨 끝까지의 마이그레이션(올리는 순서)."""
    paths = sorted(VERSIONS.glob("instpay_[0-9][0-9]_*.py"))
    return [_load(path) for path in paths if int(path.stem.split("_")[1]) >= number]


def downgrade_chain(conn, chain: list) -> None:
    """끝에서부터 차례로 내린다."""
    for module in reversed(chain):
        run_migration(conn, module.downgrade)


def upgrade_chain(conn, chain: list) -> None:
    """앞에서부터 차례로 올린다."""
    for module in chain:
        run_migration(conn, module.upgrade)
