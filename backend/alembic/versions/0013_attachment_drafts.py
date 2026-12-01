from alembic import op
import sqlalchemy as sa
revision='0013_attachment_drafts'
down_revision='0012_issue_watchers'
branch_labels=None
depends_on=None

def upgrade():
    op.add_column('attachments',sa.Column('draft_token',sa.String,nullable=True))
    op.create_index('ix_attachment_drafts','attachments',['issue_id','uploader_id','draft_token'])

def downgrade():
    op.drop_index('ix_attachment_drafts',table_name='attachments')
    op.drop_column('attachments','draft_token')
