#!/usr/bin/env bash
set -euo pipefail
[[ $# == 2 ]] || { echo 'Usage: run-server.sh ETERVALE STAGING_DB' >&2; exit 2; }
repo=$(realpath -e "$1")
db=$(realpath -e "$2")
[[ -f "$db" && "$db" != "$(realpath -m "$repo/data/pristontale.db")" ]] || { echo 'Use uma base de staging existente, não a original.' >&2; exit 2; }
cd "$repo"
exec dotnet run --project Server/PristonTale.Server -c Release --no-launch-profile -- --Database:Provider=Sqlite --Database:SqlitePath="$db"
