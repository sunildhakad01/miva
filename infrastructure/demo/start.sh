#!/bin/sh
# Starts PostgreSQL and the mock backend on localhost only, then the public gateway.
set -eu
PGBIN=$(ls -d /usr/lib/postgresql/*/bin | head -n1)
PGDATA=/tmp/pgdata
SOCK=/tmp
if [ ! -s "$PGDATA/PG_VERSION" ]; then
  "$PGBIN/initdb" -D "$PGDATA" -U miva -E UTF8 --locale=C.UTF-8 --auth=trust >/dev/null
fi
"$PGBIN/pg_ctl" -D "$PGDATA" -o "-c listen_addresses=127.0.0.1 -p 5432 -k $SOCK -c shared_buffers=32MB -c max_connections=30" -l /tmp/pg.log -w start
"$PGBIN/createdb" -h 127.0.0.1 -U miva miva 2>/dev/null || true

MIVA_DATABASE_URL=postgresql://miva@127.0.0.1:5432/miva \
  uvicorn miva_mock_backend.app:create_app --factory --host 127.0.0.1 --port 8100 --log-level warning &

i=0
until python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8100/v1/healthz')" 2>/dev/null; do
  i=$((i + 1)); [ "$i" -gt 60 ] && { echo "mock backend did not start" >&2; exit 1; }
  sleep 0.5
done

exec uvicorn miva_gateway.app:create_app --factory --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips='*'
