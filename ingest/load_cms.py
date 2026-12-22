#!/usr/bin/env python3
"""Load the CMS hospital CSVs into Postgres (database `cms_hospitals`, schema `raw`).

Every column is loaded as text with snake_case names; typing and cleaning
happen in the dbt staging layer. Each run fully reloads the tables in one
transaction, so readers never see a half-loaded raw layer.

Connection settings come from the standard libpq environment variables
(PGHOST, PGPORT, PGUSER, PGPASSWORD). The target database is created if it
does not exist. Set READ_ROLE to grant a read-only role access to raw.

Usage: python ingest/load_cms.py data/raw/<date>
"""
import csv
import os
import re
import sys
from pathlib import Path

import psycopg

DB = os.environ.get("CMS_DB", "cms_hospitals")
READ_ROLE = os.environ.get("READ_ROLE")


def snake(name: str) -> str:
    s = re.sub(r"[^0-9a-zA-Z]+", "_", name.strip().lstrip("﻿")).strip("_").lower()
    return s if not s[:1].isdigit() else "c_" + s


def main(folder: str) -> None:
    folder = Path(folder)
    admin_db = os.environ.get("PGDATABASE", "postgres")
    with psycopg.connect(dbname=admin_db, autocommit=True) as c:
        if not c.execute("select 1 from pg_database where datname = %s", (DB,)).fetchone():
            c.execute(f'create database "{DB}"')
            print(f"created database {DB}")

    with psycopg.connect(dbname=DB) as conn:
        conn.execute("create schema if not exists raw")
        for f in sorted(folder.glob("*.csv")):
            table = f.stem
            with f.open(newline="", encoding="utf-8-sig", errors="replace") as fh:
                rows = csv.reader(fh)
                header = [snake(h) for h in next(rows)]
                seen: dict[str, int] = {}
                for i, h in enumerate(header):  # de-duplicate column names
                    if h in seen:
                        seen[h] += 1
                        header[i] = f"{h}_{seen[h]}"
                    else:
                        seen[h] = 0
                existing = [r[0] for r in conn.execute(
                    "select column_name from information_schema.columns "
                    "where table_schema = 'raw' and table_name = %s order by ordinal_position",
                    (table,),
                )]
                if existing == header + ["_source_file", "_loaded_at"]:
                    # Same layout: empty and refill, so dbt views built on it stay valid.
                    conn.execute(f'truncate raw."{table}"')
                else:
                    # New file or CMS changed the columns: recreate. CASCADE drops dependent
                    # dbt views; the next `dbt build` recreates them (or fails loudly if a
                    # column it uses has gone).
                    if existing:
                        print(f"raw.{table}: columns changed, recreating (dependent views dropped)")
                    conn.execute(f'drop table if exists raw."{table}" cascade')
                    cols = ", ".join(f'"{h}" text' for h in header)
                    conn.execute(
                        f'create table raw."{table}" ({cols}, _source_file text, '
                        "_loaded_at timestamptz default now())"
                    )
                collist = ", ".join(f'"{h}"' for h in header) + ", _source_file"
                n = 0
                with conn.cursor().copy(f'copy raw."{table}" ({collist}) from stdin') as cp:
                    for r in rows:
                        r = (r + [None] * len(header))[: len(header)]
                        cp.write_row([v if v != "" else None for v in r] + [f.name])
                        n += 1
            print(f"raw.{table}: {n} rows, {len(header)} columns")

        if READ_ROLE:
            conn.execute(f'grant usage on schema raw to "{READ_ROLE}"')
            conn.execute(f'grant select on all tables in schema raw to "{READ_ROLE}"')


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
