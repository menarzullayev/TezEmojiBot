from __future__ import annotations

import asyncio
import os
from logging.config import fileConfig

from sqlalchemy import make_url, pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context
from tezemoji.config import settings as config

config_section = context.config
_url = make_url(os.getenv("SQLALCHEMY_URL", config.POSTGRES_DSN))
# Same async driver as the app (asyncpg); a bare "postgresql://" maps to it.
if _url.drivername == "postgresql":
    _url = _url.set(drivername="postgresql+asyncpg")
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


def _do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


async def _run_async_migrations() -> None:
    connectable = async_engine_from_config(
        config_section.get_section(config_section.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(_do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(_run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
