# Norundria Skins

Trwałe linki do skinów NPC (mod CustomNPC) przechowywanych na GitHubie. Wklejasz link albo plik,
a po około 2 sekundach masz w schowku link `raw.githubusercontent.com`, który działa zawsze.

Skiny trafiają do [mikoslaf/Norundria_skins](https://github.com/mikoslaf/Norundria_skins), gdzie obowiązuje
zasada **tylko dodawanie**: niczego nie da się podmienić, a usunięte pliki są automatycznie przywracane.

## Co potrafi

- **Konsola:** link albo plik → link z GitHuba w schowku; hurtowa zamiana starych linków w plikach klonów CustomNPC i u NPC postawionych w świecie.
- **Skrót klawiszowy (Windows):** skopiuj adres obrazka, naciśnij Ctrl+Alt+V → link w schowku. Także w tle, z ikonką przy zegarze.
- **Pomocnik w przeglądarce** (tylko na tym komputerze): galeria, podgląd 3D, dodawanie, edytor skinów, narzędzia.
- **Pilnowanie zasady „nic nie znika”:** strażnik w repozytorium, rejestr skinów, przywracanie, kopie zapasowe.

## Dla użytkowników

Pobierz `Norundria_Skins.zip` z zakładki Releases, rozpakuj i uruchom `start.bat`.
Pełna instrukcja: [PORADNIK.md](PORADNIK.md).

## Dla programisty

```
uv run python -m norundria_skins             # konsola (i strona na localhost, ikonka, skrót)
uv run python -m norundria_skins --w-tle     # to samo bez czarnego okna (Windows)
uv run pytest                                # testy; logika edytora wymaga Node.js, bez niego jest pomijana
uv run python tools/setup_skins_repo.py      # konfiguracja repo skinów (tylko właściciel)
uv run python tools/test_guard_live.py       # testy na prawdziwym GitHubie, na gałęziach test-*
uv run python tools/test_upload_live.py
uv run python tools/test_integrity_live.py
```

Wydanie paczki dla użytkowników: wypchnięcie tagu `v*` (np. `v1.0.0`). Próbne zbudowanie paczki bez publikacji: `gh workflow run release.yml`.
Ikona: `uv run python tools/make_icon.py`.

Architektura i etapy prac: [PLAN.md](PLAN.md). Szablon strażnika: [skins_repo/](skins_repo/).
