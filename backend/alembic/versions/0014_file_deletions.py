from alembic import op
import sqlalchemy as sa
revision='0014_file_deletions'
down_revision='0013_attachment_drafts'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('pending_file_deletions',sa.Column('stored_name',sa.String,primary_key=True),sa.Column('queued_at',sa.String,nullable=False),sa.Column('attempts',sa.Integer,nullable=False),sa.Column('last_error',sa.Text))

def downgrade():
    op.drop_table('pending_file_deletions')
