from alembic import op
import sqlalchemy as sa
revision='0011_user_settings'
down_revision='0010_notifications'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('user_settings',sa.Column('user_id',sa.Integer,sa.ForeignKey('users.id'),primary_key=True),sa.Column('data',sa.Text,nullable=False),sa.Column('updated_at',sa.String,nullable=False))
    op.create_table('user_project_prefs',sa.Column('user_id',sa.Integer,sa.ForeignKey('users.id'),primary_key=True),sa.Column('project_id',sa.Integer,sa.ForeignKey('projects.id'),primary_key=True),sa.Column('pinned',sa.Boolean,nullable=False),sa.Column('position',sa.Integer,nullable=False),sa.Column('muted',sa.Boolean,nullable=False),sa.Column('last_view',sa.String,nullable=False))

def downgrade():
    op.drop_table('user_project_prefs')
    op.drop_table('user_settings')
