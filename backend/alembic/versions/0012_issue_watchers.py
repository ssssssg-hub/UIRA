from alembic import op
import sqlalchemy as sa
revision='0012_issue_watchers'
down_revision='0011_user_settings'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('issue_watchers',sa.Column('issue_id',sa.Integer,sa.ForeignKey('issues.id',ondelete='CASCADE'),primary_key=True),sa.Column('user_id',sa.Integer,sa.ForeignKey('users.id'),primary_key=True))
    op.add_column('notifications',sa.Column('dedupe_key',sa.String,nullable=True))
    op.create_index('ix_notifications_dedupe','notifications',['user_id','issue_id','type','dedupe_key'],unique=True)
    op.execute('INSERT OR IGNORE INTO issue_watchers(issue_id,user_id) SELECT id,reporter_id FROM issues WHERE reporter_id IS NOT NULL')
    op.execute('INSERT OR IGNORE INTO issue_watchers(issue_id,user_id) SELECT id,assignee_id FROM issues WHERE assignee_id IS NOT NULL')
    op.execute('INSERT OR IGNORE INTO issue_watchers(issue_id,user_id) SELECT issue_id,author_id FROM comments')

def downgrade():
    op.drop_index('ix_notifications_dedupe',table_name='notifications')
    op.drop_column('notifications','dedupe_key')
    op.drop_table('issue_watchers')
