"""뜻으로 찾기 벡터 한 줄을 넣거나 바꾼다."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from sqlalchemy import insert, text, update

from foms.persistence.brain.vectors import DIMENSION, SOURCE_KINDS, TABLE, brain_embeddings

MODEL = "voyage-4"


def _literal(vector: list[float]) -> str:
    """벡터 → pgvector 글 꼴 ``[a,b,…]``."""
    return "[" + ",".join(repr(float(x)) for x in vector) + "]"


_PG_UPDATE = text(f"UPDATE {TABLE} SET source_version = :version, dimension = :dimension, "
                  "embedding = CAST(:vector AS vector), text_hash = :digest, created_at = :at "
                  "WHERE source_kind = :kind AND source_key = :key AND model = :model")

_PG_INSERT = text(f"INSERT INTO {TABLE} (source_kind, source_key, source_version, model, dimension, embedding, text_hash, "
                  "created_at) VALUES (:kind, :key, :version, :model, :dimension, CAST(:vector AS vector), :digest, :at)")


def store_vector(session: Any, kind: str, key: str, version: Optional[int], vector: list[float], digest: str,
                 now: datetime.datetime) -> None:
    """(근원 종류, 근원 키, 모델) 한 줄을 넣거나 바꾼다(PostgreSQL 은 ``CAST(… AS vector)`` 를 글로 적는다)."""
    if kind not in SOURCE_KINDS:
        raise ValueError("source_kind")
    at = now.astimezone(datetime.timezone.utc).replace(tzinfo=None) if now.tzinfo else now
    if session.get_bind().dialect.name == "postgresql":
        params = {"kind": kind, "key": key, "version": version, "model": MODEL, "dimension": DIMENSION,
                  "vector": _literal(vector), "digest": digest, "at": at}
        if not session.execute(_PG_UPDATE, params).rowcount:
            session.execute(_PG_INSERT, params)
        return
    values = {"source_version": version, "dimension": DIMENSION, "embedding": vector, "text_hash": digest,
              "created_at": at}
    hit = session.execute(update(brain_embeddings).where(
        brain_embeddings.c.source_kind == kind, brain_embeddings.c.source_key == key,
        brain_embeddings.c.model == MODEL).values(**values))
    if not hit.rowcount:
        session.execute(insert(brain_embeddings).values(source_kind=kind, source_key=key, model=MODEL, **values))
