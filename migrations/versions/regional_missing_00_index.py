"""Index recent orders whose regional flag is unset."""

from alembic import op
from sqlalchemy import text

revision = "regional_missing_00"
down_revision = "prodlang_01_account_lang"
branch_labels = None
depends_on = None

_INDEX = "ix_orders_regional_missing_created"
_WHERE = "is_regional IS NOT TRUE AND deleted_at IS NULL"


def upgrade() -> None:
    """Build the legacy registration-date index without blocking order writes."""
    if op.get_bind().dialect.name != "postgresql":
        op.create_index(_INDEX, "orders", ["created_at"])
        return
    # env.py holds a session advisory lock across the autocommit block.
    with op.get_context().autocommit_block():
        conn = op.get_bind()
        validity = text("SELECT indisvalid FROM pg_index WHERE indexrelid = to_regclass(:name)")
        if conn.execute(validity, {"name": _INDEX}).scalar() is False:
            conn.execute(text(f"DROP INDEX CONCURRENTLY {_INDEX}"))
        conn.execute(text(f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {_INDEX} ON orders (created_at) WHERE {_WHERE}"))


def downgrade() -> None:
    """Remove only the candidate lookup index."""
    if op.get_bind().dialect.name != "postgresql":
        op.drop_index(_INDEX, table_name="orders")
        return
    with op.get_context().autocommit_block():
        op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {_INDEX}")
