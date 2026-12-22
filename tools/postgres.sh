#!/bin/sh
# One private PostgreSQL cluster per checkout. No TCP listener.
set -eu
umask 077
cd "$(dirname "$0")/.."
export PATH="$PWD/.tools/pg/bin:$PATH"
data="$PWD/.tools/pgdata"
export PGHOST="$data" PGPORT=55432
unset PGSERVICE PGUSER PGDATABASE
case "$(postgres -V)" in
  *" 17."*) ;;
  *) echo 'Select PostgreSQL 17 in PATH' >&2; exit 1 ;;
esac
case "${1:-}" in
  start)
    if [ ! -f "$data/PG_VERSION" ]; then
      initdb -D "$data" --encoding=UTF8 --locale=C --auth-local=peer --auth-host=reject
    fi
    exec postgres -D "$data" -h '' -k "$data" -p "$PGPORT" -c logging_collector=off -c log_error_verbosity=terse -c log_min_error_statement=panic -c log_parameter_max_length_on_error=0 ;;
  create)
    for db in semesterflow_dev semesterflow_test semesterflow_e2e; do
      if ! psql -X -d postgres -Atc "SELECT 1 FROM pg_database WHERE datname='$db'" | grep -qx 1; then
        createdb "$db"
      fi
    done ;;
  *) echo 'Usage: sh tools/postgres.sh start|create' >&2; exit 2 ;;
esac
