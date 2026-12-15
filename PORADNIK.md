# Norundria Skins: poradnik

Z tego poradnika dowiesz się, jak uruchomić program **Norundria Skins** i jak z niego korzystać. Nie musisz umieć programować.

**Do czego służy program?**

- **Konsola:** wklejasz link do skina z dowolnej strony, a po około 2 sekundach masz w schowku **trwały link z GitHuba**, który wklejasz NPC w CustomNPC. Taki link nie wygasa i zawsze pokazuje ten sam obrazek. Konsola potrafi też hurtowo zamienić stare linki w plikach NPC.
- **Skrót klawiszowy:** kopiujesz adres obrazka w przeglądarce, naciskasz **Ctrl+Alt+V** i po 2 sekundach link z GitHuba jest w schowku. Bez przełączania okien, także gdy program działa w tle (sama ikonka przy zegarze).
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
5. **Pierwsze uruchomienie.** Jeśli program napisze, że musi pobrać program `uv`, wpisz `T` i naciśnij **Enter**. Potem poczekaj od 1 do 3 minut i nie zamykaj czarnego okna: program pobiera potrzebne składniki. Dzieje się tak tylko za pierwszym razem.
6. **Trzy pytania.** Program zapyta w czarnym oknie:
   1. o **klucz** od administratora. Wklej go (**Ctrl+V** albo prawy przycisk myszy) i naciśnij **Enter**. Program od razu sprawdzi, czy klucz działa. Jeśli nie masz klucza, naciśnij sam **Enter**: będziesz mógł oglądać skiny i kopiować linki;
   2. o **nick**, który będzie widoczny publicznie przy Twoich skinach. W galerii skiny są pogrupowane po nickach, więc Twoje skiny będą miały własną grupę. Jeśli wpisano klucz, nick jest obowiązkowy: bez niego nie da się dodawać skinów. Bez klucza program o nick nie pyta;
   3. czy utworzyć **skróty na pulpicie**. Naciśnij **Enter** (tak). Na pulpicie pojawią się „Norundria Skins”, „Norundria Galeria” i „Norundria w tle”.

Gotowe. Od teraz uruchamiasz program skrótem z pulpitu.

---

## 3. Ustawienia (plik `.env`)

**Klucz** wpiszesz albo zmienisz w każdej chwili: wpisz w czarnym oknie `:klucz`, naciśnij Enter i wklej klucz. Program sprawdzi go i od razu zacznie go używać.

**Nick** zmienisz poleceniem `:nick` (albo od razu `:nick Kasia`). Nowy nick działa od razu, także na stronie i przy skrócie klawiszowym. Skiny dodane wcześniej zostają pod starym nickiem, bo plików w repozytorium nie da się zmienić (rozdział 12). Jeśli masz klucz, a nicku jeszcze nie, program zapyta o niego przy uruchomieniu.

Pozostałe ustawienia są w pliku `.env` w folderze programu. Otworzysz go poleceniem `:ustawienia`. Każda linia wygląda tak: `NAZWA=wartość`. Linie zaczynające się od `#` to opisy, program je pomija.

| Ustawienie | Co wpisać |
|---|---|
| `SKIN_FOLDER=` | folder na Twoje skiny, np. `npc`, `npc/miasto` albo `gracze`. Tylko małe litery, cyfry, `-` i `_`. |
| `UPLOADER_NAME=` | Twój nick (do 40 znaków). Zapisuje się przy każdym dodanym skinie i jest widoczny publicznie. Bez niego nie da się dodawać skinów. Wygodniej wpisać go poleceniem `:nick`. |
| `NPC_FOLDER=` | (opcjonalnie) folder z plikami NPC do zamiany starych linków (rozdział 7). |
| `HOTKEY=` | skrót klawiszowy, domyślnie `ctrl+alt+v`. Np. `ctrl+shift+f9`. Wpisz `brak`, żeby go wyłączyć (rozdział 5). |
| `GITHUB_TOKEN=` | klucz. Wygodniej wpisać go poleceniem `:klucz`. |

Po zmianach zapisz plik (**Ctrl+S**), zamknij Notatnik i uruchom program ponownie.

Jeśli masz stary plik `.env` z linią `API_KEY=…` (klucz imgbb), możesz ją usunąć, bo program już z niej nie korzysta.

> ⚠️ **Klucz traktuj jak hasło.** Nie wysyłaj go nikomu, nie wklejaj na Discordzie i nie pokazuj na zrzutach ekranu. Nie przekazuj też innym folderu programu, bo zawiera Twój klucz. Niech każdy pobierze własną paczkę i dostanie własny klucz.
> Jeśli Twój klucz wyciekł, powiedz o tym administratorowi. Unieważni go i da Ci nowy. Nawet z Twoim kluczem nikt nie usunie skinów przez program.

---

## 4. Jak uruchamiać program

Na pulpicie są trzy skróty (te same pliki znajdziesz w folderze programu):

| Skrót | Plik w folderze | Kiedy go użyć |
|---|---|---|
| **Norundria Skins** | `start.bat` | chcesz zamieniać linki: otwiera się konsola (czarne okno) |
| **Norundria Galeria** | `galeria.bat` | chcesz przeglądać skiny: otwiera się konsola, a do tego strona w przeglądarce |
| **Norundria w tle** | `w_tle.bat` | chcesz tylko wysyłać skiny skrótem klawiszowym: bez czarnego okna, zostaje ikonka przy zegarze |

Jeśli skróty zniknęły z pulpitu, wpisz w czarnym oknie `:skroty`.

Działają razem. Jeśli konsola jest już otwarta, możesz w niej wpisać `:g` i nacisnąć Enter, żeby otworzyć stronę. Kliknięcie `galeria.bat`, gdy program już działa, też po prostu otworzy stronę.

> Strona działa tylko wtedy, gdy program działa: czarne okno jest otwarte albo przy zegarze jest ikonka programu w tle. Zamknięcie okna wyłącza też stronę.

---

## 5. Zamiana linku na link z GitHuba

1. Uruchom **`start.bat`**. Zobaczysz napis `Link do zamiany:`.
2. Skopiuj link do obrazka ze skinem. Najlepiej kliknąć obrazek prawym przyciskiem myszy i wybrać **Kopiuj adres obrazu**.
3. Kliknij w czarne okno i wklej link: **Ctrl+V** albo prawy przycisk myszy. Naciśnij **Enter**.
   - Po spacji możesz od razu dopisać nazwę skina, np.: `https://i.imgur.com/abc123.png Kowal Józek`
   - Zamiast linku możesz przeciągnąć plik PNG z pulpitu do okna i nacisnąć **Enter**.
   - Link do strony z obrazkiem (np. `https://imgur.com/abc123`) też zadziała: program sam znajdzie na niej obrazek.
4. Po około 2 sekundach zobaczysz (zielone `√` znaczy sukces, czerwone `×` błąd):
   ```
   √ Wysłano w 1,8 s · „Kowal Józek”, folder npc · 64×64, model klasyczny
   Link skopiowany do schowka:
   https://raw.githubusercontent.com/mikoslaf/Norundria_skins/main/skins/npc/kowal-jozek--a3f9c1e07b42.png
   ```
5. Link jest już w schowku. Wklej go w grze (rozdział 6).

Możesz od razu wkleić kolejny link. Aby zakończyć, wpisz `:koniec` albo zamknij okno.

### Najszybciej: skrót klawiszowy Ctrl+Alt+V

Nie musisz przełączać się do czarnego okna. Gdy program działa, przy zegarze na pasku zadań jest jego ikonka: głowa w zielonym kapturze (czasem schowana pod strzałką **^**).

1. W przeglądarce albo na Discordzie kliknij obrazek ze skinem prawym przyciskiem myszy i wybierz **Kopiuj adres obrazu**.
2. Naciśnij **Ctrl+Alt+V**.
3. Po około 2 sekundach usłyszysz dźwięk i zobaczysz powiadomienie „Skin wysłany”. Link z GitHuba jest już w schowku: wklej go w grze (**Ctrl+V**).

Zamiast adresu obrazu możesz skopiować: link do strony z obrazkiem, sam obraz (**Kopiuj obraz**) albo plik PNG zaznaczony w Eksploratorze (**Ctrl+C**). Jeśli czarne okno jest otwarte, wynik pojawi się też w nim.

- Skin trafia do folderu z ustawień (`SKIN_FOLDER`). Gdy działa czarne okno, do folderu ustawionego w nim poleceniem `:folder`.
- Nazwę program bierze z linku albo z nazwy pliku. Jeśli chcesz nadać własną, użyj czarnego okna.
- Program wysyła tylko to, co jest w schowku **w chwili naciśnięcia skrótu**, i tylko obrazek o wymiarach skina. Zwykły tekst, kilka plików naraz i zrzut ekranu zostaną odrzucone z wyjaśnieniem. Obrazek o nietypowych wymiarach wyślesz przez czarne okno albo stronę.
- Program celowo nie pilnuje schowka sam z siebie: wysłanego skina nie da się usunąć, więc nic nie wysyła się bez Twojego polecenia.
- Powiadomienie może być podpisane „Python”: to ten program. Kliknięcie powiadomienia otwiera skin w galerii.

### Praca w tle (bez czarnego okna)

Skrót **Norundria w tle** (plik `w_tle.bat`) uruchamia program bez czarnego okna. Zostaje tylko ikonka przy zegarze, a skrót klawiszowy i strona w przeglądarce działają. Kliknij ikonkę, żeby otworzyć menu:

| Pozycja | Co robi |
|---|---|
| **Wyślij skin ze schowka** | to samo co skrót klawiszowy |
| **Skopiuj ostatni link** | ponownie kopiuje link ostatnio wysłanego skina |
| **Otwórz galerię** | otwiera pomocnika w przeglądarce |
| **Uruchamiaj w tle razem z Windows** | po zaznaczeniu program sam uruchamia się w tle po włączeniu komputera. Kliknij jeszcze raz, żeby to wyłączyć |
| **Zakończ** | wyłącza program w tle |

Ikonka pojawia się także przy zwykłym czarnym oknie. Wtedy program kończysz jak zwykle, zamykając okno (w menu nie ma pozycji **Zakończ**).

Klucz i nick wpisujesz w czarnym oknie poleceniami `:klucz` i `:nick` (rozdział 3), także gdy program działa w tle: program w tle sam ich użyje przy następnym naciśnięciu skrótu.

Ikonka i skrót należą zawsze do jednego uruchomienia programu. Jeśli program działa w tle, a otworzysz czarne okno, skrót dalej obsługuje program w tle (skiny trafiają wtedy do folderu z ustawień, nie z `:folder`), a okno o tym napisze.

Wolisz inny skrót? Wpisz go w ustawieniach, np. `HOTKEY=ctrl+shift+f9` (rozdział 3). Program nie przyjmie skrótów typu **Ctrl+Alt+A**, **Ctrl+Alt+S** czy **Ctrl+Alt+L**, bo na polskiej klawiaturze to te same klawisze co prawy Alt, którym piszesz „ą”, „ś” czy „ł”.

**Przydatne polecenia** (wpisz w oknie i naciśnij Enter):

| Polecenie | Co robi |
|---|---|
| `:folder gracze` | zapisuje kolejne skiny w folderze `gracze`, do zamknięcia programu |
| `:g` | otwiera pomocnika w przeglądarce |
| `:historia` | pokazuje ostatnio wysłane skiny i ich linki |
| `:klucz` | wpisuje albo zmienia klucz dostępu (rozdział 3) |
| `:nick` | wpisuje albo zmienia Twój nick, który zapisuje się przy skinach (rozdział 3) |
| `:skroty` | tworzy na pulpicie skróty do programu (także „Norundria w tle”) |
| `:migruj` | zamienia stare linki w plikach NPC albo w całym świecie (rozdział 7) |
| `:sprawdz` | sprawdza, czy wszystkie skiny są na miejscu (rozdział 13) |
| `:kopia` | robi kopię zapasową wszystkich skinów (rozdział 13) |
| `:ustawienia` | otwiera plik ustawień |
| `:pomoc` | pokazuje listę poleceń |
| `:koniec` | kończy pracę |

**Komunikaty, które możesz zobaczyć:**

| Komunikat | Co oznacza |
|---|---|
| „Ten skin już jest w repo” | Ten obrazek ktoś już dodał. Dostajesz jego istniejący link i nic nie jest dodawane drugi raz. |
| „Źródło to WEBP, zamieniono na PNG” | Strona podała obrazek w innym formacie. Program go poprawił, więc wszystko jest w porządku. |
| „Źródło to JPEG (kompresja stratna)…” | Obrazek został wysłany, ale JPEG psuje ostrość pikseli. Jeśli masz oryginał PNG, użyj go. |
| „To nie wygląda na skin Minecrafta… Wysłać mimo to? [t/N]” | Obrazek ma nietypowe wymiary. Wpisz `t`, jeśli to celowe (np. tekstura innego modelu). W innym przypadku naciśnij Enter. |
| „…CustomNPC na serwerze nie pobierze skina większego niż 2 MB” | Plik jest za duży, więc NPC zostałby w grze bez skina. Program niczego nie wysłał. Zdarza się to tylko przy największych skinach HD (1024 px szerokości) pełnych drobnych szczegółów albo szumu. W edytorze wybierz mniejszą **Rozdzielczość** (rozdział 11) albo uprość obrazek. |
| „Ten link nie prowadzi do obrazka” | Skopiowany został adres strony, na której program nie znalazł obrazka. Kliknij sam obrazek prawym przyciskiem i wybierz **Kopiuj adres obrazu**. |
| „Link prowadził do strony, użyto obrazka z niej” | Wszystko w porządku: program sam wziął obrazek ze strony. |
| „…to nie jest plik skina (pewnie podgląd postaci)” | Strona pokazuje tylko obrazek postaci, a nie plik skina. Poszukaj na niej przycisku pobierania skina i skopiuj jego adres. |
| „Brak klucza… działa tylko podgląd” | Nie wpisano klucza. Wpisz `:klucz` (rozdział 3). |
| „Bez nicku nie można dodawać skinów” | Nie wpisano nicku. Wpisz `:nick` (rozdział 3). Skiny, które już są w repo, i ich linki działają także bez nicku. |
| „Jest nowa wersja programu” | Możesz zaktualizować program (rozdział 14). |
| „Z repo zniknęły lub zmieniły się skiny” | Wpisz `:sprawdz` (rozdział 13) i powiadom administratora. |

---

## 6. Wklejanie linku w CustomNPC

1. W grze weź **NPC Wand** i kliknij NPC prawym przyciskiem myszy.
2. Przejdź do zakładki wyglądu (**Display**).
3. Przy skinie przełącz rodzaj na **URL**, klikając przycisk obok pola skina, aż pokaże się URL.
   - Jeśli mod ma osobne opcje **Url** i **Url 64x64**, dla skinów 64×64 wybierz **Url 64x64**. Wymiary skina program pokazuje przy każdym wysłaniu i w galerii.
4. Kliknij w pole i wklej link: **Ctrl+V**.
5. Zamknij okno. Skin może pojawić się po kilku sekundach.

Skiny **HD** (np. 128×128 albo 256×256) wklejasz tak samo. CustomNPC sam rozpozna ich rozdzielczość, a w grze postać ma ten sam rozmiar co ze zwykłym skinem, tylko drobniejsze szczegóły.

Nazwy przycisków mogą się nieco różnić w zależności od wersji moda.

---

## 7. Zamiana starych linków w plikach NPC

Ta funkcja zamienia wszystkie stare linki do skinów (imgur, imgbb i inne) na linki z GitHuba. Działa w dwóch miejscach:

- w plikach NPC zapisanych w **Mob Clonerze** CustomNPC (opis poniżej);
- w **świecie**, czyli u NPC, które już stoją w grze (opis dalej: „NPC postawione w świecie”).

> Najlepiej robić to przy **wyłączonym serwerze**, żeby gra nie nadpisała zmienionych plików.

1. Uruchom **`start.bat`**.
2. Wpisz `:migruj` i naciśnij Enter.
   - Jeśli w `.env` nie ustawiono `NPC_FOLDER`, program zapyta o folder. Przeciągnij do okna folder `clones` (np. `…\world\customnpcs\clones`) i naciśnij Enter.
3. Program najpierw **tylko sprawdza** pliki i pokazuje podsumowanie, np.:
   ```
   Przeszukano plików: 97. Różnych linków do skinów: 120
     do przeniesienia: 96 · już z GitHuba: 8 (pomijam) · nie działa: 16 (te pliki zostaną bez zmian)
   Zrobić kopię folderu i zamienić linki? [t/N]
   ```
   Jeśli któreś obrazki mają nietypowe wymiary, program zapyta, czy przenieść także je.
4. Wpisz `t` i naciśnij Enter. Program:
   - robi **kopię całego folderu** (obok, z datą w nazwie);
   - przenosi skiny na GitHuba;
   - zamienia linki w plikach.

   Przy wielu skinach trwa to kilka minut, bo GitHub ogranicza tempo.
5. Na końcu zobaczysz podsumowanie i nazwę raportu (plik w `data\migracje`). Raport możesz otworzyć w Excelu: każdy wiersz to plik NPC, stary link, nowy link i wynik.

Jeśli coś pójdzie nie tak, przywróć pliki z kopii folderu. Migrację można bezpiecznie powtórzyć, bo linki już przeniesione są pomijane.

### NPC postawione w świecie

NPC, które już stoją w świecie, są zapisane w plikach świata, a nie w Mob Clonerze. Program zmienia je podobnie:

1. **Wyłącz serwer** albo, w grze jednoosobowej, wyjdź ze świata do menu. Jeśli świat jest otwarty, program to wykryje i niczego nie zmieni. Póki program pracuje, gra nie otworzy tego świata.
2. Wpisz `:migruj` i przeciągnij do okna **folder świata**, czyli ten, w którym jest plik `level.dat`, np.:
   - na serwerze: `…\serwer\world`;
   - w grze jednoosobowej: `%APPDATA%\.minecraft\saves\<nazwa świata>`.

   Możesz też od razu wpisać ścieżkę: `:migruj "C:\…\saves\Test"`.
3. Program przegląda cały świat (duży świat nawet kilka minut) i pokazuje podsumowanie, np.:
   ```
   Przeszukano plików świata: 58. NPC z linkiem do skina: 7. Różnych linków: 6
     do przeniesienia: 1 · już z GitHuba: 5 (pomijam) · nie działa: 0 (te NPC zostaną bez zmian)
   Zrobić kopię zmienianych plików świata i zamienić linki? [t/N]
   ```
4. Wpisz `t` i naciśnij Enter. Program:
   - robi **kopię plików, które zmieni** (folder obok świata, z datą w nazwie, np. `Test_kopia_2026-12-15_0010`);
   - przenosi skiny na GitHuba;
   - zamienia linki. W plikach świata zmienia się tylko link do skina, a reszta zostaje dokładnie taka sama.
5. W raporcie (`data\migracje`) każdy wiersz to jeden NPC: plik, imię i pozycja (x y z), stary link, nowy link i wynik.

Skiny przeniesione ze świata mają w galerii osobną grupę z dopiskiem „ze świata”, np. **Kasia (ze świata)**, więc nie mieszają się ze skinami dodanymi ręcznie. Skiny z Mob Clonera trafiają do zwykłej grupy z Twoim nickiem.

Program znajduje NPC w całym świecie: postawione, w spawnerach, w przedmiotach w ekwipunku graczy i w plikach CustomNPC w folderze świata (np. `customnpcs\linkednpcs`, a także `customnpcs\clones`, jeśli klony są w świecie). Klony zapisane poza folderem świata (np. `%APPDATA%\.minecraft\customnpcs\clones` w grze jednoosobowej) zmień osobno, tak jak opisano wyżej.

> **Serwer na hostingu:** zatrzymaj serwer, pobierz folder świata (np. przez FTP), uruchom `:migruj` na pobranym folderze, a potem wgraj zmienione pliki z powrotem. Zmienione pliki to dokładnie te, które są w kopii.

**Cofnięcie zmian:** kopia zawiera tylko zmienione pliki, w tych samych podfolderach co w świecie. Przy wyłączonym serwerze skopiuj zawartość kopii do folderu świata i zgódź się na zastąpienie plików.

---

## 8. Pomocnik w przeglądarce: galeria

Uruchom **`galeria.bat`** albo wpisz `:g` w konsoli. Przeglądarka otworzy stronę pod adresem `http://localhost:8765`. Możesz dodać ją do zakładek.

W galerii możesz:

- **szukać** skinów po nazwie albo nicku (klawisz `/` przenosi kursor do wyszukiwarki);
- przeglądać skiny **jednej osoby**: kliknij jej nick w wierszu **Osoba** albo pod dowolnym skinem. Liczba przy nicku mówi, ile skinów dodała ta osoba. **wszyscy** pokazuje znowu wszystkie skiny;
- **filtrować** skiny po folderze (wiersz **Folder**);
- kliknąć **Kopiuj link** pod wybranym skinem (przycisk na chwilę zmieni się na „Skopiowano ✓”);
- posortować skiny od najnowszych albo po nazwie;
- kliknąć skin, żeby zobaczyć go **w 3D** (rozdział 9);
- **wkleić link** (**Ctrl+V**) w dowolnym miejscu strony albo **przeciągnąć plik PNG** na stronę, żeby dodać nowy skin (rozdział 10).

Przy każdym skinie widać jego wymiary (**64×64**, **64×32** albo **HD**) i nick osoby, która go dodała.

Grupy w wierszu **Osoba**:

- każda osoba ma grupę ze swoim nickiem. Wielkość liter nie ma znaczenia: „Kasia” i „kasia” to ta sama grupa;
- skiny przeniesione ze świata (rozdział 7) mają osobną grupę, np. **Kasia (ze świata)**;
- skiny dodane, zanim nick był obowiązkowy, należą do właściciela repozytorium (**mikoslaf**).

Wybrana osoba jest w adresie strony, np. `http://localhost:8765/#/?osoba=Kasia`. Taki adres możesz zapisać w zakładkach.

Jeśli w edytorze został niezapisany szkic (rozdział 11), nad skinami zobaczysz ramkę **Niedokończone szkice z edytora**. **Dokończ** otwiera szkic w edytorze, a **Porzuć** usuwa go na dobre.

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
- **Klonuj i edytuj** (albo **Dokończ szkic**, jeśli masz niezapisane zmiany tego skina);
- **Otwórz na GitHubie**;
- **Ukryj w galerii** (rozdział 12).

Obok są dane skina. **Dodane przez** to nick osoby, która go dodała. Kliknij go, żeby zobaczyć w galerii wszystkie skiny tej osoby.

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
3. Jeśli chcesz malować tylko w jednym miejscu, wybierz obok napisu **Maluj tylko** część ciała, ścianę (przód, tył, boki, góra, dół) i warstwę (wewnętrzną albo zewnętrzną). Program nie pozwoli wtedy zamalować niczego obok.
4. Wybierz kolor: kliknij duży kolorowy pasek albo któryś z małych kwadratów (ostatnio używane i kolory tego skina).
5. Narzędzia (w nawiasie skrót klawiszowy):

   | Narzędzie | Do czego służy |
   |---|---|
   | Ołówek (B) | maluje pojedyncze piksele (w HD także grubiej, patrz niżej) |
   | Gumka (E) | usuwa piksele, tylko na warstwie zewnętrznej |
   | Wiadro (G) | wypełnia obszar w jednym kolorze, nie wychodząc poza jedną ścianę |
   | Pipeta (I, albo Alt+klik) | pobiera kolor ze skina |
   | Lustro (M) | to, co malujesz po jednej stronie postaci, pojawia się też po drugiej |
   | Cofnij (Ctrl+Z) / Ponów (Ctrl+Y) | cofa albo powtarza ostatnie zmiany |

   Kółko myszy przybliża teksturę. Spacja z przeciąganiem myszy ją przesuwa. **Dopasuj widok** przywraca całość.
6. Gdy skończysz, wpisz po prawej **nazwę nowego skina**, sprawdź folder i model, a potem kliknij **Zapisz jako nowy skin**. Po około 2 sekundach dostaniesz nowy link.

Dodatkowe przyciski:

- **Konwertuj do 64×64** pojawia się przy skinach w starym formacie 64×32 (w HD np. **Konwertuj do HD 128×128** przy skinie 128×64). Dodaje osobną lewą rękę i nogę oraz drugą warstwę.
- **Zacznij od oryginału** porzuca Twoje zmiany.

### Skiny HD

Skin HD ma więcej pikseli niż zwykły, np. 128×128 zamiast 64×64. W grze postać jest tak samo duża, ale można na niej namalować drobniejsze szczegóły.

- **Zwykły skin na HD:** po prawej w polu **Rozdzielczość** wybierz np. **HD 128×128**. Wygląd się nie zmieni: każdy piksel stanie się kwadratem 2×2 (w 256×256 kwadratem 4×4 i tak dalej), który możesz potem malować dokładniej.
- **HD na mniejszy:** wybierz mniejszą rozdzielczość. Z każdego kwadratu zostanie najczęstszy kolor, więc drobne szczegóły mogą zniknąć. Zmianę cofniesz klawiszami **Ctrl+Z**.
- **Pędzel:** w HD obok wyboru obszaru jest pole **Pędzel**, czyli grubość ołówka i gumki. Zmienisz ją też klawiszami **[** i **]**. Największy pędzel maluje tak, jak jeden piksel zwykłego skina. Grubsze linie siatki pokazują piksele zwykłego skina, gdy przybliżysz widok.
- **Rozmiar pliku:** CustomNPC na serwerze nie pobierze skina, którego plik ma ponad 2 MB, więc program takiego skina nie wyśle. Skin do 512×512 zawsze się w tym mieści, a 1024×1024 zwykle też. Za duże bywają obrazki pełne drobnego szumu, np. przerobione zdjęcia.

### Autozapis: praca nie przepadnie

Każda zmiana zapisuje się sama w ciągu pół sekundy, także w trakcie długiego malowania, i to w dwóch miejscach: w pliku na dysku (folder `data\szkice` w folderze programu) i w przeglądarce. Pod przyciskami widać, kiedy był ostatni zapis, np. „✓ Szkic zapisany na tym komputerze o 14:05:12”.

Dzięki temu praca przetrwa zamknięcie karty albo przeglądarki, zamknięcie programu, a nawet nagłe wyłączenie komputera. Przepadnie najwyżej ostatnia sekunda pracy. Gdy znów otworzysz edytor tego skina, zobaczysz napis „Przywrócono niezapisany szkic z …”. Niedokończone szkice widać też w galerii (rozdział 8), a czarne okno przypomina o nich przy starcie.

- Jeśli zamkniesz kartę zaraz po zmianie, przeglądarka może zapytać, czy na pewno chcesz wyjść. Zmiana i tak się zapisze.
- Napis „Program nie odpowiada, więc szkic jest tylko w przeglądarce” oznacza, że program został zamknięty. Uruchom go ponownie, a po kilku sekundach szkic sam trafi też na dysk. Do zapisania skina program i tak jest potrzebny.
- Każdy skin ma jeden szkic. Gdy znów sklonujesz ten sam skin, edytor wróci do tego szkicu.
- Szkic znika, gdy klikniesz **Zapisz jako nowy skin** albo **Zacznij od oryginału** i gdy porzucisz go w galerii.

---

## 12. Nic nie znika

Skinów **nie da się usunąć ani podmienić** przez program, nawet jeśli masz klucz.

**Dlaczego?** Link do skina może być wklejony w dziesiątkach NPC. Gdyby ktoś usunął albo podmienił plik, wszystkie te NPC zmieniłyby wygląd albo zostały bez skina.

**Co pilnuje tej zasady?**

- Program po prostu nie ma funkcji usuwania, a GitHub odrzuca każdą próbę nadpisania istniejącego skina.
- Gdyby ktoś mimo to usunął albo podmienił plik innym sposobem, strażnik na GitHubie **sam go przywróci** w około minutę i założy zgłoszenie dla administratora.
- Historii zmian nie da się wymazać, więc każdy skin, który kiedykolwiek trafił na GitHuba, zostaje tam na zawsze.

**Co zrobić, gdy dodasz skin z błędem?**

- Popraw go w edytorze (rozdział 11) i zapisz jako nowy. Stary skin zostanie, ale nie musisz go nigdzie używać.
- Pomyłkę możesz **ukryć** przyciskiem **Ukryj w galerii** na stronie skina. Zniknie z galerii, ale jej link nadal będzie działał. Cofnąć ukrycie może tylko administrator.

---

## 13. Kopia zapasowa i sprawdzanie

- **Sprawdzanie:** wpisz `:sprawdz` albo na stronie wejdź w **Narzędzia** i kliknij **Sprawdź repozytorium**. Program porównuje skiny w repozytorium z tymi, które Twój komputer już kiedyś widział, i sprawdza, czy ochrona przed usuwaniem jest włączona. Jeśli wszystko jest w porządku, zobaczysz napis „Nic nie zniknęło”.
- **Gdy czegoś brakuje:** program pokaże listę i zapyta, czy wgrać te pliki z powrotem (na stronie: przycisk **Wgraj je z powrotem**). Do tego potrzebny jest klucz. Zmienionych plików program nie nadpisze: przywróci je strażnik albo administrator.
- **Kopia zapasowa:** wpisz `:kopia` albo kliknij **Narzędzia → Pobierz kopię zapasową**. Wszystkie skiny trafią do jednego pliku ZIP w folderze `data\backup`. Warto zrobić to raz na jakiś czas.

---

## 14. Aktualizacja programu

Gdy wyjdzie nowa wersja, program sam o tym napisze przy starcie (i na stronie, z przyciskiem **Pobierz**).

1. Zamknij czarne okno programu. Jeśli program działa w tle, kliknij ikonkę przy zegarze i wybierz **Zakończ**.
2. Pobierz nowy plik `Norundria_Skins.zip` (rozdział 2).
3. Rozpakuj go **do tego samego folderu** co poprzednio (np. `C:\NorundriaSkins`). Gdy Windows zapyta o pliki o tych samych nazwach, wybierz **Zamień pliki w miejscu docelowym**.
4. Uruchom program jak zwykle.

Twój klucz (plik `.env`), historia, kopie i szkice edytora (folder `data`) nie są w paczce, więc zostaną nietknięte.

---

## 15. Rozwiązywanie problemów

| Problem | Co zrobić |
|---|---|
| Czarne okno od razu się zamyka | Sprawdź połączenie z internetem i uruchom `start.bat` jeszcze raz. Jeśli to nie pomoże: otwórz folder programu, kliknij pasek adresu u góry okna, wpisz `cmd` i naciśnij Enter, a w nowym oknie wpisz `start.bat` i naciśnij Enter. Okno już się nie zamknie, a komunikat błędu możesz pokazać administratorowi (zasłoń klucz!). |
| „Klucz jest nieprawidłowy albo wygasł” | Poproś administratora o nowy klucz i wpisz go poleceniem `:klucz`. |
| „Klucz nie pozwala na zapis” | Klucz nie ma dostępu do repozytorium skinów. Poproś administratora o poprawny klucz (rozdział 17). |
| Okno „zamarło”, a w jego tytule jest słowo **Zaznacz** | Kliknięcie w okno zaczęło zaznaczanie tekstu, co wstrzymuje program. Naciśnij **Esc**. |
| „Klucz wygasa za … dni” | Poproś administratora o nowy klucz, zanim stary przestanie działać. |
| Wysyłanie trwa długo albo kończy się błędem połączenia | Sprawdź internet i spróbuj ponownie. Jeśli GitHub ma akurat problemy, poczekaj kilka minut. |
| Skin nie pojawia się w grze | Wklej link do przeglądarki. Jeśli widać obrazek, link jest dobry: sprawdź w grze tryb skina (**Url** albo **Url 64x64**, rozdział 6) i to, czy na końcu linku nie ma spacji. |
| Strona się nie otwiera | Upewnij się, że program działa (czarne okno albo ikonka przy zegarze), i wpisz w oknie `:g` albo wybierz **Otwórz galerię** w menu ikonki. Możesz też wpisać w przeglądarce adres `http://localhost:8765`. |
| „Skrót Ctrl+Alt+V jest już zajęty przez inny program” | Inny program używa tego skrótu. Wpisz inny w ustawieniach, np. `HOTKEY=ctrl+shift+f9` (rozdział 3), i uruchom program ponownie. |
| Ctrl+Alt+V nic nie robi | Sprawdź, czy przy zegarze jest ikonka programu (także pod strzałką **^**). Jeśli jej nie ma, uruchom „Norundria w tle” albo „Norundria Skins”. |
| Nie widać powiadomień | Windows wycisza je np. podczas gry na pełnym ekranie (**Asystent koncentracji** / **Nie przeszkadzać**). Dźwięk i link w schowku i tak będą. Ostatni link skopiujesz też z menu ikonki. |
| „W schowku jest obrazek bez przezroczystości” | Skopiowano zrzut ekranu albo obraz bez przezroczystości (np. w aplikacji Discord). Wybierz **Kopiuj adres obrazu** albo zapisz plik i skopiuj go w Eksploratorze. |
| „Norundria Skins już działa” | Program działa w tle. Kliknij ikonkę przy zegarze, żeby otworzyć menu. |
| „Port 8765 jest zajęty przez inny program” | Zmień `WEB_PORT` w `.env`, np. na `8766`, i uruchom program ponownie. |
| Edytor: „Program nie odpowiada, więc szkic jest tylko w przeglądarce” | Program został zamknięty, ale praca jest bezpieczna w przeglądarce. Uruchom program ponownie: po kilku sekundach szkic sam trafi też na dysk. |
| Edytor: „Nie udało się zapisać szkicu!” | Szkic nie zapisał się ani na dysku, ani w przeglądarce. Nie zamykaj karty. Uruchom program ponownie i sprawdź, czy na dysku jest wolne miejsce. Program próbuje zapisać szkic co kilka sekund. |
| Ostrzeżenie o zniknięciu skinów | Wpisz `:sprawdz` (rozdział 13) i powiadom administratora. Skiny usunięte celowo przez administratora (rozdział 17) nie są zgłaszane. |
| Migracja: „nie działa” przy wielu linkach | Te linki są martwe (np. obrazek usunięty z imgur). Pliki tych NPC zostały bez zmian. Wyślij skiny ręcznie (rozdział 5) i wklej nowe linki w grze. |
| Migracja: „serwer nie odpowiadał” | Serwer z obrazkami (np. imgbb) chwilowo nie odpowiada, ale linki zwykle są dobre. Te pliki zostały bez zmian. Uruchom `:migruj` jeszcze raz za jakiś czas: przeniesione już linki program pominie i spróbuje przenieść resztę. |
| Migracja zmieniła coś nie tak | Zamknij program i przywróć folder z kopii, którą program zrobił przed zmianami (folder z datą w nazwie). Przy świecie kopia ma tylko zmienione pliki: przy wyłączonym serwerze skopiuj je do folderu świata z zastąpieniem. |
| „Świat jest otwarty w grze albo na serwerze” | Wyjdź ze świata do menu gry albo zatrzymaj serwer i spróbuj ponownie. Jeśli gra jest zamknięta, a komunikat wraca, sprawdź w Menedżerze zadań, czy nie działa jeszcze proces Java. |
| Migracja świata: „Nie udało się odczytać fragmentów świata” | Część pliku świata jest uszkodzona albo zapisana sposobem, którego program nie zna (np. kompresja LZ4 z nowszych wersji gry). Jeśli były tam NPC, zostały bez zmian. Lista jest w raporcie (wynik „nie udało się odczytać”). |
| Migracja: „Nie udało się zmienić plików” | Programowi nie udało się zapisać części plików, np. przez brak uprawnień. Te pliki zostały bez zmian, a powód jest w raporcie. Usuń przyczynę i uruchom `:migruj` jeszcze raz. |
| Program prosi o klucz, a chcę tylko oglądać | Naciśnij sam Enter. Galeria, podgląd 3D i kopiowanie linków będą działać. |
| „Bez nicku nie można dodawać skinów” (także jako żółty pasek na stronie) | Wpisz w czarnym oknie `:nick` i podaj swój nick. Pasek na stronie zniknie, gdy do niej wrócisz. |
| Mam skiny pod złym nickiem | Skinów nie da się zmienić (rozdział 12), więc zostaną w tej grupie. Popraw nick poleceniem `:nick`: nowe skiny trafią już do dobrej grupy. |

---

## 16. Słowniczek

| Słowo | Znaczenie |
|---|---|
| **GitHub** | serwis internetowy, w którym przechowywane są skiny |
| **Repozytorium (repo)** | „folder” na GitHubie, w którym leżą wszystkie skiny |
| **Klucz dostępu (token)** | coś jak hasło dla programu. Pozwala dodawać skiny. Każda osoba ma własny |
| **Nick** | Twoja nazwa w programie. Zapisuje się przy każdym dodanym skinie i jest widoczna publicznie. Galeria grupuje po niej skiny |
| **Link raw** | bezpośredni link do pliku z obrazkiem. Taki link wkleja się w grze |
| **Link stały** | dłuższy link przypięty do konkretnej wersji repozytorium. Działa zawsze, nawet gdyby ktoś usunął plik |
| **Strażnik** | automat na GitHubie, który przywraca usunięte skiny |
| **Ikonka przy zegarze** | mała ikonka programu w prawym dolnym rogu ekranu (obszar powiadomień paska zadań). Czasem jest schowana pod strzałką **^** |
| **Mob Cloner** | narzędzie CustomNPC do zapisywania NPC jako „klonów” w plikach |
| **Warstwa zewnętrzna** | druga warstwa skina: kaptur, kurtka, rękawy, nogawki |
| **Model klasyczny / smukły** | szerokość rąk postaci: 4 piksele (Steve) albo 3 piksele (Alex) |
| **Skin HD** | skin z większą liczbą pikseli niż 64×64, np. 128×128. W grze postać ma ten sam rozmiar, ale drobniejsze szczegóły |
| **Szkic** | niezapisane zmiany z edytora. Program zapisuje je sam na tym komputerze (folder `data\szkice`) |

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

**Celowe usunięcie skina** (np. treść, której nie wolno publikować) albo **cofnięcie ukrycia** w galerii:

1. W repozytorium `Norundria_skins` otwórz plik `.github/workflows/append-only-guard.yml` i kliknij ołówek (**Edit**).
2. Znajdź linię `WYJATKI: ""` i zamień ją na listę ścieżek, każda w osobnej linii, z wcięciem jak w przykładzie nad nią:
   ```
             WYJATKI: |
               skins/npc/kowal--0123456789ab.png
   ```
   Przy cofaniu ukrycia ścieżka wygląda tak: `skins/.hidden/<id skina>.json`.
3. Zapisz zmianę (**Commit changes**), a dopiero potem usuń sam plik. Strażnik go nie przywróci, a programy użytkowników nie zgłoszą jego braku.

Uwaga: plik zostaje w historii repozytorium, a link „stały” do niego nadal działa. Treść, która musi zniknąć całkowicie, wymaga kontaktu z pomocą GitHuba.
