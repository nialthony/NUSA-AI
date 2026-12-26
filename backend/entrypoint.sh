#!/bin/sh
set -eu
# Migrasi dulu, baru server. DB lama yang skemanya sudah ada dari create_all:
# jalankan sekali `alembic stamp head` sebelum deploy pertama versi ini.
alembic -c alembic.ini upgrade head
exec uvicorn server:app --host 0.0.0.0 --port "${PORT:-8000}"
