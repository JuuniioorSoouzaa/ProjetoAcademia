import hashlib
import os
import subprocess
from contextlib import closing
from pathlib import Path
from uuid import uuid4

import pg8000.dbapi as pg
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
SOURCE_DB = 'high_academia'


def postgres(*args, capture_output=False):
    return subprocess.run(
        ['docker', 'compose', 'exec', '-T', 'db', *args], cwd=ROOT,
        check=True, text=True, capture_output=capture_output,
    ).stdout


def connect(database):
    return pg.connect(host='127.0.0.1', port=int(os.getenv('HIGH_DB_PORT', '5433')),
                      database=database, user='high_academia', password=os.environ['HIGH_DB_PASSWORD'], timeout=5)


def database_state(cursor):
    cursor.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename")
    tables = [row[0] for row in cursor.fetchall()]
    state = {}
    for table in tables:
        identifier = '"' + table.replace('"', '""') + '"'
        cursor.execute(f'''
            SELECT encode(sha256(convert_to(to_jsonb(snapshot_row)::text, 'UTF8')), 'hex')
            FROM public.{identifier} AS snapshot_row ORDER BY 1
        ''')
        fingerprints = cursor.fetchall()
        digest = hashlib.sha256()
        for (fingerprint,) in fingerprints:
            digest.update(fingerprint.encode('ascii'))
        state[table] = (len(fingerprints), digest.hexdigest())

    cursor.execute('''
        SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid)
        FROM pg_constraint WHERE connamespace = 'public'::regnamespace ORDER BY 1, 2
    ''')
    constraints = cursor.fetchall()
    cursor.execute('''
        SELECT tablename, indexname, indexdef FROM pg_indexes WHERE schemaname = 'public' ORDER BY 1, 2
    ''')
    indexes = cursor.fetchall()
    return state, constraints, indexes


def main():
    load_dotenv(ROOT / '.env')
    restored_db = f'high_academia_restore_{uuid4().hex[:16]}'
    archive = postgres('mktemp', '/tmp/high-academia-restore-XXXXXXXX', capture_output=True).strip()
    created = False
    try:
        with closing(connect(SOURCE_DB)) as source:
            cursor = source.cursor()
            cursor.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            cursor.execute("SET LOCAL TIME ZONE 'UTC'")
            cursor.execute('SELECT pg_export_snapshot()')
            snapshot = cursor.fetchone()[0]
            postgres('pg_dump', '-U', 'high_academia', '-d', SOURCE_DB, '--format=custom',
                     '--snapshot', snapshot, '--file', archive)
            expected = database_state(cursor)
        postgres('createdb', '-U', 'high_academia', '--template=template0', restored_db)
        created = True
        postgres('pg_restore', '-U', 'high_academia', '--exit-on-error', '--single-transaction',
                 '-d', restored_db, archive)
        with closing(connect(restored_db)) as restored:
            cursor = restored.cursor()
            cursor.execute("SET LOCAL TIME ZONE 'UTC'")
            actual = database_state(cursor)
            cursor.execute('SELECT version FROM schema_migrations ORDER BY version')
            versions = ', '.join(row[0] for row in cursor.fetchall())

        if actual != expected:
            changed = sorted(table for table in expected[0].keys() | actual[0].keys()
                             if expected[0].get(table) != actual[0].get(table))
            raise RuntimeError(f'Restauração divergente. Tabelas divergentes: {changed}. '
                               f'Restrições iguais: {expected[1] == actual[1]}. Índices iguais: {expected[2] == actual[2]}.')
        print(f'Restauração verificada. {len(actual[0])} tabelas, {len(actual[1])} restrições, '
              f'{len(actual[2])} índices. Migrações presentes: {versions}.')
    finally:
        try:
            if created:
                postgres('dropdb', '-U', 'high_academia', restored_db)
        finally:
            postgres('rm', '-f', '--', archive)


if __name__ == '__main__':
    main()
