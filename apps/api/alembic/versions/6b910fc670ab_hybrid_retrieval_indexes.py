"""Enable supported vector operations and indexed full-text retrieval."""

import sqlalchemy as sa

from alembic import op

revision = "6b910fc670ab"
down_revision = "1fc0215b3454"
branch_labels = None
depends_on = None


def upgrade():
    if op.get_bind().dialect.name == "postgresql":
        available = op.get_bind().scalar(
            sa.text("SELECT 1 FROM pg_available_extensions WHERE name='vector'")
        )
        if available:
            op.execute("CREATE EXTENSION IF NOT EXISTS vector")
        op.execute(
            "CREATE INDEX ix_chunks_fts ON filing_chunks USING gin(to_tsvector('english', text))"
        )


def downgrade():
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP INDEX IF EXISTS ix_chunks_fts")
    # Extension can be shared with other applications; never remove it here.
