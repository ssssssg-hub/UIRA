from alembic import op
import sqlalchemy as sa
revision='0009_events'
down_revision='0008_labels'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('events',sa.Column('id',sa.Integer,primary_key=True),sa.Column('title',sa.String,nullable=False),sa.Column('description',sa.Text,nullable=False),sa.Column('start_at',sa.String,nullable=False),sa.Column('end_at',sa.String,nullable=False),sa.Column('all_day',sa.Boolean,nullable=False),sa.Column('creator_id',sa.Integer,sa.ForeignKey('users.id'),nullable=False),sa.Column('project_id',sa.Integer,sa.ForeignKey('projects.id')),sa.Column('remind_minutes',sa.Integer),sa.Column('reminded_at',sa.String),sa.Column('created_at',sa.String,nullable=False),sa.Column('updated_at',sa.String,nullable=False))
    op.create_index('ix_events_period','events',['start_at','end_at'])
    op.create_table('event_attendees',sa.Column('event_id',sa.Integer,sa.ForeignKey('events.id'),primary_key=True),sa.Column('user_id',sa.Integer,sa.ForeignKey('users.id'),primary_key=True))

def downgrade():
    op.drop_table('event_attendees')
    op.drop_index('ix_events_period',table_name='events')
    op.drop_table('events')
