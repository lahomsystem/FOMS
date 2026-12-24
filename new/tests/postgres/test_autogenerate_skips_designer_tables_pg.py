"""마이그레이션 자동 견주기가 ``designer_`` 표를 '지울 표'로 내놓지 않는지 실제 PG 로 확인한다.

디자이너 모델 코드는 뺐지만 DB 표와 자료는 남겼다. ``migrations/env.py`` 의 ``_include_name``
거르개가 없으면 ``alembic revision --autogenerate`` 가 이 표들을 지우는 마이그레이션을
만들어 낸다. 거르개를 ``env.py`` 에서 떼어 써서(ast) 같은 거르개로 견주고, 거르개를 뺀
대조군에서는 표가 실제로 '지울 표'로 나오는지도 함께 본다.
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import text

_ENV_PY = Path(__file__).resolve().parents[2] / "migrations" / "env.py"
_DUMMY = "designer_dummy_autogen_probe"

# 트라이그램 인덱스 식 견주기 경고는 이 시험과 무관하다.
pytestmark = pytest.mark.filterwarnings("ignore:Expression:UserWarning")


def _load_include_name():
    """env.py 의 ``_include_name`` 만 떼어 함수로 돌려준다(env.py 전체는 import 하지 않는다)."""
    tree = ast.parse(_ENV_PY.read_text(encoding="utf-8"))
    funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_include_name"]
    assert funcs, "migrations/env.py 에 _include_name 거르개가 없다"
    ns: dict = {}
    exec(compile(ast.Module(body=funcs, type_ignores=[]), "env_include_name", "exec"), ns)  # noqa: S102
    return ns["_include_name"]


def _removed_table_names(conn, include_name) -> set[str]:
    """모델에 없고 DB 에만 있어 '지울 표'로 나온 표 이름 집합."""
    from db import Base

    opts = {"include_name": include_name} if include_name else {}
    diffs = compare_metadata(MigrationContext.configure(conn, opts=opts), Base.metadata)
    return {d[1].name for d in diffs if d and d[0] == "remove_table"}


@pytest.fixture
def dummy_designer_table(pg_engine):
    """모델에 없는 ``designer_`` 표 하나를 손으로 만들고 끝나면 지운다."""
    import app  # noqa: F401  (모든 모델을 Base.metadata 에 등록)

    with pg_engine.begin() as conn:
        conn.execute(text(f"CREATE TABLE {_DUMMY} (id SERIAL PRIMARY KEY, note TEXT)"))
    try:
        yield _DUMMY
    finally:
        with pg_engine.begin() as conn:
            conn.execute(text(f"DROP TABLE IF EXISTS {_DUMMY}"))


def test_env_filter_hides_designer_table_from_autogenerate(pg_engine, dummy_designer_table):
    with pg_engine.connect() as conn:
        assert dummy_designer_table not in _removed_table_names(conn, _load_include_name())


def test_without_filter_designer_table_is_reported_as_removable(pg_engine, dummy_designer_table):
    """대조군: 거르개를 빼면 같은 표가 '지울 표'로 나온다(위 시험이 헛돌지 않는다는 증거)."""
    with pg_engine.connect() as conn:
        assert dummy_designer_table in _removed_table_names(conn, None)
