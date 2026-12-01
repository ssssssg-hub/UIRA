from alembic import op
import sqlalchemy as sa
revision='0004_comments'
down_revision='0003_checklist'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('comments',sa.Column('id',sa.Integer,primary_key=True),sa.Column('issue_id',sa.Integer,sa.ForeignKey('issues.id'),nullable=False),sa.Column('author_id',sa.Integer,sa.ForeignKey('users.id'),nullable=False),sa.Column('body',sa.Text,nullable=False),sa.Column('created_at',sa.DateTime,nullable=False),sa.Column('updated_at',sa.DateTime,nullable=False))
    op.create_index('ix_comments_issue','comments',['issue_id','created_at'])

def downgrade():
    op.drop_index('ix_comments_issue',table_name='comments')
    op.drop_table('comments')
