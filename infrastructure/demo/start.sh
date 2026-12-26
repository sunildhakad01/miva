#!/bin/sh
# Public text demo. The gateway binds $PORT at once so the host's port and health checks
# pass; PostgreSQL and the mock backend start in the background on 127.0.0.1 only.
set -eu
log() { echo "[start] $*"; }

start_backend() {
  PGBIN=$(ls -d /usr/lib/postgresql/*/bin | head -n1)
  PGDATA=/tmp/pgdata
  if [ ! -s "$PGDATA/PG_VERSION" ]; then
    log "initdb"
    "$PGBIN/initdb" -D "$PGDATA" -U miva -E UTF8 --locale=C.UTF-8 --auth=trust >/tmp/initdb.log 2>&1 \
      || { cat /tmp/initdb.log; log "initdb FAILED"; return 1; }
  fi
  log "starting PostgreSQL"
  "$PGBIN/pg_ctl" -D "$PGDATA" -t 300 -w -l /tmp/pg.log \
    -o "-c listen_addresses=127.0.0.1 -p 5432 -k /tmp -c shared_buffers=16MB -c max_connections=20 -c dynamic_shared_memory_type=mmap" \
    start >/dev/null || { cat /tmp/pg.log; log "PostgreSQL FAILED"; return 1; }
  "$PGBIN/createdb" -h 127.0.0.1 -U miva miva 2>/dev/null || true
  log "starting mock backend"
  MIVA_DATABASE_URL=postgresql://miva@127.0.0.1:5432/miva \
    uvicorn miva_mock_backend.app:create_app --factory --host 127.0.0.1 --port 8100 --log-level warning &
  i=0
  until python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8100/v1/healthz')" 2>/dev/null; do
    i=$((i + 1))
    if [ "$i" -gt 300 ]; then log "mock backend did not start"; return 1; fi
    sleep 1
  done
  log "mock backend ready"
}

start_backend &
log "starting gateway on port ${PORT:-8000}"
exec uvicorn miva_gateway.app:create_app --factory --host 0.0.0.0 --port "${PORT:-8000}" \
  --proxy-headers --forwarded-allow-ips='*'
