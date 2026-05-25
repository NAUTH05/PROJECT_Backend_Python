from alembic import op
import sqlalchemy as sa

revision = '001'
down_revision = None  # TODO
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'virtual_members',
        sa.Column('id', sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column('group_id', sa.BigInteger, sa.ForeignKey('groups.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('created_at', sa.DateTime, server_default=sa.func.now()),
    )
    op.add_column('group_expenses', sa.Column('items_json', sa.Text, nullable=True))
    op.add_column('group_expenses', sa.Column('virtual_participants_json', sa.Text, nullable=True))


def downgrade() -> None:
    op.drop_column('group_expenses', 'virtual_participants_json')
    op.drop_column('group_expenses', 'items_json')
    op.drop_table('virtual_members')
