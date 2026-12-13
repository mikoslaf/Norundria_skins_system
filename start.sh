#!/usr/bin/env sh
# Linux / macOS
cd "$(dirname "$0")" || exit 1
command -v uv >/dev/null 2>&1 || { echo "Zainstaluj uv: https://docs.astral.sh/uv/"; exit 1; }
[ -f .env ] || cp .env.example .env
exec uv run --frozen --no-dev python -m norundria_skins "$@"
