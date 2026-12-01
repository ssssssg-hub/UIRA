from alembic import op
import sqlalchemy as sa
revision='0008_labels'
down_revision='0007_activity_logs'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('labels',sa.Column('id',sa.Integer,primary_key=True),sa.Column('project_id',sa.Integer,sa.ForeignKey('projects.id'),nullable=False),sa.Column('name',sa.String,nullable=False),sa.Column('color',sa.String,nullable=False),sa.UniqueConstraint('project_id','name'))
    op.create_table('issue_labels',sa.Column('issue_id',sa.Integer,sa.ForeignKey('issues.id'),primary_key=True),sa.Column('label_id',sa.Integer,sa.ForeignKey('labels.id'),primary_key=True))
    op.create_index('ix_issue_labels_label','issue_labels',['label_id'])

def downgrade():
    op.drop_index('ix_issue_labels_label',table_name='issue_labels')
    op.drop_table('issue_labels')
    op.drop_table('labels')
