#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
source "$root/scripts/check-tools.sh"
check_node
cd "$root/Admin"
[[ -f .env ]] || cp .env.example .env
npm --prefix Frontend ci
echo 'Admin frontend ready. Start it with: npm --prefix Admin/Frontend run dev'
echo 'Create an admin from Backend using: .venv/bin/python -m scripts.setup_db --seed-admin'
