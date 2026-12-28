# Norundria Skins

Trwałe linki do skinów NPC (mod CustomNPC) przechowywanych na GitHubie. Wklejasz link albo plik,
a po około 2 sekundach masz w schowku link `raw.githubusercontent.com`, który działa zawsze.

Skiny trafiają do [mikoslaf/Norundria_skins](https://github.com/mikoslaf/Norundria_skins), gdzie obowiązuje
zasada **tylko dodawanie**: niczego nie da się podmienić, a usunięte pliki są automatycznie przywracane.

## Co potrafi

- **Galeria w przeglądarce** (główna część, tylko na tym komputerze): skiny pogrupowane po osobach, podgląd 3D, dodawanie, edytor skinów (także HD), narzędzia. Otwiera się dwuklikiem, bez czarnego okna.
- **Skiny mobów** (świnia, pająk, koń…): program sam rozpoznaje model albo daje go wybrać, galeria pokazuje skin w 3D na modelu moba, a tekstury 2:1 zapisuje jako kwadrat, bo tylko taki CustomNPC dobrze pokazuje na mobie.
- **Przebarwianie w edytorze:** klik w kolor zaznacza go z odcieniami (albo grupę z listy), a nowy kolor zmienia całą część stroju z zachowanym cieniowaniem; pędzel i „Maluj tylko” ograniczają miejsce, a kolory frakcji pod nazwą (np. „Granat straży”) dają ten sam odcień wszystkim NPC frakcji.
- **Migracja NPC** (w galerii: Narzędzia, w konsoli: `:migruj`): hurtowa zamiana starych linków w plikach klonów CustomNPC i u NPC postawionych w świecie, z kopią, raportem i listą zmienionych plików do wgrania na serwer.
- **Naprawa klonów** (w galerii: Narzędzia): klony z Mob Clonera, po których postawieniu NPC znika (wraca tam, gdzie go sklonowano, przez opcję `fix_mc-2025` moda RandomPatches). Program usuwa z nich zapamiętany obrys `BoundingBox`, bajt w bajt i z kopią folderu.
- **Konsola:** link albo plik → link z GitHuba w schowku; narzędzia z galerii (poza naprawą klonów), w tym migracja NPC.
- **Raporty z sesji RP** (zakładka „Sesje”; widać ją u właściciela repozytorium albo po wpisaniu `SESSION_REPORTS=true` w `.env`): program znajduje sesje w logach Minecrafta, także rozbite na kilka plików i dni, i układa raport na Discorda: uczestników, NPC, nagrody i straty. Opis akcji pisze AI z własnym kluczem (darmowe Gemini albo płatny Claude, model do wyboru) albo dowolny czat przez „Kopiuj polecenie”. Raport się kopiuje albo wysyła przez webhook.
- **Pisanie na czat** (zakładka „Pisanie”): pole na kwestie i narrację, które podkreśla literówki, brakujące przecinki i źle odmienione słowa i podpowiada poprawne. Działa bez internetu: słowa sprawdza korektor Windows, a zdania małe modele dołączone do programu. Zna też własny słownik oraz imiona i częste nazwy z logów gry. Tekst sam dzieli się na wiadomości do 256 znaków, z powtórzoną komendą i gwiazdkami, i nigdzie się nie zapisuje.
- **Zestawy pancerzy NPC** (zakładka „Pancerze”): na postaci wybiera się przedmioty i ich jakość z „Cennika 3.0”, a program na bieżąco liczy sześć trójek punktów do wklejenia w grze (także ze specjalizacją „Chodząca twierdza”) oraz cenę i wagę zestawu. Na początek jest osiem szablonów, od bandyty po rycerza. Zapisane zestawy są wspólne: leżą jako pliki JSON w repozytorium skinów, autor może je zmieniać, a inni klonować. Listę można przeszukiwać i filtrować etykietami, a do każdego zapisu zestawu da się wrócić.
- **Skrót klawiszowy (Windows):** skopiuj adres obrazka, naciśnij Ctrl+Alt+V → link w schowku. Także w tle, z ikonką przy zegarze.
- **Pilnowanie zasady „nic nie znika”:** strażnik w repozytorium, rejestr skinów, przywracanie, kopie zapasowe.
- **Aktualizacja jednym przyciskiem:** w galerii (Narzędzia → Aktualizacja programu) program sprawdza najnowsze wydanie na GitHubie, podmienia tylko zmienione pliki (z kopią i wycofaniem po błędzie) i sam uruchamia się ponownie. Klucz, nick, ustawienia i dane zostają.
- **Konto na komputerze:** program działa tylko z kluczem dostępu od administratora. Klucz i nick wpisuje się raz; zapisują się zaszyfrowane (Windows DPAPI), więc w folderze wysłanym komuś innemu klucz się nie odczyta.

## Dla użytkowników

Pobierz `Norundria_Skins.zip` z zakładki Releases, rozpakuj i uruchom `galeria.bat`. W przeglądarce otworzy się ekran powitalny: wpisz klucz od administratora i swój nick. Konsola: `start.bat`.
Pełna instrukcja: [PORADNIK.md](PORADNIK.md).

## Dla programisty

```
uv run python -m norundria_skins             # konsola (i strona na localhost, ikonka, skrót)
uv run python -m norundria_skins --galeria   # w tle, bez czarnego okna, i od razu galeria (Windows)
uv run python -m norundria_skins --w-tle     # w tle; galeria tylko, gdy brakuje klucza albo nicku (Windows)
uv run pytest                                # testy; logika edytora wymaga Node.js, bez niego jest pomijana
uv run python tools/setup_skins_repo.py      # konfiguracja repo skinów (tylko właściciel)
uv run python tools/test_guard_live.py       # testy na prawdziwym GitHubie, na gałęziach test-*
uv run python tools/test_upload_live.py
uv run python tools/test_integrity_live.py
```

Klucz i nick: `data\konto.bin` (DPAPI; poza Windows `~/.config/norundria-skins/konto.json`). Zmienna `NORUNDRIA_GITHUB_TOKEN` ma pierwszeństwo i nigdy nie trafia do pliku.

Wydanie paczki dla użytkowników: podnieś wersję (`__version__` w `norundria_skins/__init__.py` i `version` w `pyproject.toml`, potem `uv lock`), wypchnij zmiany i tag `v<wersja>` (np. `v1.0.1`). Workflow odrzuci tag niezgodny z `__version__`. Z tego wydania programy użytkowników zaktualizują się przyciskiem w galerii. Próbne zbudowanie paczki bez publikacji: `gh workflow run release.yml`.
Ikona: `uv run python tools/make_icon.py` (tworzy `ikona.ico` z logo w `web/static/logo.png`).

Podpowiedzi do zdań w zakładce „Pisanie”: `uv run tools/train_grammar.py KATALOG` liczy modele od nowa. Skąd wziąć teksty, mówi początek skryptu, a skąd są gotowe pliki, `norundria_skins/grammar/files/LICENCJE.txt`.

Przedmioty, punkty, ceny, wagi i szablony w zakładce „Pancerze”: `norundria_skins/web/static/armour.json`. Gdy zmieni się cennik, wystarczy poprawić ten plik i wydać nową wersję: zapisane zestawy pamiętają tylko części i jakość.

Architektura i etapy prac: [PLAN.md](PLAN.md). Szablon strażnika: [skins_repo/](skins_repo/).
