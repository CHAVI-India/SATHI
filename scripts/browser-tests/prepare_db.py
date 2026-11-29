"""Recreate the dedicated browser-E2E database.

Uses the same credentials Django itself uses (from the repo .env) so it
works against whatever Postgres the project is configured for — no psql
interactive password prompts, no new roles. The app user has already
proven CREATEDB rights (the Django test runner creates test_chaviprom).
"""
import os
import sys

from dotenv import dotenv_values

DB_NAME = 'chaviprom_browser'


def main(repo_root):
    env_file = os.path.join(repo_root, '.env')
    values = {k: str(v) for k, v in dotenv_values(env_file).items()
              if v is not None}
    host = values.get('DJANGO_DATABASE_HOST', 'localhost')
    port = values.get('DJANGO_DATABASE_PORT', '5432')
    user = values.get('DJANGO_DATABASE_USER', '')
    password = values.get('DJANGO_DATABASE_PASSWORD', '')

    import psycopg2
    conn = psycopg2.connect(host=host, port=port, user=user,
                            password=password, dbname='postgres')
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute(
        "SELECT 1 FROM pg_database WHERE datname = %s", (DB_NAME,))
    if cur.fetchone():
        cur.close()
        conn.close()
        print(f'dropping {DB_NAME}')
        drop_conn = psycopg2.connect(host=host, port=port, user=user,
                                     password=password, dbname='postgres')
        drop_conn.autocommit = True
        dcur = drop_conn.cursor()
        dcur.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
            "WHERE datname = %s AND pid <> pg_backend_pid()", (DB_NAME,))
        dcur.execute(f'DROP DATABASE "{DB_NAME}"')
        dcur.close()
        drop_conn.close()
    cur.execute(f'CREATE DATABASE "{DB_NAME}"')
    cur.close()
    conn.close()
    print(f'{DB_NAME} ready (host={host} port={port} user={user})')
    return 0


if __name__ == '__main__':
    repo_root = os.path.abspath(
        os.path.join(os.path.dirname(__file__), '..', '..'))
    sys.exit(main(repo_root))
