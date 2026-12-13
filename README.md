# Norundria Skins

Trwałe linki do skinów NPC (mod CustomNPC) przechowywanych na GitHubie. Wklejasz link albo plik,
a po około 2 sekundach masz w schowku link `raw.githubusercontent.com`, który działa zawsze.

Skiny trafiają do [mikoslaf/Norundria_skins](https://github.com/mikoslaf/Norundria_skins), gdzie obowiązuje
zasada **tylko dodawanie**: niczego nie da się podmienić, a usunięte pliki są automatycznie przywracane.

## Dla użytkowników

Pobierz `Norundria_Skins.zip` z zakładki Releases, rozpakuj i uruchom `start.bat`.
Pełna instrukcja: [PORADNIK.md](PORADNIK.md).

## Dla programisty

```
uv run python -m norundria_skins          # konsola
uv run pytest                             # testy
uv run python tools/setup_skins_repo.py   # konfiguracja repo skinów (tylko właściciel)
uv run python tools/test_upload_live.py   # testy na prawdziwym GitHubie, na gałęziach test-*
```

Architektura i etapy prac: [PLAN.md](PLAN.md). Szablon strażnika: [skins_repo/](skins_repo/).
