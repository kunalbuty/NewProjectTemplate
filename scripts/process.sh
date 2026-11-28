#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
python="$root/Backend/.venv/bin/python"
if [[ ! -x "$python" ]]; then
  echo 'Run bash scripts/setup.sh to install the Linux environment first.' >&2
  exit 1
fi
exec "$python" "$root/scripts/manage.py" "$@"
