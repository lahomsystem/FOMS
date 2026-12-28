import os
import sys
from logging.config import fileConfig

from dotenv import load_dotenv
load_dotenv()

from pathlib import Path as _Path

from sqlalchemy import engine_from_config
from sqlalchemy import pool
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


def _targets_throwaway_test_db(url: str) -> bool:
    """DSN이 테스트 레인의 일회용 ``foms_test_*`` DB를 가리키는지 판정한다.

    Args:
        url: 검사할 DSN 문자열 (비어 있을 수 있다).

    Returns:
        DB 이름이 ``foms_test_`` 로 시작하면 True. 파싱 불가/미지정이면 False
        (fail-closed — 공유 DB로 간주해 차단한다).
    """
    if not url:
        return False
    try:
        return (make_url(url).database or "").startswith("foms_test_")
    except ArgumentError:
        return False


# 세션 worktree(c:/tmp/foms-s-*)에서 alembic 실행 시 공유 DB 스키마가
# 해당 브랜치 기준으로 바뀌므로 코드 수준에서 차단한다 (Phase1 규칙).
# 예외: pytest PG 레인이 세션마다 만들고 지우는 일회용 ``foms_test_*`` DB는
# 공유 자원이 아니므로 차단 대상이 아니다(마이그레이션 체인 왕복 테스트가
# worktree 에서도 돌아야 한다).
_repo_root = _Path(__file__).resolve().parents[1]
if _repo_root.name.lower().startswith("foms-s-") and not _targets_throwaway_test_db(
    os.getenv("DATABASE_URL", "")
):
    raise RuntimeError(
        "세션 worktree에서 alembic 실행 금지 — 공유 DB 스키마가 이 브랜치 기준으로 바뀐다. "
        "마이그레이션은 메인 트리에서 실행하라."
    )

from alembic import context

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
# from myapp import mymodel
# target_metadata = mymodel.Base.metadata
sys.path.insert(0, os.path.realpath(os.path.join(os.path.dirname(__file__), '..')))
from db import Base
from models import Order, User, AccessLog, SecurityLog, OrderDraft
from foms.services.db_url_resolver import sqlalchemy_url
from migrations.ddl_helpers import acquire_advisory_lock, migration_connect_args
target_metadata = Base.metadata

_POSTGRES_ALEMBIC_LOCK_ID = 782364901234567890


def _include_name(name, type_, parent_names):
    # 브레인 디자이너 코드는 2026-12 에 뺐지만 표와 자료는 남겼다. 모델이 없다고
    # autogenerate 가 designer_ 표를 '지울 표'로 내놓지 않게 견주기에서 뺀다.
    if type_ == "table" and name and name.startswith("designer_"):
        return False
    # 짧은 낱말 검색 칸(searchtext_00)은 DB 가 채우는 칸이라 모델에 선언하지 않는다 — 지울 칸으로 내놓지 않게 뺀다.
    if type_ == "column" and name in ("erp_search_text", "erp_search_text_contact"):
        return False
    return True

def _get_database_url() -> str:
    # env 우선, 없으면 alembic.ini 값을 사용. Railway 'postgres://' 표기도 정본 드라이버 URL 로.
    env_url = os.getenv("DATABASE_URL")
    ini_url = config.get_main_option("sqlalchemy.url")
    return sqlalchemy_url(env_url or ini_url)
# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = _get_database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_name=_include_name,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """
    # env 기반 URL을 alembic config에 주입 (Railway 대응)
    url = _get_database_url()
    config.set_main_option("sqlalchemy.url", url)

    # PostgreSQL 이면 연결 options 로 lock_timeout · statement_timeout 을 준다(0 이면 안 준다).
    # SET 과 달리 트랜잭션이 되돌려져도 남고, ddl_helpers 의 RESET 기준값이 된다(설계서 2.3).
    # 주소에 ?options= 가 있으면 덮지 않고 합친다(주소 쪽이 이긴다, db.apply_session_limits 와 같은 규칙).
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        connect_args=migration_connect_args(url),
    )

    with connectable.connect() as connection:
        is_postgres = connection.dialect.name == "postgresql"

        # 세션 레벨 advisory lock으로 다중 replica의 동시 `alembic upgrade head`를 직렬화.
        # 주의: 과거 pg_advisory_xact_lock(트랜잭션 레벨)은 CONCURRENTLY 마이그레이션이
        # 내부에서 COMMIT(_run_concurrently)을 실행하는 순간 즉시 해제되어, 이후 인덱스
        # 빌드가 락 없이 replica 간 레이스를 일으켜 INVALID 인덱스를 남겼다.
        # 세션 레벨은 내부 COMMIT을 넘어 유지되므로 upgrade 전체를 한 replica로 직렬화한다.
        # 끝없이 기다리지 않게 pg_try_advisory_lock 을 2초마다 시도하고(로그는 30초마다), 상한
        # (FOMS_ALEMBIC_LOCK_WAIT_SECONDS, 기본 600초)을 넘으면 쥔 쪽 pid · 나이를 찍고 실패한다.
        if is_postgres:
            print("[ALEMBIC] Waiting for PostgreSQL migration advisory lock (session-level)...")
            acquire_advisory_lock(connection, _POSTGRES_ALEMBIC_LOCK_ID)
            print("[ALEMBIC] PostgreSQL migration advisory lock acquired.")

        try:
            # 마이그레이션마다 따로 커밋한다 — 한 마이그레이션의 SET LOCAL 이 뒤 것에 새지 않고,
            # 뒤 것이 실패해도 앞서 끝난 것은 남아 다시 올릴 때 멈춘 데서 이어 간다.
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                include_name=_include_name,
                transaction_per_migration=True,
            )

            with context.begin_transaction():
                context.run_migrations()
        finally:
            if is_postgres:
                # 실패한 트랜잭션이 열려 있으면 unlock 이 InFailedSqlTransaction 으로 죽어 본래 오류를 가린다.
                if connection.in_transaction():
                    connection.rollback()
                connection.execute(
                    text("SELECT pg_advisory_unlock(:lock_id)"),
                    {"lock_id": _POSTGRES_ALEMBIC_LOCK_ID},
                )
                connection.commit()
                print("[ALEMBIC] PostgreSQL migration advisory lock released.")


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
