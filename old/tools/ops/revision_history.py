"""마이그레이션 이력(리비전마다 바로 앞 리비전)을 DB 에 남기고, DB 가 이 코드보다 앞서 있는지 가린다.

앞 버전으로 되돌린 web 은 제 코드에 없는 리비전을 DB 에서 만난다. 그 리비전이 제 마지막 리비전의 뒤를
이은 것이면 그대로 켜도 되지만, 다른 갈래에서 온 것이면 멈춰야 한다. 앞 버전의 파일만으로는 둘을 가릴 수
없어서, 배포할 때마다 그 코드가 아는 이력을 DB 에 보태 둔다.

적는 곳은 ``alembic_version`` 표의 설명글(COMMENT)이다. 앱의 표에 기대지 않고, 백업에도 함께 담긴다.

설계서 ``docs/specs/2026-12-23-web-rollback-across-migration_SPEC.md``.
"""
from __future__ import annotations

import json
from typing import Iterable, Mapping

from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from alembic.util import to_tuple
from sqlalchemy import Connection, MetaData, Table, inspect
from sqlalchemy.schema import SetTableComment

VERSION_TABLE = "alembic_version"


def descend_from(revisions: Iterable[str], ancestor: str, parents: Mapping[str, list[str]]) -> bool:
    """리비전들에서 거슬러 올라가면 ``ancestor`` 가 나오는지 본다.

    Args:
        revisions: 출발할 리비전들.
        ancestor: 찾을 리비전.
        parents: 리비전마다 그 바로 앞 리비전들. 여기에 없는 리비전에서는 더 올라가지 않는다.

    Returns:
        나오면 True. 출발한 리비전 자신이어도 True.
    """
    seen: set[str] = set()
    todo = list(revisions)
    while todo:
        revision = todo.pop()
        if revision not in seen:
            seen.add(revision)
            todo.extend(parents.get(revision, []))
    return ancestor in seen


def remember(conn: Connection, script: ScriptDirectory) -> bool:
    """이 코드가 아는 이력을 DB 에 보태고 커밋한다.

    이미 적힌 리비전은 빼지 않는다. 같은 리비전의 앞 리비전이 서로 다르면 이 코드의 것으로 바꾼다.

    Args:
        conn: PostgreSQL 연결.
        script: 이 코드의 마이그레이션 폴더.

    Returns:
        새로 적었으면 True. 보탤 것이 없거나 빈 DB 의 첫 배포라 적을 표가 아직 없으면 False.
    """
    if not inspect(conn).has_table(VERSION_TABLE):
        return False
    stored = _in_db(conn)
    merged = stored | _in_code(script)
    if merged == stored:
        return False
    comment = json.dumps({"written_by": "tools/ops/run_migrations.py", "parents": merged}, sort_keys=True)
    conn.execute(SetTableComment(Table(VERSION_TABLE, MetaData(), comment=comment)))
    conn.commit()
    return True


def db_is_ahead(conn: Connection, script: ScriptDirectory) -> bool:
    """DB 가 이 코드의 마이그레이션을 모두 마치고 더 나아갔는지 본다.

    Args:
        conn: PostgreSQL 연결.
        script: 이 코드의 마이그레이션 폴더.

    Returns:
        DB 의 리비전이 이 코드의 마지막 리비전 뒤를 이은 것이면 True.
    """
    in_db = MigrationContext.configure(conn).get_current_heads()
    return descend_from(in_db, script.get_current_head(), _in_db(conn))


def _in_code(script: ScriptDirectory) -> dict[str, list[str]]:
    """코드에 있는 리비전마다 그 바로 앞 리비전들."""
    return {item.revision: list(to_tuple(item.down_revision, default=())) for item in script.walk_revisions()}


def _in_db(conn: Connection) -> dict[str, list[str]]:
    """앞선 배포들이 DB 에 남긴 이력. 사람이 적은 다른 설명글이 있으면 덮어쓰지 않도록 오류를 낸다."""
    comment = inspect(conn).get_table_comment(VERSION_TABLE)["text"]
    return json.loads(comment)["parents"] if comment else {}
