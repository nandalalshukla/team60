"""Async Postgres connection pool (psycopg 3)."""

from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool


def make_pool(conninfo: str, *, min_size: int = 1, max_size: int = 5) -> AsyncConnectionPool:
    return AsyncConnectionPool(
        conninfo,
        min_size=min_size,
        max_size=max_size,
        open=False,  # opened in FastAPI's lifespan, so import never touches the network
        kwargs={
            "row_factory": dict_row,  # rows come back as dicts
            "autocommit": True,
            # Neon's pooled endpoint is PgBouncer: avoid server-side prepared statements.
            "prepare_threshold": None,
        },
        check=AsyncConnectionPool.check_connection,  # Neon drops idle connections
    )
