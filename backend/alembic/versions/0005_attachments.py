from alembic import op
import sqlalchemy as sa
revision='0005_attachments'
down_revision='0004_comments'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('attachments',sa.Column('id',sa.Integer,primary_key=True),sa.Column('issue_id',sa.Integer,sa.ForeignKey('issues.id'),nullable=False),sa.Column('comment_id',sa.Integer,sa.ForeignKey('comments.id',ondelete='SET NULL')),sa.Column('uploader_id',sa.Integer,sa.ForeignKey('users.id'),nullable=False),sa.Column('filename',sa.String,nullable=False),sa.Column('stored_name',sa.String,nullable=False,unique=True),sa.Column('size',sa.Integer,nullable=False),sa.Column('mime_type',sa.String,nullable=False),sa.Column('created_at',sa.DateTime,nullable=False))
    op.create_index('ix_attachments_issue','attachments',['issue_id'])

def downgrade():
    op.drop_index('ix_attachments_issue',table_name='attachments')
    op.drop_table('attachments')
