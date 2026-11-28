#!/usr/bin/env bash
# Shared preflight checks; sourced by setup scripts.
check_node() {
  if ! command -v node >/dev/null || ! command -v npm >/dev/null; then
    echo 'Install Node.js inside WSL (nvm install && nvm use). Windows Node/npm are not supported.' >&2
    return 1
  fi
  if ! node -e 'const [major,minor] = process.versions.node.split(".").map(Number); process.exit(process.platform === "linux" && (major > 22 || (major === 22 && minor >= 12)) ? 0 : 1)'; then
    echo 'Use Linux Node.js 22.12+; .nvmrc selects Node 24.' >&2
    return 1
  fi
  case "$(command -v npm)" in
    /mnt/*|*.cmd|*.exe) echo 'npm resolves to Windows. Activate your Linux Node installation first.' >&2; return 1 ;;
  esac
}
