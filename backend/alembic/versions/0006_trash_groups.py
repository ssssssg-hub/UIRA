from alembic import op
import sqlalchemy as sa
revision='0006_trash_groups'
down_revision='0005_attachments'
branch_labels=None
depends_on=None

def upgrade():
    op.add_column('issues',sa.Column('delete_group',sa.String,nullable=True))
    op.create_index('ix_issues_delete_group','issues',['delete_group'])

def downgrade():
    op.drop_index('ix_issues_delete_group',table_name='issues')
    op.drop_column('issues','delete_group')
