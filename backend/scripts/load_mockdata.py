"""Load the checked-in campus directory and knowledge base into PostgreSQL."""

import argparse
import csv
import re
import sys
from io import StringIO
from pathlib import Path
from textwrap import wrap

import psycopg
from psycopg import sql

ROOT = Path(__file__).resolve().parents[1]
MOCK_DATA = ROOT.parent / "mockdata"
sys.path.insert(0, str(ROOT))

from app.core.config import get_settings  # noqa: E402
from app.pipeline.retrieval import FastEmbedEmbeddings  # noqa: E402

TABLES = (
    "departments", "contacts", "routing_rules", "slot_definitions", "schemes", "key_dates",
    "exam_schedule", "timetables", "nearby_hostels", "health_providers", "helplines",
)
APP_TABLES = (*TABLES, "kb_chunks", "sessions", "messages", "support_email_deliveries")


def read_tables() -> dict[str, tuple[list[str], str]]:
    tables = {}
    for table in TABLES:
        content = (MOCK_DATA / "tables" / f"{table}.csv").read_text(encoding="utf-8-sig")
        header, *rows = csv.reader(StringIO(content))
        if not rows or any(not re.fullmatch(r"[a-z_]+", name) for name in header):
            raise ValueError(f"Invalid or empty mock data table: {table}")
        if any(len(row) != len(header) for row in rows):
            raise ValueError(f"Incorrect number of columns in {table}")
        tables[table] = (header, content)
    return tables


def read_chunks() -> list[tuple[str, str, str, int, str]]:
    chunks = []
    for source in sorted((MOCK_DATA / "kb").glob("*/*.md")):
        # The clinic directory and leave policies are in scope. Clinical self-care guidance
        # is reserved for health professionals and stays out of the conversational index.
        if source.stem == "when_to_see_a_doctor":
            continue
        first, _, body = source.read_text(encoding="utf-8").partition("\n")
        title = first.removeprefix("# ").strip()
        path = source.relative_to(ROOT.parent).as_posix()
        passages = []
        for section in re.split(r"(?=^#{2,3} )", body, flags=re.MULTILINE):
            if not section.strip():
                continue
            heading, sep, paragraph = section.strip().partition("\n")
            if not heading.startswith("#"):
                paragraph, heading = section, ""
            for piece in wrap(" ".join(paragraph.split()), width=475, break_long_words=False, break_on_hyphens=False):
                passages.append(f"{heading.lstrip('# ')}: {piece}" if heading and sep else piece)
        chunks.extend((source.parent.name, title, path, i, text) for i, text in enumerate(passages))
    if not chunks:
        raise ValueError("No Markdown knowledge base chunks found")
    return chunks


def apply_migrations(conn: psycopg.Connection) -> None:
    for migration in sorted((ROOT / "db/migrations").glob("*.sql")):
        conn.execute(migration.read_text(encoding="utf-8"))


def load_reference_data(conn: psycopg.Connection, tables: dict, chunks: list, vectors: list) -> None:
    conn.execute(sql.SQL("TRUNCATE {} RESTART IDENTITY").format(
        sql.SQL(", ").join(map(sql.Identifier, (*TABLES, "kb_chunks")))
    ))
    with conn.cursor() as cursor:
        for table, (headers, content) in tables.items():
            command = sql.SQL("COPY {} ({}) FROM STDIN WITH (FORMAT CSV, HEADER true)").format(
                sql.Identifier(table), sql.SQL(", ").join(map(sql.Identifier, headers))
            )
            with cursor.copy(command) as copy:
                copy.write(content)
        cursor.executemany(
            """INSERT INTO kb_chunks (domain, source_title, source_file, chunk_index, content, embedding)
               VALUES (%s, %s, %s, %s, %s, %s::vector)""",
            [(*chunk, "[" + ",".join(f"{value:.7f}" for value in vector) + "]") for chunk, vector in zip(chunks, vectors)],
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="Validate input files without using Postgres or embeddings")
    mode.add_argument("--apply", action="store_true", help="Replace the reference data and KB, preserving sessions/messages")
    mode.add_argument("--migrate-only", action="store_true", help="Apply additive migrations without changing reference data")
    parser.add_argument("--initialize", action="store_true", help="Create the base schema in an empty database")
    args = parser.parse_args()
    if args.initialize and not args.apply:
        parser.error("--initialize requires --apply")

    if not args.migrate_only:
        tables, chunks = read_tables(), read_chunks()
        print(f"Validated {len(tables)} CSV tables and {len(chunks)} KB passages")
    if args.check:
        return

    settings = get_settings()
    if not settings.database_url:
        parser.error("Set DATABASE_URL in backend/.env first")
    if args.migrate_only:
        with psycopg.connect(settings.database_url) as conn:
            apply_migrations(conn)
        print("Applied additive migrations")
        return

    embeddings = FastEmbedEmbeddings(settings.embedding_model, settings.embedding_cache_dir)
    vectors = embeddings.embed_documents([chunk[-1] for chunk in chunks])
    if len(vectors) != len(chunks) or any(len(vector) != 384 for vector in vectors):
        raise ValueError("The embedding model must return one 384-dimensional vector per KB passage")
    with psycopg.connect(settings.database_url) as conn:
        if args.initialize:
            if any(conn.execute("SELECT to_regclass(%s)", (table,)).fetchone()[0] for table in APP_TABLES):
                raise SystemExit("Existing app tables found. Use --apply without --initialize to reload reference data.")
            conn.execute((ROOT / "db/schema.sql").read_text(encoding="utf-8"))
        apply_migrations(conn)
        load_reference_data(conn, tables, chunks, vectors)
    print("Loaded the mock directory and knowledge base")


if __name__ == "__main__":
    main()
