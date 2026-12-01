import app.models  # noqa: F401
from alembic import context
from app.config import load_config
from app.db import Base, create_db_engine
from app.services.backup import create_backup

config = context.config
target_metadata = Base.metadata


def run_migrations_offline():
    context.configure(
        url=f'sqlite:///{load_config().database}',
        target_metadata=target_metadata,
        literal_binds=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    settings = load_config()
    # Run migrations with the server stopped so the DB and attachments stay consistent.
    if settings.database.is_file():
        create_backup(settings, reason='before-migration')
    engine = create_db_engine(settings.database)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
