from alembic import op
import sqlalchemy as sa
revision = '0002_projects_issues'
down_revision = '0001_users'
branch_labels = None
depends_on = None

def upgrade():
    op.create_table('projects', sa.Column('id',sa.Integer,primary_key=True), sa.Column('key',sa.String,unique=True,nullable=False), sa.Column('name',sa.String,nullable=False), sa.Column('description',sa.Text,nullable=False), sa.Column('lead_id',sa.Integer,sa.ForeignKey('users.id')), sa.Column('next_issue_no',sa.Integer,nullable=False), sa.Column('archived',sa.Boolean,nullable=False), sa.Column('created_at',sa.DateTime,nullable=False))
    op.create_table('statuses',sa.Column('id',sa.Integer,primary_key=True),sa.Column('project_id',sa.Integer,sa.ForeignKey('projects.id'),nullable=False),sa.Column('name',sa.String,nullable=False),sa.Column('category',sa.String,nullable=False),sa.Column('position',sa.Integer,nullable=False))
    op.create_table('issues',sa.Column('id',sa.Integer,primary_key=True),sa.Column('project_id',sa.Integer,sa.ForeignKey('projects.id'),nullable=False),sa.Column('number',sa.Integer,nullable=False),sa.Column('type',sa.String,nullable=False),sa.Column('title',sa.String,nullable=False),sa.Column('description',sa.Text),sa.Column('status_id',sa.Integer,sa.ForeignKey('statuses.id'),nullable=False),sa.Column('priority',sa.String,nullable=False),sa.Column('assignee_id',sa.Integer,sa.ForeignKey('users.id')),sa.Column('reporter_id',sa.Integer,sa.ForeignKey('users.id'),nullable=False),sa.Column('parent_id',sa.Integer,sa.ForeignKey('issues.id')),sa.Column('start_date',sa.Date),sa.Column('due_date',sa.Date),sa.Column('rank',sa.String),sa.Column('version',sa.Integer,nullable=False),sa.Column('created_at',sa.DateTime,nullable=False),sa.Column('updated_at',sa.DateTime,nullable=False),sa.Column('done_at',sa.DateTime),sa.Column('deleted_at',sa.DateTime),sa.UniqueConstraint('project_id','number'))

def downgrade():
    op.drop_table('issues')
    op.drop_table('statuses')
    op.drop_table('projects')
