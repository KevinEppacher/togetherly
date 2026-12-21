from alembic import context

from togetherly.persistence.database import open_engine
from togetherly.persistence.models import Base

engine = open_engine(context.config.attributes.get("database_path"))
try:
    with engine.begin() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
finally:
    engine.dispose()
