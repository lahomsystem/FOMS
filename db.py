import logging
import os
from typing import Any
from flask import g
from sqlalchemy import create_engine, text
from sqlalchemy.orm import scoped_session, sessionmaker, declarative_base

from foms.services.db_url_resolver import (
    postgres_dbapi_connect,
    postgresql_connect_kwargs_from_url,
    prepare_database_url_env,
    sqlalchemy_url,
)


def _resolve_database_target():
    """Resolve DB URL via shared Railway/PG env rules (percent-encoding for PG* passwords)."""
    prepare_database_url_env()
    return sqlalchemy_url(
        os.getenv('DATABASE_URL') or 'postgresql://postgres:lahom@localhost/furniture_orders'
    )


#: 연결 상한 env → PostgreSQL 설정 이름. 처음 값은 start.sh web 갈래에서만 준다
#: (WORKER · SIDEFX · cron · predeploy · 손 스크립트는 env 가 없어 지금처럼 상한 없음).
#: 설계서 docs/specs/2026-12-21-railway-risk-three-bundles_SPEC.md 3.1.
_SESSION_LIMIT_ENVS = (
    ('FOMS_DB_STATEMENT_TIMEOUT_MS', 'statement_timeout'),
    ('FOMS_DB_IDLE_IN_TX_TIMEOUT_MS', 'idle_in_transaction_session_timeout'),
)


def _session_limit_options(env) -> str:
    """env 의 연결 상한을 libpq ``options`` 글자(``-c 이름=값``)로 만든다. 없거나 0 이면 빈 글자."""
    parts = []
    for env_name, guc in _SESSION_LIMIT_ENVS:
        raw = (env.get(env_name) or '').strip()
        if not raw:
            continue
        if not raw.isdigit():
            # 오타 하나로 web 이 안 뜨는 것보다 상한 없이 뜨는 쪽이 낫다 — 대신 로그에 남긴다.
            logging.getLogger(__name__).warning('[db] %s=%r 는 0 이상의 정수가 아니라 무시합니다', env_name, raw)
            continue
        if int(raw) == 0:
            continue
        parts.append(f'-c {guc}={int(raw)}')
    return ' '.join(parts)


def apply_session_limits(connect_kw: dict[str, Any], env=None) -> dict[str, Any]:
    """연결 인자에 상한 ``options`` 와 ``application_name`` 을 더한 새 dict 를 돌려준다.

    - 상한 env 가 없거나 0 이면 ``options`` 는 손대지 않는다.
    - 주소에 ``options`` 가 이미 있으면 상한을 앞에, 주소 쪽을 뒤에 둔다 — 같은 설정이
      겹치면 PostgreSQL 은 뒤의 ``-c`` 를 쓰므로 주소 쪽이 이긴다.
    - ``application_name`` 은 ``RAILWAY_SERVICE_NAME`` 이 있을 때만, 주소에 없을 때만 단다.
    """
    env = os.environ if env is None else env
    kw = dict(connect_kw)
    limits = _session_limit_options(env)
    if limits:
        url_options = (kw.get('options') or '').strip()
        kw['options'] = f'{limits} {url_options}' if url_options else limits
    service = (env.get('RAILWAY_SERVICE_NAME') or '').strip()
    if service and not kw.get('application_name'):
        kw['application_name'] = service
    return kw



def relax_statement_timeout(session) -> None:
    """이 트랜잭션 하나만 실행 상한(``statement_timeout``)을 푼다 — 주문 전체를 훑는 관리자 손잡이용.

    ``SET LOCAL`` 이라 트랜잭션이 끝나면(commit · rollback) 연결의 원래 상한으로 돌아간다.
    트랜잭션이 없으면 SQLAlchemy 가 새로 연다. PostgreSQL 이 아니면(SQLite 시험) 아무것도 안 한다.
    """
    if session.get_bind().dialect.name != 'postgresql':
        return
    session.execute(text('SET LOCAL statement_timeout = 0'))


DB_URL = _resolve_database_target()

engine_args: dict[str, Any] = {
    'pool_pre_ping': True,
    'echo': False,
}

_db_url_str = str(DB_URL)

if 'sqlite' not in _db_url_str:
    engine_args.update({
        'pool_size': 5,       # Gunicorn 2 worker 기준 (20 → 5, 최대 커넥션 40 → 10)
        'max_overflow': 5,    # 최대 총 커넥션: 10 (Railway 소규모 플랜 적정)
        'pool_recycle': 1800,
        'pool_timeout': 10,   # gevent 환경: 30s 기본 대기 대신 10s 빠른 실패
    })

if 'sqlite' in _db_url_str:
    engine = create_engine(DB_URL, **engine_args)
elif _db_url_str.startswith('postgresql'):
    _pg_connect_kw = apply_session_limits(postgresql_connect_kwargs_from_url(_db_url_str))

    def _postgresql_creator():
        return postgres_dbapi_connect(_pg_connect_kw)

    engine = create_engine(sqlalchemy_url('postgresql://'), creator=_postgresql_creator, **engine_args)
else:
    engine = create_engine(DB_URL, **engine_args)

db_session = scoped_session(sessionmaker(autocommit=False, autoflush=False, bind=engine))

Base = declarative_base()
Base.query = db_session.query_property()


def init_db():
    try:
        from models import (
            Order, User, AccessLog, SecurityLog,  # noqa: F401  # foms/persistence/main/db.py 가 `from db import *` 로 다시 내보낸다
            OrderAttachment, OrderEvent, OrderTask,  # noqa: F401  # foms/persistence/main/db.py 가 `from db import *` 로 다시 내보낸다
            SystemSetting  # noqa: F401  # foms/persistence/main/db.py 가 `from db import *` 로 다시 내보낸다
        )
        Base.metadata.create_all(bind=engine)
        print('Database tables initialization completed')
    except Exception as e:
        print(f'Error during database initialization: {str(e)}')
        raise


def get_db():
    if 'db' not in g:
        g.db = db_session
    return g.db


def close_db(e=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def mark_request_db_state(sender=None, **_extra):
    """요청 시작에 ``db_session`` 트랜잭션이 이미 열려 있었는지 적어 둔다(``request_started`` 신호)."""
    g._db_tx_open_at_start = db_session.registry.has() and db_session().in_transaction()


def release_request_db_session(e=None):
    """요청이 끝나면 그 요청이 연 DB 연결을 돌려놓는다 — ``get_db()`` 를 안 부른 요청도.

    ``close_db`` 는 ``g.db`` 가 있을 때만 닫는다. 로그인 없는 공유 링크(``foms/api/share.py``)처럼
    ``db_session`` 을 바로 쓰는 요청은 마지막에 꺼낸 연결이 요청 뒤에도 남아, greenlet 이 끝난 뒤
    GC 가 치운다(운영 [DB-LEAK] 11-08 판독: 6일 121건 중 116건). 세션이 없으면 새로 만들지 않는다.

    ``close()`` 가 아니라 ``rollback()`` 이다 — 끝나지 않은 트랜잭션만 끝내 연결을 풀에 돌려놓고,
    객체는 세션에 붙여 둔 채 만료만 시킨다. 요청 시작 전부터 열려 있던 트랜잭션(시험이 같은
    스레드에서 flush 해 둔 데이터 등)은 그 요청 것이 아니므로 건드리지 않는다 — 시작 상태를 모르면
    (``request_started`` 가 안 온 시험용 요청 문맥) 역시 건드리지 않는다.
    """
    if 'db' in g:
        return  # get_db() 를 부른 요청은 바로 뒤 close_db 가 닫는다 — 먼저 만료시키면 객체가 빈 채 떨어진다
    if g.get('_db_tx_open_at_start', True):
        return
    if db_session.registry.has():
        db_session.rollback()
