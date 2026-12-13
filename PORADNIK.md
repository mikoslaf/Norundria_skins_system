<!--
  WERSJA ROBOCZA (zgodna z PLAN.md v1.1). Poradnik opisuje działanie programu, który jeszcze nie istnieje,
  i służy też jako specyfikacja jego zachowania. Po implementacji: przejść każdy krok, poprawić nazwy
  przycisków i komunikaty, podmienić przykładowe adresy i dodać zrzuty ekranu.
-->

# Norundria Skins: poradnik

Z tego poradnika dowiesz się, jak uruchomić program **Norundria Skins** i jak z niego korzystać. Nie musisz umieć programować.

**Do czego służy program?**

- **Konsola:** wklejasz link do skina z dowolnej strony, a po około 2 sekundach masz w schowku **trwały link z GitHuba**, który wklejasz NPC w CustomNPC. Taki link nie wygasa i zawsze pokazuje ten sam obrazek. Konsola potrafi też hurtowo zamienić stare linki w plikach NPC.
- **Pomocnik w przeglądarce:** galeria wszystkich skinów z podglądem 3D. Możesz w niej skopiować link jednym kliknięciem, dodać nowy skin albo sklonować istniejący i go zmienić.

> **Najważniejsza zasada: skinów nie da się usunąć ani podmienić.**
> Dzięki temu każdy link, który raz wkleisz do gry, działa na zawsze. Szczegóły znajdziesz w rozdziale [12](#12-nic-nie-znika).

**Spis treści**

1. Czego potrzebujesz
2. Instalacja (tylko raz)
3. Ustawienia (plik `.env`)
4. Jak uruchamiać program
5. Zamiana linku na link z GitHuba
6. Wklejanie linku w CustomNPC
7. Zamiana starych linków w plikach NPC
8. Pomocnik w przeglądarce: galeria
9. Podgląd 3D
10. Dodawanie skinów na stronie
11. Klonowanie i edycja skina
12. Nic nie znika
13. Kopia zapasowa i sprawdzanie
14. Aktualizacja programu
15. Rozwiązywanie problemów
16. Słowniczek
17. Dla administratora: jak przygotować klucz dostępu

---

## 1. Czego potrzebujesz

- Komputera z **Windows 10 lub 11** i dostępu do internetu.
- Około **300 MB** wolnego miejsca. Program sam pobierze potrzebne składniki przy pierwszym uruchomieniu.
- **Klucza dostępu** od administratora, ale tylko jeśli chcesz dodawać skiny. Każda osoba dostaje własny klucz. Bez klucza możesz przeglądać galerię i kopiować linki.

Nie musisz instalować Pythona ani zakładać konta na GitHubie.

---

## 2. Instalacja (tylko raz)

1. **Pobierz program.** Wejdź na stronę projektu (adres poda Ci administrator). W sekcji **Releases** kliknij plik **`Norundria_Skins.zip`**.
2. **Rozpakuj go.** Kliknij pobrany plik prawym przyciskiem myszy, wybierz **Wyodrębnij wszystkie…**, jako miejsce wpisz np. `C:\NorundriaSkins` i kliknij **Wyodrębnij**.
   > Nie uruchamiaj programu bezpośrednio z pliku ZIP. Najpierw go rozpakuj.
3. **Uruchom.** W rozpakowanym folderze kliknij dwukrotnie plik **`start.bat`**.
4. **Jeśli pojawi się niebieskie okno „System Windows ochronił ten komputer”**, kliknij **Więcej informacji**, a potem **Uruchom mimo to**. Windows pokazuje to ostrzeżenie przy każdym skrypcie pobranym z internetu.
5. **Pierwsze uruchomienie.** Program napisze, że musi pobrać potrzebne składniki, i zapyta o zgodę. Wpisz `T` i naciśnij **Enter**. Poczekaj od 1 do 3 minut i nie zamykaj czarnego okna.
6. **Ustawienia.** Na koniec otworzy się Notatnik z plikiem ustawień. Przejdź do rozdziału 3.

> **Wskazówka:** kliknij `start.bat` prawym przyciskiem myszy i wybierz **Wyślij do**, a potem **Pulpit (utwórz skrót)**. Tak samo zrób z `galeria.bat`. W Windows 11 najpierw kliknij **Pokaż więcej opcji**.

---

## 3. Ustawienia (plik `.env`)

Plik `.env` leży w folderze programu. Możesz go otworzyć w każdej chwili: wpisz w konsoli `:ustawienia` i naciśnij Enter.

Każda linia wygląda tak: `NAZWA=wartość`. Linie zaczynające się od `#` to opisy, program je pomija.

Najważniejsze ustawienia:

| Ustawienie | Co wpisać |
|---|---|
| `GITHUB_TOKEN=` | Twój klucz od administratora, wklejony bez spacji, np. `GITHUB_TOKEN=github_pat_11AB…`. Jeśli chcesz tylko oglądać skiny, zostaw puste. |
| `SKIN_FOLDER=` | folder na Twoje skiny, np. `npc`, `npc/miasto` albo `gracze`. Tylko małe litery, cyfry, `-` i `_`. |
| `UPLOADER_NAME=` | Twój pseudonim. Będzie widoczny publicznie przy skinach, które dodasz. Możesz zostawić puste. |
| `NPC_FOLDER=` | (opcjonalnie) folder z plikami NPC do zamiany starych linków (rozdział 7). |

Po zmianach zapisz plik (**Ctrl+S**), zamknij Notatnik i uruchom program ponownie.

Jeśli masz stary plik `.env` z linią `API_KEY=…` (klucz imgbb), możesz ją usunąć, bo program już z niej nie korzysta.

> ⚠️ **Klucz traktuj jak hasło.** Nie wysyłaj go nikomu, nie wklejaj na Discordzie i nie pokazuj na zrzutach ekranu. Nie przekazuj też innym folderu programu, bo zawiera Twój klucz. Niech każdy pobierze własną paczkę i dostanie własny klucz.
> Jeśli Twój klucz wyciekł, powiedz o tym administratorowi. Unieważni go i da Ci nowy. Nawet z Twoim kluczem nikt nie usunie skinów przez program.

---

## 4. Jak uruchamiać program

W folderze programu są dwa pliki do uruchamiania:

| Plik | Kiedy go użyć |
|---|---|
| **`start.bat`** | chcesz zamieniać linki: otwiera się konsola (czarne okno) |
| **`galeria.bat`** | chcesz przeglądać skiny: otwiera się konsola, a do tego strona w przeglądarce |

Działają razem. Jeśli konsola jest już otwarta, możesz w niej wpisać `:g` i nacisnąć Enter, żeby otworzyć stronę. Kliknięcie `galeria.bat`, gdy program już działa, też po prostu otworzy stronę.

> Strona działa tylko wtedy, gdy czarne okno programu jest otwarte. Zamknięcie okna wyłącza też stronę.

---

## 5. Zamiana linku na link z GitHuba

1. Uruchom **`start.bat`**. Zobaczysz napis `Link do zamiany:`.
2. Skopiuj link do obrazka ze skinem. Najlepiej kliknąć obrazek prawym przyciskiem myszy i wybrać **Kopiuj adres obrazu**.
3. Kliknij w czarne okno i wklej link: **Ctrl+V** albo prawy przycisk myszy. Naciśnij **Enter**.
   - Po spacji możesz od razu dopisać nazwę skina, np.: `https://i.imgur.com/abc123.png Kowal Józek`
   - Zamiast linku możesz przeciągnąć plik PNG z pulpitu do okna i nacisnąć **Enter**.
4. Po około 2 sekundach zobaczysz:
   ```
   ✓ Wysłano w 1,8 s — link skopiowany do schowka:
     https://raw.githubusercontent.com/mikoslaf/Norundria_skins/main/skins/npc/kowal-jozek--a3f9c1e07b42.png
   ```
5. Link jest już w schowku. Wklej go w grze (rozdział 6).

Możesz od razu wkleić kolejny link. Aby zakończyć, wpisz `:koniec` albo zamknij okno.

**Przydatne polecenia** (wpisz w oknie i naciśnij Enter):

| Polecenie | Co robi |
|---|---|
| `:folder gracze` | zapisuje kolejne skiny w folderze `gracze`, do zamknięcia programu |
| `:g` | otwiera pomocnika w przeglądarce |
| `:migruj` | zamienia stare linki w plikach NPC (rozdział 7) |
| `:sprawdz` | sprawdza, czy wszystkie skiny są na miejscu |
| `:kopia` | robi kopię zapasową wszystkich skinów |
| `:ustawienia` | otwiera plik ustawień |
| `:pomoc` | pokazuje listę poleceń |
| `:koniec` | kończy pracę |

**Komunikaty, które możesz zobaczyć:**

| Komunikat | Co oznacza |
|---|---|
| „Ten skin już jest w repo — link skopiowany” | Ten obrazek ktoś już dodał. Dostajesz jego istniejący link i nic nie jest dodawane drugi raz. |
| „Zamieniono na PNG” | Strona podała obrazek w innym formacie. Program go poprawił, więc wszystko jest w porządku. |
| „To nie wygląda na skin — wysłać mimo to? [t/N]” | Obrazek ma nietypowe wymiary. Wpisz `t`, jeśli to celowe (np. tekstura innego modelu). W innym przypadku naciśnij Enter. |
| „Ten link nie prowadzi do obrazka” | Skopiowany został adres strony, a nie obrazka. Kliknij sam obrazek prawym przyciskiem i wybierz **Kopiuj adres obrazu**. |
| „Brak klucza — działa tylko podgląd” | W pliku `.env` nie ma klucza (rozdział 3). |

---

## 6. Wklejanie linku w CustomNPC

1. W grze weź **NPC Wand** i kliknij NPC prawym przyciskiem myszy.
2. Przejdź do zakładki wyglądu (**Display**).
3. Przy skinie przełącz rodzaj na **URL**, klikając przycisk obok pola skina, aż pokaże się URL.
   - Jeśli mod ma osobne opcje **Url** i **Url 64x64**, dla skinów 64×64 wybierz **Url 64x64**. Wymiary skina program pokazuje przy każdym wysłaniu i w galerii.
4. Kliknij w pole i wklej link: **Ctrl+V**.
5. Zamknij okno. Skin może pojawić się po kilku sekundach.

Nazwy przycisków mogą się nieco różnić w zależności od wersji moda.

---

## 7. Zamiana starych linków w plikach NPC

Ta funkcja przegląda pliki NPC zapisanych w **Mob Clonerze** CustomNPC. Wszystkie stare linki do skinów (imgur, imgbb i inne) zamienia na linki z GitHuba.

> Najlepiej robić to przy **wyłączonym serwerze**, żeby gra nie nadpisała zmienionych plików.

1. Uruchom **`start.bat`**.
2. Wpisz `:migruj` i naciśnij Enter.
   - Jeśli w `.env` nie ustawiono `NPC_FOLDER`, program zapyta o folder. Przeciągnij do okna folder `clones` (np. `…\world\customnpcs\clones`) i naciśnij Enter.
3. Program najpierw **tylko sprawdza** pliki i pokazuje podsumowanie, np.:
   ```
   Przeszukano 97 plików — znaleziono 120 różnych linków do skinów:
     96 do przeniesienia · 8 już z GitHuba (pomijam) · 16 nie działa (te pliki zostaną bez zmian)
   Zrobić kopię folderu i zamienić linki? [t/N]
   ```
4. Wpisz `t` i naciśnij Enter. Program:
   - robi **kopię całego folderu** (obok, z datą w nazwie);
   - przenosi skiny na GitHuba;
   - zamienia linki w plikach.

   Przy wielu skinach trwa to kilka minut, bo GitHub ogranicza tempo.
5. Na końcu zobaczysz podsumowanie i nazwę raportu (plik w `data\migracje`). Raport możesz otworzyć w Excelu: każdy wiersz to plik NPC, stary link, nowy link i wynik.

Jeśli coś pójdzie nie tak, przywróć pliki z kopii folderu. Migrację można bezpiecznie powtórzyć, bo linki już przeniesione są pomijane.

---

## 8. Pomocnik w przeglądarce: galeria

Uruchom **`galeria.bat`** albo wpisz `:g` w konsoli. Przeglądarka otworzy stronę pod adresem `http://localhost:8765`. Możesz dodać ją do zakładek.

W galerii możesz:

- **szukać** skinów po nazwie (klawisz `/` przenosi kursor do wyszukiwarki) i **filtrować** je po folderze;
- najechać myszą na skin i kliknąć **Kopiuj link**;
- kliknąć skin, żeby zobaczyć go **w 3D** (rozdział 9);
- **wkleić link** (**Ctrl+V**) w dowolnym miejscu strony albo **przeciągnąć plik PNG** na stronę, żeby dodać nowy skin (rozdział 10).

Przy każdym skinie widać jego wymiary (**64×64**, **64×32** albo **HD**).

---

## 9. Podgląd 3D

Po kliknięciu skina w galerii zobaczysz postać w 3D.

| Co zrobić | Jak |
|---|---|
| Obrócić postać | przeciągnij myszą |
| Przybliżyć lub oddalić | kółko myszy |
| Włączyć ruch | przycisk animacji: stoi, idzie, biegnie |
| Ukryć warstwę zewnętrzną (kaptur, kurtkę) | przełącznik **Warstwa zewnętrzna** |
| Zmienić grubość rąk | **Klasyczny** (szersze ręce, jak Steve) albo **Smukły** (węższe o 1 piksel, jak Alex) |

Pod podglądem są przyciski:

- **Kopiuj link**;
- **Kopiuj link stały**: dłuższy link, który działa nawet wtedy, gdy ktoś usunie plik;
- **Pobierz PNG**;
- **Klonuj i edytuj**;
- **Otwórz na GitHubie**.

---

## 10. Dodawanie skinów na stronie

1. Kliknij **Dodaj skin**. Możesz też po prostu wkleić link (**Ctrl+V**) albo przeciągnąć plik PNG na stronę.
2. Sprawdź podgląd 3D.
3. Wpisz nazwę i wybierz folder (domyślnie ten z `.env`).
4. Kliknij **Wyślij**. Po około 2 sekundach zobaczysz nowy link z przyciskiem **Kopiuj link**.

---

## 11. Klonowanie i edycja skina

Edytor nie zmienia oryginału. Tworzy **kopię**, którą zapisujesz jako **nowy** skin z nowym linkiem.

1. Otwórz skin w galerii i kliknij **Klonuj i edytuj**.
2. Po lewej stronie jest tekstura do malowania, po prawej podgląd 3D, który zmienia się na bieżąco.
3. Jeśli chcesz malować tylko w jednym miejscu, wybierz **część ciała** (głowa, tułów, ręce, nogi), **stronę** (przód, tył, boki, góra, dół) i **warstwę** (wewnętrzna albo zewnętrzna). Program nie pozwoli wtedy zamalować niczego obok.
4. Narzędzia (w nawiasie skrót klawiszowy):

   | Narzędzie | Do czego służy |
   |---|---|
   | ✏️ Ołówek (B) | maluje pojedyncze piksele |
   | 🧽 Gumka (E) | usuwa piksele, tylko na warstwie zewnętrznej |
   | 🪣 Wiadro (G) | wypełnia kolorem obszar o tym samym kolorze |
   | 💧 Pipeta (I albo Alt+klik) | pobiera kolor ze skina |
   | 🪞 Lustro (M) | to, co malujesz po jednej stronie, pojawia się też po drugiej |
   | ↩️ Cofnij (Ctrl+Z) / ↪️ Ponów (Ctrl+Y) | cofa albo powtarza ostatnie zmiany |

   Kółko myszy przybliża teksturę. Spacja z przeciąganiem myszy ją przesuwa.
5. Gdy skończysz, kliknij **Zapisz jako nowy skin**, wpisz nazwę, wybierz folder i kliknij **Wyślij**. Po około 2 sekundach dostaniesz nowy link.

Praca zapisuje się sama w przeglądarce. Jeśli przypadkiem zamkniesz kartę, po powrocie do edytora szkic będzie na miejscu.

---

## 12. Nic nie znika

Skinów **nie da się usunąć ani podmienić** przez program, nawet jeśli masz klucz.

**Dlaczego?** Link do skina może być wklejony w dziesiątkach NPC. Gdyby ktoś usunął albo podmienił plik, wszystkie te NPC zmieniłyby wygląd albo zostały bez skina.

**Co pilnuje tej zasady?**

- Program po prostu nie ma funkcji usuwania, a GitHub odrzuca każdą próbę nadpisania istniejącego skina.
- Gdyby ktoś mimo to usunął plik innym sposobem, GitHub **sam go przywróci** w około minutę i zapisze, kto to zrobił.
- Historii zmian nie da się wymazać, więc każdy skin, który kiedykolwiek trafił na GitHuba, zostaje tam na zawsze.

**Co zrobić, gdy dodasz skin z błędem?**

- Popraw go w edytorze (rozdział 11) i zapisz jako nowy. Stary skin zostanie, ale nie musisz go nigdzie używać.
- Pomyłkę możesz **ukryć**: zniknie z galerii, ale jej link nadal będzie działał.

---

## 13. Kopia zapasowa i sprawdzanie

- **`:sprawdz`** (albo **Narzędzia → Sprawdź** na stronie): program porównuje skiny w repozytorium z tymi, które już kiedyś widział, i sprawdza, czy ochrona przed usuwaniem jest włączona. Jeśli wszystko jest w porządku, zobaczysz **✓ Wszystko na miejscu**.
- **`:kopia`** (albo **Narzędzia → Kopia zapasowa**): program pobiera wszystkie skiny do jednego pliku ZIP w folderze `data\backup`. Warto zrobić to raz na jakiś czas.

---

## 14. Aktualizacja programu

1. Pobierz nowy plik `Norundria_Skins.zip` (rozdział 2) i rozpakuj go do **nowego** folderu.
2. Ze starego folderu skopiuj do nowego plik **`.env`**, a jeśli chcesz zachować historię, raporty i kopie, także folder **`data`**.
3. Uruchom `start.bat` z nowego folderu. Stary folder możesz potem usunąć.

---

## 15. Rozwiązywanie problemów

| Problem | Co zrobić |
|---|---|
| Czarne okno od razu się zamyka | Sprawdź połączenie z internetem i uruchom `start.bat` jeszcze raz. Jeśli to nie pomoże: otwórz folder programu, kliknij pasek adresu u góry okna, wpisz `cmd` i naciśnij Enter, a w nowym oknie wpisz `start.bat` i naciśnij Enter. Okno już się nie zamknie, a komunikat błędu możesz pokazać administratorowi (zasłoń klucz!). |
| „Klucz jest nieprawidłowy albo wygasł” | Poproś administratora o nowy klucz i wpisz go w `.env` (rozdział 3). |
| „Klucz wygasa za … dni” | Poproś administratora o nowy klucz, zanim stary przestanie działać. |
| Wysyłanie trwa długo albo kończy się błędem połączenia | Sprawdź internet i spróbuj ponownie. Jeśli GitHub ma akurat problemy, poczekaj kilka minut. |
| Skin nie pojawia się w grze | Wklej link do przeglądarki. Jeśli widać obrazek, link jest dobry: sprawdź w grze tryb skina (**Url** albo **Url 64x64**, rozdział 6) i to, czy na końcu linku nie ma spacji. |
| Strona się nie otwiera | Upewnij się, że czarne okno programu jest otwarte, i wpisz w nim `:g`. Możesz też wpisać w przeglądarce adres `http://localhost:8765`. |
| „Port 8765 jest zajęty” | Program jest pewnie już otwarty w innym oknie. Użyj tamtego okna albo zmień `WEB_PORT` w `.env`, np. na `8766`. |
| Migracja: „nie działa” przy wielu linkach | Te linki są martwe (np. obrazek usunięty z imgur). Pliki tych NPC zostały bez zmian. Wyślij skiny ręcznie (rozdział 5) i wklej nowe linki w grze. |
| Migracja zmieniła coś nie tak | Zamknij program i przywróć folder z kopii, którą program zrobił przed zmianami (folder z datą w nazwie). |
| Program prosi o klucz, a chcę tylko oglądać | Zostaw `GITHUB_TOKEN=` puste. Galeria, podgląd 3D i kopiowanie linków będą działać. |

---

## 16. Słowniczek

| Słowo | Znaczenie |
|---|---|
| **GitHub** | serwis internetowy, w którym przechowywane są skiny |
| **Repozytorium (repo)** | „folder” na GitHubie, w którym leżą wszystkie skiny |
| **Klucz dostępu (token)** | coś jak hasło dla programu. Pozwala dodawać skiny. Każda osoba ma własny |
| **Link raw** | bezpośredni link do pliku z obrazkiem. Taki link wkleja się w grze |
| **Link stały** | dłuższy link przypięty do konkretnej wersji repozytorium. Działa zawsze, nawet gdyby ktoś usunął plik |
| **Strażnik** | automat na GitHubie, który przywraca usunięte skiny |
| **Mob Cloner** | narzędzie CustomNPC do zapisywania NPC jako „klonów” w plikach |
| **Warstwa zewnętrzna** | druga warstwa skina: kaptur, kurtka, rękawy, nogawki |
| **Model klasyczny / smukły** | szerokość rąk postaci: 4 piksele (Steve) albo 3 piksele (Alex) |

---

## 17. Dla administratora: jak przygotować klucz dostępu

Ten rozdział jest dla właściciela repozytorium. Każda osoba, która ma dodawać skiny, dostaje **własny** klucz. Dzięki temu możesz odebrać dostęp jednej osobie, nie ruszając pozostałych.

1. Zaloguj się na GitHub jako właściciel repozytorium `Norundria_skins`.
2. Kliknij swój awatar w prawym górnym rogu i wybierz **Settings**.
3. Na samym dole menu po lewej kliknij **Developer settings**, potem **Personal access tokens**, potem **Fine-grained tokens**, a na końcu **Generate new token**.
4. Wypełnij formularz:
   - **Token name:** np. `Norundria Skins: Kasia`;
   - **Expiration:** np. za rok. Zapisz sobie przypomnienie;
   - **Repository access:** **Only select repositories**, a potem `Norundria_skins`;
   - **Permissions**, sekcja **Repository permissions**:
     - **Contents:** Read and write;
     - **Metadata:** Read-only (ustawi się samo);
     - **nic więcej**. Zwłaszcza bez *Workflows*, *Actions* i *Administration*: dzięki temu osoba z kluczem nie wyłączy strażnika ani ochrony repozytorium.
5. Kliknij **Generate token** i skopiuj klucz (zaczyna się od `github_pat_`). GitHub pokaże go tylko raz.
6. Przekaż klucz tej osobie prywatnie, nie na publicznym kanale.

**Odebranie dostępu:** wróć do **Fine-grained tokens**, wybierz klucz i kliknij **Delete**.
