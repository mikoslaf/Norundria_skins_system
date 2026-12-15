#!/usr/bin/env sh
# Linux / macOS
cd "$(dirname "$0")" || exit 1
command -v uv >/dev/null 2>&1 || { echo "Zainstaluj uv: https://docs.astral.sh/uv/"; exit 1; }
# Kod 75: program się zaktualizował i uruchamia się od nowa. Powłoka wczytuje całą pętlę, zanim ją
# wykona, więc podmiana tego pliku przez aktualizację niczego tu nie psuje.
while :; do
    uv run --frozen --no-dev python -m norundria_skins --petla "$@"
    code=$?
    [ "$code" -eq 75 ] || exit "$code"
done
