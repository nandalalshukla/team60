"""Load the schema + the small test fixture into DATABASE_URL, for development
until the data person's real seed script is ready.

    uv run python scripts/dev_seed.py --yes

WARNING: drops and recreates every table in that database.
"""

import sys
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.config import get_settings  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    if "--yes" not in sys.argv:
        sys.exit("This wipes all tables in DATABASE_URL. Re-run with --yes to continue.")
    url = get_settings().database_url
    if not url:
        sys.exit("DATABASE_URL is not set in .env")
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute((ROOT / "db/schema.sql").read_text(encoding="utf-8"))
        conn.execute((ROOT / "tests/fixtures/test_data.sql").read_text(encoding="utf-8"))
        n = conn.execute("SELECT count(*) FROM contacts").fetchone()[0]
    print(f"Schema created and fixture loaded: {n} contacts.")


if __name__ == "__main__":
    main()
