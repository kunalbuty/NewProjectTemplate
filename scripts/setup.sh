#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
case "${1:-}" in
  -h|--help)
    echo 'Usage: bash scripts/setup.sh [--no-start]'
    echo 'Installs dependencies, prompts for the project/MySQL details, provisions the DB, and creates an application admin.'
    exit 0 ;;
  ''|--no-start) ;;
  *) echo 'Usage: bash scripts/setup.sh [--no-start]' >&2; exit 1 ;;
esac
source "$root/scripts/check-tools.sh"
check_node
python_bin="${PYTHON:-}"
if [[ -z "$python_bin" ]]; then
  if command -v python3.12 >/dev/null; then python_bin=python3.12; else python_bin=python3; fi
fi
if ! command -v "$python_bin" >/dev/null || ! "$python_bin" -c 'import sys; assert sys.platform == "linux" and sys.version_info >= (3, 12)'; then
  echo 'Install Linux Python 3.12+ with venv support, or set PYTHON to its executable.' >&2
  exit 1
fi
if [[ -d Backend/.venv && ! -x Backend/.venv/bin/python ]]; then
  echo 'Backend/.venv is not a Linux environment. Remove it and rerun setup.' >&2
  exit 1
fi
if [[ -d .run && -x Backend/.venv/bin/python ]]; then
  echo 'Stopping this project’s managed processes before updating dependencies.'
  bash scripts/stop-all.sh
fi
if [[ "$root" == /mnt/* ]]; then
  echo 'Tip: keep the project under ~/projects inside WSL for faster installs and reliable reloads.' >&2
fi
if [[ ! -d Backend/.venv ]]; then "$python_bin" -m venv Backend/.venv; fi
Backend/.venv/bin/python -m pip install -r Backend/requirements-dev.txt
(cd Backend && .venv/bin/python -m scripts.project_setup "$@")
