from __future__ import annotations

import os
from logging.config import fileConfig

from sqlalchemy import engine_from_config, make_url, pool

from alembic import context
from tezemoji.config import settings as config

config_section = context.config
_url = make_url(os.getenv("SQLALCHEMY_URL", config.POSTGRES_DSN))
# SQLAlchemy 2.1 maps a bare "postgresql://" to psycopg (v3); this project ships psycopg2.
if _url.drivername == "postgresql":
    _url = _url.set(drivername="postgresql+psycopg2")
sqlalchemy_url = _url.render_as_string(hide_password=False)
config_section.set_main_option("sqlalchemy.url", sqlalchemy_url.replace("%", "%%"))

if config_section.config_file_name is not None:
    fileConfig(config_section.config_file_name)

target_metadata = None


def run_migrations_offline() -> None:
    context.configure(
        url=sqlalchemy_url,
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config_section.get_section(config_section.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
