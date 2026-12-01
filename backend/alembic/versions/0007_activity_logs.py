from alembic import op
import sqlalchemy as sa
revision='0007_activity_logs'
down_revision='0006_trash_groups'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('activity_logs',sa.Column('id',sa.Integer,primary_key=True),sa.Column('issue_id',sa.Integer,sa.ForeignKey('issues.id'),nullable=False),sa.Column('actor_id',sa.Integer,sa.ForeignKey('users.id'),nullable=False),sa.Column('field',sa.String,nullable=False),sa.Column('old_value',sa.Text),sa.Column('new_value',sa.Text),sa.Column('created_at',sa.DateTime,nullable=False))
    op.create_index('ix_activity_issue','activity_logs',['issue_id','created_at'])

def downgrade():
    op.drop_index('ix_activity_issue',table_name='activity_logs')
    op.drop_table('activity_logs')
