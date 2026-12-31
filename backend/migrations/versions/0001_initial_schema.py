"""初期スキーマ（全テーブルと、ロール admin / user の初期データ）

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from alembic import op


revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('contacts',
    sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('title', sa.String(length=255), nullable=False),
    sa.Column('email', sa.String(length=255), nullable=False),
    sa.Column('body', sa.String(length=1000), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('password_reset_tokens',
    sa.Column('email', sa.String(length=255), nullable=False),
    sa.Column('token_hash', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('email')
    )
    op.create_table('rate_limits',
    sa.Column('key', sa.String(length=64), nullable=False),
    sa.Column('count', sa.Integer(), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('key')
    )
    op.create_index(op.f('ix_rate_limits_expires_at'), 'rate_limits', ['expires_at'], unique=False)
    op.create_table('roles',
    sa.Column('id', sa.Integer(), sa.Identity(always=False), nullable=False),
    sa.Column('name', sa.String(length=50), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('name')
    )
    roles = sa.table("roles", sa.column("name", sa.String))
    op.bulk_insert(roles, [{"name": "admin"}, {"name": "user"}])
    op.create_table('users',
    sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('name', sa.String(length=255), nullable=False),
    sa.Column('email', sa.String(length=255), nullable=True),
    sa.Column('email_verified_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('password_hash', sa.String(length=255), nullable=True),
    sa.Column('bio', sa.String(length=1000), nullable=True),
    sa.Column('avatar_version', sa.Integer(), server_default=sa.text('0'), nullable=False),
    sa.Column('google_id', sa.String(length=255), nullable=True),
    sa.Column('line_id', sa.String(length=255), nullable=True),
    sa.Column('x_id', sa.String(length=255), nullable=True),
    sa.Column('session_version', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("email <> ''", name='ck_users_email_not_empty'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('email'),
    sa.UniqueConstraint('google_id'),
    sa.UniqueConstraint('line_id'),
    sa.UniqueConstraint('x_id')
    )
    op.create_table('ai_generations',
    sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('user_id', sa.BigInteger(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_ai_generations_created', 'ai_generations', ['created_at'], unique=False)
    op.create_index('ix_ai_generations_user_created', 'ai_generations', ['user_id', 'created_at'], unique=False)
    op.create_table('episodes',
    sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('user_id', sa.BigInteger(), nullable=True),
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('when_text', sa.String(length=200), nullable=True),
    sa.Column('where_text', sa.String(length=200), nullable=True),
    sa.Column('who_text', sa.String(length=200), nullable=True),
    sa.Column('what_text', sa.String(length=200), nullable=True),
    sa.Column('do_text', sa.String(length=200), nullable=True),
    sa.Column('why_text', sa.String(length=200), nullable=True),
    sa.Column('how_text', sa.String(length=200), nullable=True),
    sa.Column('point', sa.String(length=200), nullable=True),
    sa.Column('beginning', sa.String(length=400), nullable=True),
    sa.Column('development', sa.String(length=400), nullable=True),
    sa.Column('turn', sa.String(length=400), nullable=True),
    sa.Column('conclusion', sa.String(length=400), nullable=True),
    sa.Column('body', sa.String(length=1000), nullable=False),
    sa.Column('is_public', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_episodes_public_created', 'episodes', ['is_public', 'created_at'], unique=False)
    op.create_index('ix_episodes_user_created', 'episodes', ['user_id', 'created_at'], unique=False)
    op.create_table('user_avatars',
    sa.Column('user_id', sa.BigInteger(), nullable=False),
    sa.Column('data', sa.LargeBinary(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id')
    )
    op.create_table('user_roles',
    sa.Column('user_id', sa.BigInteger(), nullable=False),
    sa.Column('role_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['role_id'], ['roles.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id', 'role_id')
    )
    op.create_table('comments',
    sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('episode_id', sa.BigInteger(), nullable=False),
    sa.Column('user_id', sa.BigInteger(), nullable=True),
    sa.Column('body', sa.String(length=1000), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['episode_id'], ['episodes.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_comments_episode_created', 'comments', ['episode_id', 'created_at'], unique=False)
    op.create_index('ix_comments_user_created', 'comments', ['user_id', 'created_at'], unique=False)
    op.create_table('episode_likes',
    sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('episode_id', sa.BigInteger(), nullable=False),
    sa.Column('user_id', sa.BigInteger(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['episode_id'], ['episodes.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('episode_id', 'user_id', name='uq_episode_likes_episode_user')
    )
    op.create_index('ix_episode_likes_user', 'episode_likes', ['user_id'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_episode_likes_user', table_name='episode_likes')
    op.drop_table('episode_likes')
    op.drop_index('ix_comments_user_created', table_name='comments')
    op.drop_index('ix_comments_episode_created', table_name='comments')
    op.drop_table('comments')
    op.drop_table('user_roles')
    op.drop_table('user_avatars')
    op.drop_index('ix_episodes_user_created', table_name='episodes')
    op.drop_index('ix_episodes_public_created', table_name='episodes')
    op.drop_table('episodes')
    op.drop_index('ix_ai_generations_user_created', table_name='ai_generations')
    op.drop_index('ix_ai_generations_created', table_name='ai_generations')
    op.drop_table('ai_generations')
    op.drop_table('users')
    op.drop_table('roles')
    op.drop_index(op.f('ix_rate_limits_expires_at'), table_name='rate_limits')
    op.drop_table('rate_limits')
    op.drop_table('password_reset_tokens')
    op.drop_table('contacts')
