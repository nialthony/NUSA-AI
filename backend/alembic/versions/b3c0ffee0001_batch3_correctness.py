"""batch 3 correctness: uang Numeric, FK ai_conversations, index list

Revision ID: b3c0ffee0001
Revises: 5e4269dba781

Catatan data existing:
- finance_transactions.amount Float -> Numeric(18,2): nilai lama dikonversi
  (PostgreSQL cast, SQLite batch recreate). Nilai di luar 18 digit akan gagal
  di PostgreSQL; transaksi RT normal jauh di bawah itu.
- ai_conversations.user_id jadi FK ke users.id: baris yatim (user_id tidak
  ada di users) di-null-kan dulu agar FK bisa dipasang.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b3c0ffee0001"
down_revision: Union[str, Sequence[str], None] = "5e4269dba781"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

INDEXES = [
    ("ix_reports_reporter_id", "reports", ["reporter_id"]),
    ("ix_reports_status", "reports", ["status"]),
    ("ix_reports_created_at", "reports", ["created_at"]),
    ("ix_reports_category", "reports", ["category"]),
    ("ix_reports_rt", "reports", ["rt"]),
    ("ix_finance_date", "finance_transactions", ["date"]),
    ("ix_finance_type", "finance_transactions", ["type"]),
    ("ix_announcements_created_at", "announcements", ["created_at"]),
    ("ix_activities_date", "activities", ["date"]),
    ("ix_residents_rt", "residents", ["rt"]),
    ("ix_residents_name", "residents", ["name"]),
    ("ix_ai_conversations_user_id", "ai_conversations", ["user_id"]),
    ("ix_ai_conversations_session_id", "ai_conversations", ["session_id"]),
]


def upgrade() -> None:
    # Bersihkan referensi yatim sebelum FK dipasang.
    op.execute(
        "UPDATE ai_conversations SET user_id = NULL "
        "WHERE user_id IS NOT NULL AND user_id NOT IN (SELECT id FROM users)"
    )
    with op.batch_alter_table("finance_transactions") as batch:
        batch.alter_column("amount", type_=sa.Numeric(18, 2),
                           existing_type=sa.Float(), existing_nullable=False)
    with op.batch_alter_table("ai_conversations") as batch:
        batch.create_foreign_key("fk_ai_conversations_user_id", "users", ["user_id"], ["id"])
    for name, table, cols in INDEXES:
        op.create_index(name, table, cols)


def downgrade() -> None:
    for name, table, _cols in reversed(INDEXES):
        op.drop_index(name, table_name=table)
    with op.batch_alter_table("ai_conversations") as batch:
        batch.drop_constraint("fk_ai_conversations_user_id", type_="foreignkey")
    with op.batch_alter_table("finance_transactions") as batch:
        batch.alter_column("amount", type_=sa.Float(),
                           existing_type=sa.Numeric(18, 2), existing_nullable=False)
