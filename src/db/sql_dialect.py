"""SQL dialect helpers for PostgreSQL vs SQLite."""
from src.db.connection import engine

_is_sqlite = str(engine.url).startswith("sqlite")


def round_col(col: str, digits: int = 4) -> str:
    if _is_sqlite:
        return f"ROUND({col}, {digits})"
    return f"ROUND({col}::numeric, {digits})"


def bool_true() -> str:
    return "1" if _is_sqlite else "TRUE"
