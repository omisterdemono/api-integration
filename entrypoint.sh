#!/bin/sh
set -e

echo "Waiting for Postgres..."

python3 - <<END
import os
import time
import psycopg2
from psycopg2 import OperationalError

host = os.environ.get("POSTGRES_HOST", "postgres")
port = int(os.environ.get("POSTGRES_PORT", 5432))
user = os.environ.get("POSTGRES_USER")
password = os.environ.get("POSTGRES_PASSWORD")
database = os.environ.get("POSTGRES_DB")

while True:
    try:
        conn = psycopg2.connect(
            host=host,
            port=port,
            user=user,
            password=password,
            dbname=database,
            connect_timeout=1
        )
        conn.close()
        break
    except OperationalError:
        print("Postgres is unavailable - sleeping")
        time.sleep(3)
END

echo "Postgres is up!"

# Alembic
if ! PGPASSWORD=$POSTGRES_PASSWORD psql -h "$POSTGRES_HOST" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "\dt alembic_version" 2>/dev/null | grep alembic_version >/dev/null 2>&1; then
    echo "Running Alembic migrations..."
    alembic upgrade head
else
    echo "Alembic already applied. Skipping migrations."
fi

exec uvicorn main:app --host 0.0.0.0 --port 8000
