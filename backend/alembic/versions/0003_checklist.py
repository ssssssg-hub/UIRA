from alembic import op
import sqlalchemy as sa
revision = '0003_checklist'
down_revision = '0002_projects_issues'
branch_labels = None
depends_on = None

def upgrade():
    op.create_table('checklist_items', sa.Column('id',sa.Integer,primary_key=True),sa.Column('issue_id',sa.Integer,sa.ForeignKey('issues.id'),nullable=False),sa.Column('content',sa.String,nullable=False),sa.Column('is_done',sa.Boolean,nullable=False),sa.Column('position',sa.Integer,nullable=False),sa.Column('created_at',sa.DateTime,nullable=False))
    op.create_index('ix_checklist_issue_position','checklist_items',['issue_id','position'])

def downgrade():
    op.drop_index('ix_checklist_issue_position',table_name='checklist_items')
    op.drop_table('checklist_items')
