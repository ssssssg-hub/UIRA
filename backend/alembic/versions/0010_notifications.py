from alembic import op
import sqlalchemy as sa
revision='0010_notifications'
down_revision='0009_events'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('notifications',sa.Column('id',sa.Integer,primary_key=True),sa.Column('user_id',sa.Integer,sa.ForeignKey('users.id'),nullable=False),sa.Column('issue_id',sa.Integer,sa.ForeignKey('issues.id',ondelete='CASCADE')),sa.Column('event_id',sa.Integer,sa.ForeignKey('events.id',ondelete='CASCADE')),sa.Column('actor_id',sa.Integer,sa.ForeignKey('users.id')),sa.Column('type',sa.String,nullable=False),sa.Column('is_read',sa.Boolean,nullable=False),sa.Column('created_at',sa.String,nullable=False))
    op.create_index('ix_notifications_user_read','notifications',['user_id','is_read','created_at'])

def downgrade():
    op.drop_index('ix_notifications_user_read',table_name='notifications')
    op.drop_table('notifications')
