from alembic import op
import sqlalchemy as sa

revision = "0001_users"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("users", sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("username", sa.String(), nullable=False, unique=True),
                    sa.Column("display_name", sa.String(), nullable=False),
                    sa.Column("is_active", sa.Boolean(), nullable=False),
                    sa.Column("created_at", sa.DateTime(), nullable=False))

def downgrade():
    op.drop_table("users")
