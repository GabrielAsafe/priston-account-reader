#!/usr/bin/env bash
set -euo pipefail
[[ $# == 1 ]] || { echo 'Usage: run-client.sh ETERVALE' >&2; exit 2; }
repo=$(realpath -e "$1")
settings="$repo/data/client-migration.json"
mkdir -p "$repo/data"
if [[ ! -e "$settings" ]]; then
  (umask 077; printf '{"version":1,"serverAddress":"tcp://localhost:10009"}\n' > "$settings")
fi
python3 - "$settings" <<'PY'
import json,sys
with open(sys.argv[1]) as f: d=json.load(f)
if d.get('serverAddress') != 'tcp://localhost:10009': raise SystemExit('Configuração de teste não aponta ao localhost; corrigir antes de continuar.')
PY
cd "$repo"
exec dotnet run --project Client/PristonTale -c Release --no-launch-profile -- --settings "$settings"
