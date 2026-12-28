# Norundria Skins: poradnik

Z tego poradnika dowiesz się, jak uruchomić program **Norundria Skins** i jak z niego korzystać. Nie musisz umieć programować.

**Do czego służy program?**

- **Galeria w przeglądarce (główna część programu):** wszystkie skiny z podglądem 3D. Kopiujesz link jednym kliknięciem, dodajesz nowy skin albo klonujesz istniejący i go zmieniasz. Każdy skin dostaje **trwały link z GitHuba**, który wklejasz NPC w CustomNPC. Taki link nie wygasa i zawsze pokazuje ten sam obrazek. W **Narzędziach** hurtowo zamienisz też stare linki u NPC w świecie i w klonach oraz naprawisz klony, po których NPC znika (rozdział 7).
- **Skrót klawiszowy:** kopiujesz adres obrazka w przeglądarce, naciskasz **Ctrl+Alt+V** i po 2 sekundach link z GitHuba jest w schowku. Bez przełączania okien.
- **Konsola (czarne okno, dla chętnych):** wklejasz link i dostajesz link z GitHuba. Stare linki u NPC zamienia też polecenie `:migruj`.
- **Pisanie na czat:** piszesz kwestie i narrację w przeglądarce, a program podkreśla błędy i dzieli tekst na wiadomości, które mieszczą się na czacie Minecrafta (rozdział 19).
- **Zestawy pancerzy NPC:** wybierasz, co NPC ma na sobie i jakiej jakości, a program liczy punkty pancerza do wklejenia w grze i cenę zestawu. Zapisane zestawy widzą wszyscy (rozdział 20).
- **Raporty z sesji RP (dla osób, które prowadzą sesje):** program czyta logi gry i układa z nich raport do wklejenia na Discordzie (rozdział 18).

> **Najważniejsza zasada: skinów nie da się usunąć ani podmienić.**
> Dzięki temu każdy link, który raz wkleisz do gry, działa na zawsze. Szczegóły znajdziesz w rozdziale [12](#12-nic-nie-znika).

**Spis treści**

1. Czego potrzebujesz
2. Instalacja (tylko raz)
3. Klucz, nick i ustawienia
4. Jak uruchamiać program
5. Zamiana linku na link z GitHuba
6. Wklejanie linku w CustomNPC
7. Pliki NPC: stare linki i znikające klony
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
18. Raporty z sesji RP
19. Pisanie na czat
20. Zestawy pancerzy NPC

---

## 1. Czego potrzebujesz

- Komputera z **Windows 10 lub 11** i dostępu do internetu.
- Około **300 MB** wolnego miejsca. Program sam pobierze potrzebne składniki przy pierwszym uruchomieniu.
- **Klucza dostępu** od administratora. Każda osoba dostaje własny klucz. Bez klucza program się nie otworzy.

Nie musisz instalować Pythona ani zakładać konta na GitHubie.

---

## 2. Instalacja (tylko raz)

1. **Pobierz program.** Wejdź na stronę projektu (adres poda Ci administrator). W sekcji **Releases** kliknij plik **`Norundria_Skins.zip`**.
2. **Rozpakuj go.** Kliknij pobrany plik prawym przyciskiem myszy, wybierz **Wyodrębnij wszystkie…**, jako miejsce wpisz np. `C:\NorundriaSkins` i kliknij **Wyodrębnij**.
   > Nie uruchamiaj programu bezpośrednio z pliku ZIP. Najpierw go rozpakuj.
3. **Uruchom.** W rozpakowanym folderze kliknij dwukrotnie plik **`galeria.bat`**.
4. **Jeśli pojawi się niebieskie okno „System Windows ochronił ten komputer”**, kliknij **Więcej informacji**, a potem **Uruchom mimo to**. Windows pokazuje to ostrzeżenie przy każdym skrypcie pobranym z internetu.
5. **Pierwsze uruchomienie.** Jeśli program napisze, że musi pobrać program `uv`, wpisz `T` i naciśnij **Enter**. Potem poczekaj od 1 do 3 minut i nie zamykaj czarnego okna: program pobiera potrzebne składniki. Dzieje się tak tylko za pierwszym razem. Potem czarne okno zamknie się samo, a program będzie działał w tle (ikonka przy zegarze).
6. **Ekran powitalny.** W przeglądarce otworzy się strona „Witaj w Norundria Skins”:
   1. w polu **Klucz dostępu od administratora** wklej klucz (**Ctrl+V**). Klucz jest zakryty kropkami; przycisk **Pokaż** go odsłania;
   2. w polu **Twój nick** wpisz nick, który będzie widoczny publicznie przy Twoich skinach. W galerii skiny są pogrupowane po nickach, więc Twoje skiny będą miały własną grupę. Nick wpisujesz raz, więc sprawdź, czy jest dobrze napisany;
   3. zostaw zaznaczone **Utwórz na pulpicie skróty**. Na pulpicie pojawią się „Norundria Skins” (galeria) i „Norundria konsola”;
   4. kliknij **Zapisz i otwórz galerię**. Program sprawdzi klucz na GitHubie (potrzebny jest internet) i od razu pokaże galerię.

Gotowe. Od teraz uruchamiasz program skrótem **Norundria Skins** z pulpitu. Klucz i nick są zapamiętane (rozdział 3).

> Wolisz czarne okno? Uruchom za pierwszym razem `start.bat` zamiast `galeria.bat`: konsola zapyta o klucz, nick i skróty.

---

## 3. Klucz, nick i ustawienia

### Gdzie są zapisane klucz i nick

Po pierwszym wpisaniu klucz i nick leżą w pliku `data\konto.bin` w folderze programu. Plik jest **zaszyfrowany Twoim kontem Windows**: odczyta go tylko ten program, na tym komputerze i na Twoim koncie.

Jeśli ktoś dostanie od Ciebie cały folder programu (np. spakowany na Discordzie), u tej osoby plik się nie odczyta. Program sam go wtedy usunie i poprosi o jej własny klucz i nick (komunikat „Zapisany klucz pochodził z innego komputera…”). Twój klucz nie zadziała więc na cudzym komputerze.

### Zmiana klucza

W galerii kliknij **Narzędzia**. Na górze jest ramka **Konto na tym komputerze** z Twoim nickiem i stanem klucza:

| Przycisk | Co robi |
|---|---|
| **Zmień klucz** | wklejasz nowy klucz od administratora; program sprawdzi go na GitHubie, zanim go zapisze |
| **Utwórz skróty na pulpicie** | widać go, gdy któregoś skrótu brakuje (rozdział 4) |
| **Usuń klucz z tego komputera** | usuwa klucz i nick, np. zanim oddasz komputer komuś innemu. Galeria zamknie się do czasu, aż ktoś wpisze klucz ponownie |

W konsoli klucz zmienisz poleceniem `:klucz`. Zmiana w konsoli działa od razu także w galerii, i odwrotnie.

### Pozostałe ustawienia (plik `.env`)

Pozostałe ustawienia są w pliku `.env` w folderze programu. Otworzysz go w Notatniku albo poleceniem `:ustawienia` w konsoli. Każda linia wygląda tak: `NAZWA=wartość`. Linie zaczynające się od `#` to opisy, program je pomija.

| Ustawienie | Co wpisać |
|---|---|
| `SKIN_FOLDER=` | folder na Twoje skiny, np. `npc`, `npc/miasto` albo `gracze`. Tylko małe litery, cyfry, `-` i `_`. |
| `NPC_FOLDER=` | (opcjonalnie) folder z plikami NPC do zamiany starych linków (rozdział 7). |
| `HOTKEY=` | skrót klawiszowy, domyślnie `ctrl+alt+v`. Np. `ctrl+shift+f9`. Wpisz `brak`, żeby go wyłączyć (rozdział 5). |
| `LINK_STYLE=` | rodzaj linków. Domyślnie `commit`: link „stały”, który działa nawet wtedy, gdy ktoś usunie albo podmieni plik. `raw` daje krótszy link, gdyby pole w grze ucinało długi (rozdział 6). |
| `SESSION_REPORTS=` | zakładka **Sesje** z raportami z sesji RP (rozdział 18): `true` ją włącza, `false` wyłącza. Puste: widać ją tylko u właściciela repozytorium ze skinami. |

Po zmianach zapisz plik (**Ctrl+S**), zamknij Notatnik i uruchom program ponownie.

Klucza i nicku **nie ma** w `.env`. Jeśli są tam ze starszej wersji programu (linie `GITHUB_TOKEN=…` i `UPLOADER_NAME=…`), program sam przeniesie je do `data\konto.bin` i wyczyści z `.env`. Nick z `.env` program bierze tylko wtedy, gdy nie ma jeszcze zapisanego nicku. Linię `API_KEY=…` (stary klucz imgbb) możesz usunąć, bo program już z niej nie korzysta.

> ⚠️ **Klucz traktuj jak hasło.** Nie wysyłaj go nikomu, nie wklejaj na Discordzie i nie pokazuj na zrzutach ekranu. Szyfrowanie chroni klucz przed innymi komputerami, ale nie przed kimś, kto korzysta z Twojego konta Windows. Niech każdy pobierze własną paczkę i dostanie własny klucz.
> Jeśli Twój klucz wyciekł, powiedz o tym administratorowi. Unieważni go i da Ci nowy. Nawet z Twoim kluczem nikt nie usunie skinów przez program.

---

## 4. Jak uruchamiać program

Na pulpicie są dwa skróty (te same pliki znajdziesz w folderze programu):

| Skrót | Plik w folderze | Kiedy go użyć |
|---|---|---|
| **Norundria Skins** | `galeria.bat` | zwykle: otwiera galerię w przeglądarce, a program działa w tle (ikonka przy zegarze), bez czarnego okna |
| **Norundria konsola** | `start.bat` | gdy chcesz pracować w czarnym oknie, np. zamieniać stare linki w plikach NPC (rozdział 7) |

Jest jeszcze plik `w_tle.bat`: uruchamia sam program w tle, bez otwierania galerii (np. gdy chcesz tylko skrótu klawiszowego). Jeśli brakuje klucza albo nicku, i tak otworzy galerię, żeby je wpisać.

Gdy program już działa, skrót **Norundria Skins** po prostu otworzy galerię. W konsoli galerię otworzysz poleceniem `:g`.

Jeśli skróty zniknęły z pulpitu, kliknij w galerii **Narzędzia → Utwórz skróty na pulpicie** (w konsoli: `:skroty`).

> Masz skróty ze starszej wersji („Norundria Galeria”, „Norundria w tle”)? Działają dalej i możesz je usunąć. Nowe skróty utworzysz tak jak wyżej; stary skrót „Norundria Skins”, który otwierał konsolę, zostanie wtedy zamieniony na galerię.

> Strona działa tylko wtedy, gdy program działa: przy zegarze jest ikonka programu albo otwarte jest czarne okno konsoli. Cały program wyłączysz przyciskiem **Zamknij program** w prawym górnym rogu galerii. Program w tle wyłączysz też z menu ikonki (**Zakończ**), a konsolę, zamykając jej okno.

---

## 5. Zamiana linku na link z GitHuba

1. Uruchom **Norundria konsola** (plik `start.bat`). Zobaczysz napis `Link do zamiany:`.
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

Nie musisz przełączać się do czarnego okna. Gdy program działa, przy zegarze na pasku zadań jest jego ikonka: logo Norundrii (czasem schowana pod strzałką **^**).

1. W przeglądarce albo na Discordzie kliknij obrazek ze skinem prawym przyciskiem myszy i wybierz **Kopiuj adres obrazu**.
2. Naciśnij **Ctrl+Alt+V**.
3. Po około 2 sekundach usłyszysz dźwięk i zobaczysz powiadomienie „Skin wysłany”. Link z GitHuba jest już w schowku: wklej go w grze (**Ctrl+V**).

Zamiast adresu obrazu możesz skopiować: link do strony z obrazkiem, sam obraz (**Kopiuj obraz**) albo plik PNG zaznaczony w Eksploratorze (**Ctrl+C**). Jeśli czarne okno jest otwarte, wynik pojawi się też w nim.

- Skin trafia do folderu z ustawień (`SKIN_FOLDER`). Gdy działa czarne okno, do folderu ustawionego w nim poleceniem `:folder`.
- Nazwę program bierze z linku albo z nazwy pliku. Jeśli chcesz nadać własną, użyj czarnego okna.
- Program wysyła tylko to, co jest w schowku **w chwili naciśnięcia skrótu**, i tylko obrazek o wymiarach skina. Zwykły tekst, kilka plików naraz i zrzut ekranu zostaną odrzucone z wyjaśnieniem. Obrazek o nietypowych wymiarach wyślesz przez czarne okno albo stronę.
- Program celowo nie pilnuje schowka sam z siebie: wysłanego skina nie da się usunąć, więc nic nie wysyła się bez Twojego polecenia.
- Powiadomienie może być podpisane „Python”: to ten program. Kliknięcie powiadomienia otwiera skin w galerii.
- Bez klucza albo nicku skrót niczego nie wyśle. Powiadomienie poprosi o nie, a kliknięcie go otworzy galerię, w której je wpiszesz.

### Praca w tle (bez czarnego okna)

Skrót **Norundria Skins** (i plik `w_tle.bat`) uruchamia program bez czarnego okna. Zostaje tylko ikonka przy zegarze, a skrót klawiszowy i strona w przeglądarce działają. Kliknij ikonkę, żeby otworzyć menu:

| Pozycja | Co robi |
|---|---|
| **Wyślij skin ze schowka** | to samo co skrót klawiszowy |
| **Skopiuj ostatni link** | ponownie kopiuje link ostatnio wysłanego skina |
| **Otwórz galerię** | otwiera pomocnika w przeglądarce |
| **Uruchamiaj w tle razem z Windows** | po zaznaczeniu program sam uruchamia się w tle po włączeniu komputera. Kliknij jeszcze raz, żeby to wyłączyć |
| **Zaktualizuj do wersji …** | jest tylko wtedy, gdy wyszła nowa wersja: otwiera w galerii panel aktualizacji (rozdział 14) |
| **Zakończ** | wyłącza program w tle |

Ikonka pojawia się także przy zwykłym czarnym oknie. Wtedy program kończysz jak zwykle, zamykając okno (w menu nie ma pozycji **Zakończ**).

### Zamykanie programu z galerii

W prawym górnym rogu galerii, na pasku z menu, jest przycisk **Zamknij program**. Wyłącza cały program: galerię, ikonkę przy zegarze i skrót klawiszowy. Jeśli program działa w czarnym oknie konsoli, to okno też się zamknie.

1. Kliknij **Zamknij program**.
2. W okienku kliknij jeszcze raz **Zamknij program** (albo **Anuluj**, jeśli to pomyłka).
3. Strona pokaże napis „Program zamknięty”. Możesz zamknąć kartę przeglądarki.

Twoja praca nie przepadnie: skin, który właśnie się wysyła, zdąży się wysłać, a szkic z edytora zapisze się przed zamknięciem. W trakcie migracji NPC, naprawy klonów albo aktualizacji programu przycisk odmówi i napisze, na co czeka. Program uruchomisz znów skrótem **Norundria Skins** na pulpicie.

Klucz i nick wpisujesz w galerii albo w konsoli (rozdział 3). Program w tle sam ich użyje przy następnym naciśnięciu skrótu.

Ikonka i skrót należą zawsze do jednego uruchomienia programu. Jeśli program działa w tle, a otworzysz czarne okno, skrót dalej obsługuje program w tle (skiny trafiają wtedy do folderu z ustawień, nie z `:folder`), a okno o tym napisze.

Wolisz inny skrót? Wpisz go w ustawieniach, np. `HOTKEY=ctrl+shift+f9` (rozdział 3). Program nie przyjmie skrótów typu **Ctrl+Alt+A**, **Ctrl+Alt+S** czy **Ctrl+Alt+L**, bo na polskiej klawiaturze to te same klawisze co prawy Alt, którym piszesz „ą”, „ś” czy „ł”.

**Przydatne polecenia** (wpisz w oknie i naciśnij Enter):

| Polecenie | Co robi |
|---|---|
| `:folder gracze` | zapisuje kolejne skiny w folderze `gracze`, do zamknięcia programu |
| `:g` | otwiera pomocnika w przeglądarce |
| `:historia` | pokazuje ostatnio wysłane skiny i ich linki |
| `:klucz` | wpisuje albo zmienia klucz dostępu (rozdział 3) |
| `:skroty` | tworzy na pulpicie skróty „Norundria Skins” (galeria) i „Norundria konsola” |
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
| „…CustomNPC na serwerze nie pobierze skina większego niż 2 MB” | Plik jest za duży, więc NPC zostałby w grze bez skina. Program niczego nie wysłał. Zdarza się to tylko przy największych skinach HD (1024 px szerokości) pełnych drobnych szczegółów albo szumu. W edytorze w okienku **Zapisz…** wybierz mniejszą **Rozdzielczość** (rozdział 11) albo uprość obrazek. |
| „Ten link nie prowadzi do obrazka” | Skopiowany został adres strony, na której program nie znalazł obrazka. Kliknij sam obrazek prawym przyciskiem i wybierz **Kopiuj adres obrazu**. |
| „Link prowadził do strony, użyto obrazka z niej” | Wszystko w porządku: program sam wziął obrazek ze strony. |
| „…to nie jest plik skina (pewnie podgląd postaci)” | Strona pokazuje tylko obrazek postaci, a nie plik skina. Poszukaj na niej przycisku pobierania skina i skopiuj jego adres. |
| „Żeby korzystać z programu, wpisz klucz dostępu…” | Nie ma zapisanego klucza. Wpisz `:klucz` albo zrób to w galerii (rozdział 3). Do tego czasu działają tylko polecenia `:klucz`, `:g`, `:pomoc`, `:ustawienia`, `:skroty` i `:koniec`. |
| „Podaj jeszcze swój nick” | Nie wpisano nicku. Naciśnij **Enter**, a konsola o niego zapyta, albo podaj go w galerii (rozdział 2). |
| „Jest nowa wersja programu” | Zaktualizujesz program jednym przyciskiem: wpisz `:g` i w galerii wejdź w **Narzędzia → Aktualizacja programu** (rozdział 14). |
| „Z repo zniknęły lub zmieniły się skiny” | Wpisz `:sprawdz` (rozdział 13) i powiadom administratora. |

---

## 6. Wklejanie linku w CustomNPC

1. W grze weź **NPC Wand** i kliknij NPC prawym przyciskiem myszy.
2. Przejdź do zakładki wyglądu (**Display**).
3. Przy skinie przełącz rodzaj na **URL**, klikając przycisk obok pola skina, aż pokaże się URL.
   - Jeśli mod ma osobne opcje **Url** i **Url 64x64**, dla skinów 64×64 wybierz **Url 64x64**. Wymiary skina program pokazuje przy każdym wysłaniu i w galerii.
4. Kliknij w pole i wklej link: **Ctrl+V**.
5. Zamknij okno. Skin może pojawić się po kilku sekundach.

Link kończy się na `.png`. Jeśli po wklejeniu pole w grze ucina jego końcówkę, ustaw krótsze linki: `LINK_STYLE=raw` (rozdział 3).

Skiny **HD** (np. 128×128 albo 256×256) wklejasz tak samo. CustomNPC sam rozpozna ich rozdzielczość, a w grze postać ma ten sam rozmiar co ze zwykłym skinem, tylko drobniejsze szczegóły.

Skin **moba** (np. świni, rozdział 10) też wklejasz tak samo, tylko NPC musi mieć w wyglądzie ten sam model moba. Jaki to model, widać w galerii na znaczku pod nazwą skina.

Nazwy przycisków mogą się nieco różnić w zależności od wersji moda.

---

## 7. Pliki NPC: stare linki i znikające klony

Klony z Mob Clonera, po których postawieniu NPC znika, naprawisz w panelu **Naprawa klonów** (opis na końcu rozdziału). Reszta rozdziału dotyczy migracji linków.

**Migracja NPC** zamienia wszystkie stare linki do skinów (imgur, imgbb i inne) na linki z GitHuba. Działa w dwóch miejscach:

- w **świecie**, czyli u NPC, które już stoją w grze;
- w plikach NPC zapisanych w **Mob Clonerze** CustomNPC (folder `customnpcs\clones`).

Najwygodniej zrobisz to w galerii: **Narzędzia → Migracja NPC** (opis poniżej). To samo potrafi polecenie `:migruj` w konsoli (opis niżej).

> Zmieniaj pliki przy **wyłączonym serwerze** albo, w grze jednoosobowej, po wyjściu ze świata do menu. Jeśli świat jest otwarty, program to wykryje i niczego nie zmieni. Póki program pracuje, gra nie otworzy tego świata.

### W galerii: Narzędzia → Migracja NPC

1. W galerii wejdź w **Narzędzia**. Panel **Migracja NPC** jest pod panelem „Naprawa klonów”.
2. Wskaż, co sprawdzić. Możesz:
   - kliknąć **świat albo klony znalezione na tym komputerze**. Program sam szuka ich w zwykłym launcherze Minecrafta, w Prism Launcherze, w Modrinth i w CurseForge;
   - kliknąć **Wybierz folder…** i wskazać folder w oknie Windows: folder świata (ten z plikiem `level.dat`), folder `clones` albo cały folder serwera;
   - wkleić ścieżkę folderu w pole obok i kliknąć **Sprawdź**. Ścieżkę skopiujesz w Eksploratorze: prawy przycisk na folderze → **Kopiuj jako ścieżkę**.

   Gdy wskażesz folder serwera albo gry, program pokaże, co jest w środku, np. **Świat „world”** i **Klony NPC**, i zapyta, co sprawdzić.
3. Program najpierw **tylko sprawdza**: przegląda pliki i pobiera obrazki ze starych linków. Pasek pokazuje postęp. Możesz to przerwać przyciskiem **Przerwij** albo w tym czasie przejść do galerii: postęp zobaczysz po powrocie do Narzędzi.
4. Potem zobaczysz podsumowanie: ile linków program przeniesie, ile już jest z GitHuba i ile nie działa (te NPC zostaną bez zmian). Każdą listę możesz rozwinąć. Obrazki o nietypowych wymiarach program przeniesie tylko wtedy, gdy zaznaczysz pole **Przenieś też obrazki o nietypowych wymiarach**.
5. Kliknij **Zrób kopię i zamień linki** (przy folderze klonów: **Zrób kopię folderu i zamień linki**). Program:
   - robi kopię obok folderu, z datą w nazwie, np. `world_kopia_2026-12-15_1643`. Przy świecie kopiuje tylko pliki, które zmieni, a przy klonach cały folder;
   - przenosi skiny na GitHuba. Przy wielu skinach trwa to kilka minut, bo GitHub ogranicza tempo. Pasek pokazuje, ile zostało;
   - zamienia linki w plikach. W plikach świata zmienia się tylko link do skina, a reszta zostaje dokładnie taka sama.

   Nie zamykaj programu, dopóki nie skończy. Kartę przeglądarki możesz zamknąć.
6. Na końcu zobaczysz wynik: ile linków zamieniono, gdzie jest kopia i raport (przyciski **Otwórz**) i listę zmienionych plików (**Pokaż zmienione pliki**). Program podpowie też, co jeszcze warto sprawdzić, np. klony obok świata. Przeniesione skiny pojawią się w historii wysyłek z dopiskiem „migracja”.

Raport to plik CSV w folderze `data\migracje`, który otworzysz w Excelu. Każdy wiersz to jeden NPC: plik (w świecie także imię i pozycja x y z), stary link, nowy link i wynik.

Migrację można bezpiecznie powtórzyć, bo linki już przeniesione są pomijane.

### Co program znajduje

Program znajduje NPC w całym świecie: postawione, w spawnerach, w przedmiotach w ekwipunku graczy i w plikach CustomNPC w folderze świata (np. `customnpcs\linkednpcs`, a także `customnpcs\clones`, jeśli klony są w świecie). Klony zapisane poza folderem świata (np. `%APPDATA%\.minecraft\customnpcs\clones` w grze jednoosobowej albo `…\serwer\customnpcs\clones` na serwerze) sprawdź osobno. Galeria podpowie je po migracji świata.

Skiny przeniesione ze świata mają w galerii osobną grupę z dopiskiem „ze świata”, np. **Kasia (ze świata)**, więc nie mieszają się ze skinami dodanymi ręcznie. Skiny z Mob Clonera trafiają do zwykłej grupy z Twoim nickiem.

Model moba program bierze z pliku NPC: skin NPC-świni trafi do galerii jako skin świni (rozdział 10). Gdy NPC-mob ma zwykły skin gracza, skin zostaje skinem gracza.

### Serwer na hostingu

Program zmienia tylko pliki na Twoim komputerze. Świat z serwera na hostingu zmienisz tak:

1. Zatrzymaj serwer.
2. Pobierz na komputer folder świata (np. `world`) przez panel hostingu albo program do FTP. Jeśli chcesz zmienić też klony, pobierz folder `customnpcs\clones`.
3. W galerii wybierz pobrany folder (**Narzędzia → Migracja NPC → Wybierz folder…**) i zamień linki.
4. Wgraj na serwer pliki z listy **Pokaż zmienione pliki**, w te same miejsca, i zastąp stare. Przy świecie te same pliki są też w kopii z datą w nazwie (w kopii są ich stare wersje).
5. Włącz serwer.

### Cofnięcie zmian

- **Klony:** kopia to cały folder z datą w nazwie. Usuń zmieniony folder i zmień nazwę kopii na nazwę oryginału, np. `clones`.
- **Świat:** kopia zawiera tylko zmienione pliki, w tych samych podfolderach co w świecie. Przy wyłączonym serwerze skopiuj zawartość kopii do folderu świata i zgódź się na zastąpienie plików.

### W konsoli: `:migruj`

1. Uruchom **Norundria konsola** (plik `start.bat`).
2. Wpisz `:migruj` i przeciągnij do okna folder świata (ten z plikiem `level.dat`) albo folder `clones`, a potem naciśnij Enter. Możesz też od razu wpisać ścieżkę: `:migruj "C:\…\saves\Test"`. Samo `:migruj` sprawdzi folder z `NPC_FOLDER` w pliku `.env`, a jeśli go nie ustawiono, zapyta o folder.
3. Program najpierw **tylko sprawdza** pliki i pokazuje podsumowanie, np.:
   ```
   Przeszukano plików świata: 58. NPC z linkiem do skina: 7. Różnych linków: 6
     do przeniesienia: 1 · już z GitHuba: 5 (pomijam) · nie działa: 0 (te NPC zostaną bez zmian)
   Zrobić kopię zmienianych plików świata i zamienić linki? [t/N]
   ```
   Jeśli któreś obrazki mają nietypowe wymiary, program zapyta, czy przenieść także je.
4. Wpisz `t` i naciśnij Enter. Program robi kopię, przenosi skiny na GitHuba i zamienia linki, tak jak w galerii.
5. Na końcu zobaczysz podsumowanie i nazwę raportu (plik w `data\migracje`).

### Naprawa klonów: NPC znika po postawieniu

Czasem NPC postawiony z klonu po chwili znika: przeskakuje tam, gdzie go sklonowano. Winny jest mod **RandomPatches**. Zapisuje on w klonie stare miejsce NPC (pole `BoundingBox`), a po postawieniu NPC do niego wraca. Program usuwa z plików klonów tylko to pole. Skin, imię i reszta ustawień NPC zostają bez zmian.

1. W galerii wejdź w **Narzędzia**. Panel **Naprawa klonów** jest nad panelem „Migracja NPC”.
2. Wskaż klony. Możesz:
   - kliknąć **Klony NPC** znalezione na tym komputerze. Przy każdym folderze widać, ile klonów trzeba naprawić, np. „do naprawy: 3 z 183”, albo „w porządku”;
   - kliknąć **Wybierz folder…** i wskazać folder `clones` (w grze zwykle `%APPDATA%\.minecraft\customnpcs\clones`) albo cały folder gry lub serwera;
   - wkleić ścieżkę folderu w pole obok i kliknąć **Sprawdź**.
3. Program **tylko sprawdza** i pokazuje, ile klonów jest do naprawy. Listę możesz rozwinąć (**Pokaż klony**).
4. Kliknij **Zrób kopię folderu i napraw**. Program robi kopię całego folderu obok niego, z datą w nazwie (np. `clones_kopia_2026-12-15_2230`), i naprawia klony. Grę możesz mieć włączoną: Mob Cloner czyta klon z pliku przy każdym postawieniu.
5. Na końcu zobaczysz, ile klonów naprawiono, gdzie jest kopia (przycisk **Otwórz**) i listę naprawionych plików (**Pokaż naprawione pliki**).
6. NPC, które już zniknęły, postaw jeszcze raz z naprawionego klonu. Te, które przeskoczyły na stare miejsce, możesz tam usunąć.

Nowe klony mogą mieć ten błąd znowu, dopóki w grze albo na serwerze działa RandomPatches z opcją `fix_mc-2025`. Panel to podpowie. Po zapisaniu nowych klonów sprawdź folder jeszcze raz: trwa to chwilę, a klony już naprawione są „w porządku”.

**Klony z serwera:** pobierz z serwera folder `customnpcs\clones` (np. przez panel hostingu), wybierz go przyciskiem **Wybierz folder…**, a potem wgraj pliki z listy **Pokaż naprawione pliki** z powrotem w te same miejsca.

**Cofnięcie:** usuń naprawiony folder `clones` i zmień nazwę kopii na `clones`.

---

## 8. Pomocnik w przeglądarce: galeria

Uruchom skrót **Norundria Skins** (plik `galeria.bat`) albo wpisz `:g` w konsoli. Przeglądarka otworzy stronę pod adresem `http://localhost:8765`. Możesz dodać ją do zakładek.

Zamiast galerii zobaczysz ekran z prośbą o klucz albo nick, gdy ich brakuje: za pierwszym razem (rozdział 2), po usunięciu klucza, gdy klucz przestanie działać i gdy folder programu pochodzi z innego komputera (rozdział 3). Po wpisaniu ich galeria pokaże się od razu.

Krótką wersję tego poradnika znajdziesz w samej galerii, w zakładce **Poradnik** na pasku u góry. Tematy rozwijają się po kliknięciu.

W galerii możesz:

- **szukać** skinów po nazwie albo nicku (klawisz `/` przenosi kursor do wyszukiwarki);
- przeglądać skiny **jednej osoby**: kliknij jej nick w wierszu **Osoba** albo pod dowolnym skinem. Liczba przy nicku mówi, ile skinów dodała ta osoba. **wszyscy** pokazuje znowu wszystkie skiny;
- **filtrować** skiny po folderze (wiersz **Folder**) i po modelu (wiersz **Model**: gracze albo np. tylko świnie; widać go, gdy w galerii są skiny mobów);
- kliknąć **Kopiuj link** pod wybranym skinem (przycisk na chwilę zmieni się na „Skopiowano ✓”);
- posortować skiny od najnowszych albo po nazwie;
- kliknąć skin, żeby zobaczyć go **w 3D** (rozdział 9);
- **wkleić link** (**Ctrl+V**) w dowolnym miejscu strony albo **przeciągnąć plik PNG** na stronę, żeby dodać nowy skin (rozdział 10);
- w **Narzędziach** zamienić stare linki u NPC w świecie i w klonach, naprawić znikające klony (rozdział 7), przejrzeć historię wysyłek (rozdział 13) i zaktualizować program jednym przyciskiem (rozdział 14);
- w zakładce **Pisanie** napisać tekst na czat bez literówek (rozdział 19);
- w zakładce **Pancerze** ułożyć zestaw pancerza dla NPC i skopiować jego liczby (rozdział 20);
- w zakładce **Sesje**, jeśli ją masz, zrobić raport z sesji RP (rozdział 18).

Przy każdym skinie widać jego wymiary (**64×64**, **64×32** albo **HD**) i nick osoby, która go dodała. Skin moba ma pod nazwą znaczek z nazwą moba, np. **Świnia**. Wyszukiwarka znajduje skiny także po tej nazwie.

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

Skin moba pokazuje się na modelu tego moba, np. świni. Grubości rąk wtedy nie ma, a **Warstwa zewnętrzna** jest tylko przy mobach, które mają coś do ukrycia (np. szatę osadnika). Pod podglądem może być uwaga o tym, co gra dokłada sama (rozdział 10).

**Pokaż na modelu** (pod podglądem) pokazuje skin na innym modelu, np. gdy program źle rozpoznał moba. To tylko podgląd: zapisany skin się nie zmienia.

Pod podglądem są przyciski:

- **Kopiuj link**: link „stały”, przypięty do konkretnej wersji repozytorium. Działa nawet wtedy, gdy ktoś usunie albo podmieni plik;
- **Kopiuj link stały**: tylko przy krótszych linkach (`LINK_STYLE=raw`, rozdział 3). Daje dłuższy link, który działa nawet wtedy, gdy ktoś usunie plik. Po wklejeniu sprawdź w grze, czy pole nie ucięło końcówki linku;
- **Pobierz PNG**;
- **Klonuj i edytuj** (albo **Dokończ szkic**, jeśli masz niezapisane zmiany tego skina);
- **Otwórz na GitHubie**;
- **Ukryj w galerii** (rozdział 12).

Obok są dane skina. **Dodane przez** to nick osoby, która go dodała. Kliknij go, żeby zobaczyć w galerii wszystkie skiny tej osoby.

---

## 10. Dodawanie skinów na stronie

1. Kliknij **Dodaj skin**. Możesz też po prostu wkleić link (**Ctrl+V**) albo przeciągnąć plik PNG na stronę.
2. Sprawdź podgląd 3D.
3. Wpisz nazwę i wybierz folder (domyślnie ten z `.env`). Pod polem **Folder** są foldery, które już są w repozytorium: kliknij jeden albo wpisz nazwę, a lista zawęzi się do pasujących. Gdy wpiszesz folder, którego jeszcze nie ma, program napisze, że powstanie przy wysłaniu.
4. Kliknij **Wyślij**. Po około 2 sekundach zobaczysz nowy link z przyciskiem **Kopiuj link**.

### Skiny mobów

Program przyjmuje też skiny mobów, np. świni, pająka albo konia. Sam rozpoznaje, czy obrazek to skin gracza, czy moba: po tym, które części tekstury są zamalowane. Na stronie **Dodaj skin** pod listą **Model** zobaczysz, co rozpoznał, a podgląd 3D pokaże skin na tym modelu. Gdy program się pomylił, wybierz model z listy: gracz (klasyczny albo smukły) albo jeden z mobów. Skrót **Ctrl+Alt+V** i konsola rozpoznają model same, bez pytania.

| Co | Jak to działa |
|---|---|
| Tekstura dwa razy szersza niż wyższa (np. 64×32) | Program zapisuje ją jako kwadrat (np. 64×64): każdy wiersz dwa razy. CustomNPC psuje prostokątne tekstury na modelach mobów, a taki kwadrat wygląda w grze tak samo jak oryginał. Mówi o tym ostrzeżenie po wysłaniu. |
| Zombie, posuch, topielec | Mają układ tekstury jak gracz, więc program bierze je za skin gracza. Model wybierz z listy sam. |
| Owca, osadnik, pająk, szlam | Gra dokłada na wierzch swoje warstwy: wełnę owcy, strój osadnika (z biomu i zawodu), świecące oczy pająka, zieloną galaretę szlamu. Podgląd 3D mówi o tym pod spodem. Szlam z całym skinem na wierzchu to model **Szlam (CustomNPC)**. |
| Mob z innego moda | Program nie zna jego modelu, więc galeria pokazuje samą teksturę. |
| Skiny dodane przed wersją 1.1 | Ich pliki nie mówią, do jakiego modelu są, więc program rozpoznaje to sam przy wyświetlaniu (raz na skin). Na stronie skina przy modelu jest wtedy dopisek „rozpoznany przez program”. |

W grze ustaw NPC ten sam model moba i wklej link przy skinie (rozdział 6).

---

## 11. Klonowanie i edycja skina

Edytor nie zmienia oryginału. Tworzy **kopię**, którą zapisujesz jako **nowy** skin z nowym linkiem.

1. Otwórz skin w galerii i kliknij **Klonuj i edytuj**.
2. Na środku jest tekstura do malowania, po prawej podgląd 3D, który zmienia się na bieżąco, i kolory.
3. Jeśli chcesz malować tylko w jednym miejscu, wybierz obok napisu **Maluj tylko** część ciała, ścianę (przód, tył, boki, góra, dół) i warstwę (wewnętrzną albo zewnętrzną). Program nie pozwoli wtedy zamalować niczego obok. Na końcu listy części są też zestawy: **Ręce**, **Nogi**, **Tułów i ręce** oraz **Wszystko bez głowy**.
4. Wybierz kolor: kliknij duży kolorowy pasek albo któryś z małych kwadratów (ostatnio używane, kolory frakcji i kolory tego skina). Kolor ze skina pobierzesz, gdy przytrzymasz **Ctrl** i klikniesz: obok kursora pojawi się wtedy ikonka pipety z kolorem, który pobierzesz. Po puszczeniu Ctrl dalej malujesz tym samym narzędziem.
5. Narzędzia (w nawiasie skrót klawiszowy):

   | Narzędzie | Do czego służy |
   |---|---|
   | Ołówek (B) | maluje pojedyncze piksele (w HD także grubiej, patrz niżej) |
   | Gumka (E) | usuwa piksele, tylko na warstwie zewnętrznej |
   | Wiadro (G) | wypełnia obszar w jednym kolorze, nie wychodząc poza jedną ścianę |
   | Pipeta (I, albo przytrzymany Ctrl lub Alt) | pobiera kolor ze skina; przytrzymany Ctrl włącza ją tylko na czas trzymania, w każdym narzędziu |
   | Przebarwianie (K) | zmienia kolor całej części stroju i zostawia cieniowanie (opis niżej) |
   | Lustro (M) | to, co malujesz po jednej stronie postaci, pojawia się też po drugiej |
   | Cofnij (Ctrl+Z) / Ponów (Ctrl+Y) | cofa albo powtarza ostatnie zmiany |

   Kółko myszy przybliża teksturę. Spacja z przeciąganiem myszy ją przesuwa. **Dopasuj widok** przywraca całość.
6. Gdy skończysz, kliknij **Zapisz…** nad teksturą (albo naciśnij **Ctrl+S**). W okienku wpisz **nazwę nowego skina**, sprawdź folder (istniejące foldery są pod polem, tak jak przy dodawaniu) i model, a potem kliknij **Zapisz jako nowy skin**. Po około 2 sekundach dostaniesz nowy link. Okienko zamkniesz krzyżykiem albo klawiszem **Esc**, a praca zostaje w edytorze.

Skin moba edytujesz tak samo, tylko bez narzędzi do części ciała gracza: **Maluj tylko**, **Lustro** i konwersji do 64×64. Podgląd 3D pokazuje model moba. Model nowego skina (gracz albo mob) wybierzesz w okienku **Zapisz…**, a w **Rozdzielczości** są wielokrotności zwykłej tekstury tego moba.

Dodatkowe przyciski w okienku **Zapisz…**:

- **Konwertuj do 64×64** pojawia się przy skinach w starym formacie 64×32 (w HD np. **Konwertuj do HD 128×128** przy skinie 128×64). Dodaje osobną lewą rękę i nogę oraz drugą warstwę.
- **Zacznij od oryginału** porzuca Twoje zmiany.

### Przebarwianie: nowy kolor, to samo cieniowanie

Przebarwianie zmienia kolor całej części stroju naraz, np. czerwony płaszcz na niebieski. Jasne miejsca zostają jasne, a ciemne ciemne, więc cieniowanie i wzory się nie psują.

1. Kliknij **Przebarwianie** albo naciśnij **K**. Po lewej stronie tekstury pojawi się panel. W węższym oknie panel jest po prawej, a podgląd 3D i kolory schodzą pod teksturę. Przyciski **Zastosuj** i **Anuluj** są zawsze na dole panelu.
2. Kliknij kolor na skinie, np. na płaszczu. Program zaznaczy go razem z jego jaśniejszymi i ciemniejszymi odcieniami, a resztę skina przyciemni, żeby było widać, co się zmieni. Zamiast klikać, możesz wybrać grupę z listy **Grupy kolorów skina**. Najechanie na grupę pokazuje ją na skinie. Każdy kolejny klik dodaje następne kolory.
3. Wybierz **Nowy kolor**: kliknij pasek w panelu, kolor frakcji albo kolor na skinie z przytrzymanym Ctrl (pipeta). Kliknięty odcień dostanie dokładnie ten kolor, a pozostałe zmienią się o tyle samo. Na płótnie i w 3D od razu widać, jak to będzie wyglądać.
4. Kliknij **Zastosuj** albo naciśnij **Enter**. Całe przebarwienie to jeden krok, więc **Ctrl+Z** cofa je w całości. **Anuluj** (Esc) porzuca podgląd.

Jak zaznaczyć dokładnie to, co trzeba:

| Chcesz | Zrób tak |
|---|---|
| mniej albo więcej podobnych odcieni w grupie | przesuń suwak **Zakres**: w lewo grupy są mniejsze, w prawo większe |
| zostawić jeden kolor bez zmiany | kliknij go z wciśniętym Shift, na skinie albo na pasku **Zaznaczone**. Drugi taki klik znowu go zmienia |
| żeby inny odcień dostał dokładnie nowy kolor | kliknij go, gdy jest już zaznaczony, na skinie albo na pasku (ma wtedy obwódkę) |
| zmienić tylko jedną część ciała | wybierz ją w **Maluj tylko**, np. **Tułów i ręce**. Kolory poza wyborem się nie zmienią |
| zmienić tylko wybrane miejsce, np. jeden rękaw | kliknij **Pędzel** w panelu i pomaluj to miejsce, potem wróć do **Wybieraj kolory** i zaznacz kolory. Zmieni się tylko pomalowane miejsce. Z wciśniętym Shift pędzel zmazuje. Lustro i grubość pędzla działają jak przy ołówku |

- **Dopracuj** zmienia odcień, nasycenie, jasność i kontrast wszystkich zaznaczonych kolorów. **Koloryzuj** daje im jeden wspólny odcień, co przydaje się przy częściach wielobarwnych. **Wyzeruj** ustawia suwaki z powrotem.
- Szare, białe i czarne części też da się przebarwić. Dostaną nowy kolor, a cieniowanie zostanie.
- Gdy nowy kolor jest prawie czarny albo prawie biały, część odcieni może zlać się w jeden kolor i panel to pokaże. Wybierz wtedy trochę jaśniejszy (albo ciemniejszy) kolor albo kliknij najciemniejszy (albo najjaśniejszy) kolor na pasku **Zaznaczone**, żeby to on dostał nowy kolor.
- **Przyciemnij resztę** możesz wyłączyć, gdy chcesz widzieć cały skin.
- Dopóki przebarwienie czeka na **Zastosuj**, skina nie da się zapisać. Program o tym przypomni, także gdy przełączysz się na inne narzędzie.

### Kolory frakcji

Kolor frakcji to kolor zapisany pod nazwą, np. „Granat straży”. Dzięki temu każdy NPC jednej frakcji dostaje dokładnie ten sam odcień.

1. Wybierz kolor i kliknij **+ Zapisz obecny kolor** (pod napisem **Kolory frakcji** po prawej albo w panelu przebarwiania).
2. Wpisz nazwę i kliknij **Zapisz**.

Kliknięcie koloru frakcji ustawia go jako kolor do malowania, a w przebarwianiu jako nowy kolor. Zapisanie innego koloru pod tą samą nazwą zmienia kolor frakcji, a **×** go usuwa. Kolory frakcji są zapisane na tym komputerze (plik `data\kolory_frakcji.json` w folderze programu), więc przetrwają aktualizację programu. Można ich zapisać najwyżej 60.

### Skiny HD

Skin HD ma więcej pikseli niż zwykły, np. 128×128 zamiast 64×64. W grze postać jest tak samo duża, ale można na niej namalować drobniejsze szczegóły.

- **Zwykły skin na HD:** w okienku **Zapisz…** w polu **Rozdzielczość** wybierz np. **HD 128×128**. Wygląd się nie zmieni: każdy piksel stanie się kwadratem 2×2 (w 256×256 kwadratem 4×4 i tak dalej), który możesz potem malować dokładniej.
- **HD na mniejszy:** wybierz mniejszą rozdzielczość. Z każdego kwadratu zostanie najczęstszy kolor, więc drobne szczegóły mogą zniknąć. Zmianę cofniesz klawiszami **Ctrl+Z**.
- **Pędzel:** w HD obok wyboru obszaru jest pole **Pędzel**, czyli grubość ołówka i gumki. Zmienisz ją też klawiszami **[** i **]**. Największy pędzel maluje tak, jak jeden piksel zwykłego skina. Grubsze linie siatki pokazują piksele zwykłego skina, gdy przybliżysz widok.
- **Rozmiar pliku:** CustomNPC na serwerze nie pobierze skina, którego plik ma ponad 2 MB, więc program takiego skina nie wyśle. Skin do 512×512 zawsze się w tym mieści, a 1024×1024 zwykle też. Za duże bywają obrazki pełne drobnego szumu, np. przerobione zdjęcia.

### Autozapis: praca nie przepadnie

Każda zmiana zapisuje się sama w ciągu pół sekundy, także w trakcie długiego malowania, i to w dwóch miejscach: w pliku na dysku (folder `data\szkice` w folderze programu) i w przeglądarce. Pod teksturą widać, kiedy był ostatni zapis, np. „✓ Szkic zapisany na tym komputerze o 14:05:12”.

Dzięki temu praca przetrwa zamknięcie karty albo przeglądarki, zamknięcie programu, a nawet nagłe wyłączenie komputera. Przepadnie najwyżej ostatnia sekunda pracy. Gdy znów otworzysz edytor tego skina, zobaczysz napis „Przywrócono niezapisany szkic z …”. Niedokończone szkice widać też w galerii (rozdział 8), a konsola przypomina o nich przy starcie.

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
- Gdyby ktoś mimo to usunął albo podmienił plik innym sposobem, strażnik na GitHubie **sam go przywróci** w około minutę i założy zgłoszenie dla administratora. Linki z programu są „stałe”, więc NPC nie zmienią przez to wyglądu nawet na chwilę.
- Historii zmian nie da się wymazać, więc każdy skin, który kiedykolwiek trafił na GitHuba, zostaje tam na zawsze.

**Co zrobić, gdy dodasz skin z błędem?**

- Popraw go w edytorze (rozdział 11) i zapisz jako nowy. Stary skin zostanie, ale nie musisz go nigdzie używać.
- Pomyłkę możesz **ukryć** przyciskiem **Ukryj w galerii** na stronie skina. Zniknie z galerii, ale jej link nadal będzie działał. Cofnąć ukrycie może tylko administrator.

---

## 13. Kopia zapasowa i sprawdzanie

- **Sprawdzanie:** wpisz `:sprawdz` albo na stronie wejdź w **Narzędzia** i kliknij **Sprawdź repozytorium**. Program porównuje skiny w repozytorium z tymi, które Twój komputer już kiedyś widział, i sprawdza, czy ochrona przed usuwaniem jest włączona. Jeśli wszystko jest w porządku, zobaczysz napis „Nic nie zniknęło”.
- **Gdy czegoś brakuje:** program pokaże listę i zapyta, czy wgrać te pliki z powrotem (na stronie: przycisk **Wgraj je z powrotem**). Do tego potrzebny jest klucz. Zmienionych plików program nie nadpisze: przywróci je strażnik albo administrator.
- **Kopia zapasowa:** wpisz `:kopia` albo kliknij **Narzędzia → Pobierz kopię zapasową**. Wszystkie skiny trafią do jednego pliku ZIP w folderze `data\backup`. Warto zrobić to raz na jakiś czas.
- **Historia wysyłek:** w galerii na dole **Narzędzi** są wszystkie skiny wysłane z tego komputera, po 50 na stronie, najnowsze na pierwszej. Strony zmieniasz przyciskami nad tabelą i pod nią. Ostatnie 10 pokazuje też polecenie `:historia`, a całą historię otworzysz w Excelu z pliku `data\history.csv`.

---

## 14. Aktualizacja programu

Gdy wyjdzie nowa wersja, program sam o tym powie: u góry strony galerii pojawi się pasek **Jest nowa wersja programu** z przyciskiem **Zaktualizuj**, przy zegarze wyskoczy powiadomienie (a w menu ikonki pozycja **Zaktualizuj do wersji …**), a konsola napisze o tym przy starcie.

### Jednym przyciskiem w galerii

1. W galerii wejdź w **Narzędzia** albo kliknij **Zaktualizuj** na pasku u góry strony. W panelu **Aktualizacja programu** zobaczysz swoją wersję i nową. Przycisk **Sprawdź teraz** (albo **Sprawdź ponownie**) od razu pyta GitHuba, czy jest coś nowego. Program robi to też sam przy starcie.
2. Kliknij **Zaktualizuj do wersji …**. Program pobierze nową wersję, sprawdzi ją i podmieni swoje pliki. Pasek pokazuje postęp. Trwa to kilka sekund i w tym czasie nie zamykaj programu.
3. Program sam uruchomi się ponownie, a strona sama się odświeży. Gdy nowa wersja potrzebuje nowych składników, może to potrwać do minuty. Na koniec zobaczysz napis **Zaktualizowano z wersji … do …**.

Dobrze wiedzieć:

- Jeśli galeria działa z konsoli (czarnego okna), program uruchomi się ponownie w tym samym oknie. Gdy w konsoli trwa polecenie (np. `:migruj`), program poczeka, aż się skończy.
- Jeśli program działa w tle, a obok masz otwartą konsolę, konsola uruchomi się ponownie sama, gdy wpiszesz w niej coś po aktualizacji. To, co wtedy wpiszesz, wpisz jeszcze raz.
- W czasie migracji NPC aktualizacja nie ruszy. Najpierw dokończ migrację.
- Jeśli coś pójdzie nie tak, program przywróci poprzednie pliki i napisze, co się stało. Kliknij wtedy **Spróbuj ponownie** albo zaktualizuj program ręcznie (poniżej). Poprzednie pliki programu zostają też w folderze `data\aktualizacja`, do następnej aktualizacji.
- Jeśli w **Narzędziach** nie ma panelu **Aktualizacja programu**, masz starszą wersję programu. Zaktualizuj ją raz ręcznie, a następne aktualizacje zrobisz już przyciskiem.

### Ręcznie

1. Zamknij program: w galerii kliknij **Zamknij program** (prawy górny róg) albo kliknij ikonkę przy zegarze i wybierz **Zakończ**. Jeśli otwarta jest konsola, zamknij też czarne okno.
2. Pobierz nowy plik `Norundria_Skins.zip` (rozdział 2). Stronę z nim otworzysz też z panelu: **Co nowego (GitHub)** albo **Pobierz ze strony wydania**.
3. Rozpakuj go **do tego samego folderu** co poprzednio (np. `C:\NorundriaSkins`). Gdy Windows zapyta o pliki o tych samych nazwach, wybierz **Zamień pliki w miejscu docelowym**.
4. Uruchom program jak zwykle.

W obu sposobach Twój klucz i nick (plik `data\konto.bin`), ustawienia (plik `.env`), historia, kopie i szkice edytora (folder `data`) zostają nietknięte.

---

## 15. Rozwiązywanie problemów

| Problem | Co zrobić |
|---|---|
| Czarne okno od razu się zamyka | Sprawdź połączenie z internetem i uruchom `start.bat` jeszcze raz. Jeśli to nie pomoże: otwórz folder programu, kliknij pasek adresu u góry okna, wpisz `cmd` i naciśnij Enter, a w nowym oknie wpisz `start.bat` i naciśnij Enter. Okno już się nie zamknie, a komunikat błędu możesz pokazać administratorowi (zasłoń klucz!). |
| „Klucz jest nieprawidłowy albo wygasł” albo ekran „Potrzebny nowy klucz” | Klucz wygasł albo administrator go cofnął. Poproś o nowy i wpisz go na ekranie galerii (albo poleceniem `:klucz`). |
| „Zapisany klucz pochodził z innego komputera albo konta Windows…” | Folder programu skopiowano z innego komputera albo konta (albo plik konta się uszkodził). Program usunął obcy klucz. Wpisz swój klucz od administratora i swój nick. |
| „Nie udało się sprawdzić klucza: brak połączenia z GitHubem” | Klucz sprawdza się na GitHubie, więc potrzebny jest internet. Sprawdź połączenie i spróbuj jeszcze raz. |
| Po kliknięciu „Norundria Skins” nic się nie otwiera | Program startuje w tle i po kilku sekundach otwiera galerię. Jeśli przy zegarze jest ikonka, wybierz z jej menu **Otwórz galerię**. Jeśli nie ma ikonki, uruchom „Norundria konsola”: zobaczysz, co poszło nie tak. |
| „Klucz nie pozwala na zapis” | Klucz nie ma dostępu do repozytorium skinów. Poproś administratora o poprawny klucz (rozdział 17). |
| „To nie jest klucz z ograniczonym dostępem…” albo „Ten klucz pozwala też zmieniać kod programu…” | Program działa, ale klucz pozwala na więcej, niż trzeba. Poproś administratora o nowy klucz tylko do repozytorium skinów (rozdział 17) i wpisz go w galerii albo poleceniem `:klucz`. |
| Okno „zamarło”, a w jego tytule jest słowo **Zaznacz** | Kliknięcie w okno zaczęło zaznaczanie tekstu, co wstrzymuje program. Naciśnij **Esc**. |
| „Klucz wygasa za … dni” | Poproś administratora o nowy klucz, zanim stary przestanie działać. |
| Wysyłanie trwa długo albo kończy się błędem połączenia | Sprawdź internet i spróbuj ponownie. Jeśli GitHub ma akurat problemy, poczekaj kilka minut. |
| Skin nie pojawia się w grze | Wklej link do przeglądarki. Jeśli widać obrazek, link jest dobry: sprawdź w grze tryb skina (**Url** albo **Url 64x64**, rozdział 6) i to, czy na końcu linku nie ma spacji. |
| Strona się nie otwiera | Uruchom skrót „Norundria Skins” albo wybierz **Otwórz galerię** w menu ikonki przy zegarze (w konsoli: `:g`). Możesz też wpisać w przeglądarce adres `http://localhost:8765`. |
| „Skrót Ctrl+Alt+V jest już zajęty przez inny program” | Inny program używa tego skrótu. Wpisz inny w ustawieniach, np. `HOTKEY=ctrl+shift+f9` (rozdział 3), i uruchom program ponownie. |
| Ctrl+Alt+V nic nie robi | Sprawdź, czy przy zegarze jest ikonka programu (także pod strzałką **^**). Jeśli jej nie ma, uruchom „Norundria Skins”. |
| Nie widać powiadomień | Windows wycisza je np. podczas gry na pełnym ekranie (**Asystent koncentracji** / **Nie przeszkadzać**). Dźwięk i link w schowku i tak będą. Ostatni link skopiujesz też z menu ikonki. |
| „W schowku jest obrazek bez przezroczystości” | Skopiowano zrzut ekranu albo obraz bez przezroczystości (np. w aplikacji Discord). Wybierz **Kopiuj adres obrazu** albo zapisz plik i skopiuj go w Eksploratorze. |
| „Norundria Skins już działa” | Program działa w tle. Kliknij ikonkę przy zegarze, żeby otworzyć menu. |
| „Port 8765 jest zajęty przez inny program” | Zmień `WEB_PORT` w `.env`, np. na `8766`, i uruchom program ponownie. |
| Edytor: „Program nie odpowiada, więc szkic jest tylko w przeglądarce” | Program został zamknięty, ale praca jest bezpieczna w przeglądarce. Uruchom program ponownie: po kilku sekundach szkic sam trafi też na dysk. |
| Edytor: „Nie udało się zapisać szkicu!” | Szkic nie zapisał się ani na dysku, ani w przeglądarce. Nie zamykaj karty. Uruchom program ponownie i sprawdź, czy na dysku jest wolne miejsce. Program próbuje zapisać szkic co kilka sekund. |
| Ostrzeżenie o zniknięciu skinów | Wpisz `:sprawdz` (rozdział 13) i powiadom administratora. Skiny usunięte celowo przez administratora (rozdział 17) nie są zgłaszane. |
| Migracja: „nie działa” przy wielu linkach | Te linki są martwe (np. obrazek usunięty z imgur). Pliki tych NPC zostały bez zmian. Wyślij skiny ręcznie (rozdział 5) i wklej nowe linki w grze. |
| Migracja: „serwer nie odpowiadał” | Serwer z obrazkami (np. imgbb) chwilowo nie odpowiada, ale linki zwykle są dobre. Te pliki zostały bez zmian. Za jakiś czas sprawdź ten folder jeszcze raz (**Narzędzia → Migracja NPC** albo `:migruj`): przeniesione już linki program pominie i spróbuje przenieść resztę. |
| Migracja zmieniła coś nie tak | Zamknij program i przywróć folder z kopii, którą program zrobił przed zmianami (folder z datą w nazwie). Przy świecie kopia ma tylko zmienione pliki: przy wyłączonym serwerze skopiuj je do folderu świata z zastąpieniem. |
| „Świat jest otwarty w grze albo na serwerze” | Wyjdź ze świata do menu gry albo zatrzymaj serwer i spróbuj ponownie. Jeśli gra jest zamknięta, a komunikat wraca, sprawdź w Menedżerze zadań, czy nie działa jeszcze proces Java. |
| Migracja świata: „Nie udało się odczytać fragmentów świata” | Część pliku świata jest uszkodzona albo zapisana sposobem, którego program nie zna (np. kompresja LZ4 z nowszych wersji gry). Jeśli były tam NPC, zostały bez zmian. Lista jest w raporcie (wynik „nie udało się odczytać”). |
| Migracja: „Nie udało się zmienić plików” | Programowi nie udało się zapisać części plików, np. przez brak uprawnień. Te pliki zostały bez zmian, a powód jest w raporcie. Usuń przyczynę i sprawdź folder jeszcze raz. |
| Migracja: nie widać okna wyboru folderu | Okno mogło otworzyć się pod przeglądarką: sprawdź pasek zadań. Możesz też wkleić ścieżkę folderu w pole obok przycisku (w Eksploratorze: prawy przycisk na folderze → **Kopiuj jako ścieżkę**). |
| NPC postawiony z klonu znika albo wraca tam, gdzie go sklonowano | Napraw klony: **Narzędzia → Naprawa klonów** (rozdział 7), a potem postaw NPC jeszcze raz. Ten błąd robi mod RandomPatches (opcja `fix_mc-2025` w pliku `config\randompatches.toml`), więc nowe klony mogą go mieć znowu. Na stałe pomogłoby tylko wyłączenie tej opcji w grze i na serwerze. O tym decyduje administrator. |
| Naprawa klonów: „Nie da się bezpiecznie zmienić” | Program nie rozpoznał budowy tych plików (np. plik jest uszkodzony albo zmieniony ręcznie), więc zostawił je bez zmian. Jeśli taki klon działa w grze, postaw go, zapisz w Mob Clonerze jeszcze raz i sprawdź folder ponownie. |
| Migracja: świata z serwera nie ma na liście | Program widzi tylko pliki na tym komputerze. Pobierz folder świata z serwera i wybierz go przyciskiem **Wybierz folder…** (rozdział 7, „Serwer na hostingu”). |
| Program prosi o klucz, a chcę tylko oglądać | Bez klucza program się nie otworzy. Poproś administratora o klucz (rozdział 17). |
| Galeria prosi tylko o nick („Jeszcze tylko nick”) | Nick zapisuje się przy każdym skinie, więc jest obowiązkowy. Wpisz go i kliknij **Zapisz i otwórz galerię**. |
| Chcę usunąć klucz z komputera (np. oddaję komputer) | W galerii kliknij **Narzędzia → Usuń klucz z tego komputera** (rozdział 3). |
| Aktualizacja: „Program nie uruchomił się ponownie w wersji …” | Pliki są już nowe. Jeśli otwarte jest czarne okno konsoli, zamknij je. Potem uruchom program skrótem „Norundria Skins” i odśwież stronę. |
| Aktualizacja: „Nie udało się sprawdzić…” | Sprawdź internet i kliknij **Sprawdź ponownie**. Przy komunikacie o limicie zapytań spróbuj za godzinę. |
| Aktualizacja: „Program nie może zmieniać plików w folderze…” | Folder programu leży w miejscu, w którym Windows nie pozwala zmieniać plików (np. `Program Files`). Przenieś cały folder np. do `C:\NorundriaSkins` albo zaktualizuj program ręcznie (rozdział 14). |
| Aktualizacja się nie udała i program nie działa | Rozpakuj nową paczkę ręcznie w ten sam folder (rozdział 14). Twoje dane w folderze `data` zostają, a poprzednie pliki programu są w `data\aktualizacja`. |
| Mam skiny pod złym nickiem | Skinów nie da się zmienić (rozdział 12), więc zostaną w tej grupie. |
| Skin moba w grze wygląda na „rozsypany” | Sprawdź, czy NPC ma w grze ten sam model moba co skin w galerii (znaczek pod nazwą skina). Jeśli skin nie ma znaczka, a jego tekstura jest dwa razy szersza niż wyższa, dodaj go jeszcze raz i wybierz model moba z listy **Model** (rozdział 10). Program zapisze go jako kwadrat i da nowy link. |
| Sesje: nie ma powiadomienia po sesji | Program musi działać w tle (ikonka przy zegarze). Powiadomienie przychodzi kilka minut po zamknięciu gry, a gdy gra zostaje włączona, 45 minut po ostatniej wypowiedzi. Raport zrobisz też bez niego, w zakładce **Sesje** (rozdział 18). |
| Sesje: na liście nie ma mojej sesji | Zaznacz **Pokaż też sesje, których nie prowadzę, i ukryte**. Jeśli prowadzisz z innego konta Minecrafta, dopisz jego nick w **Ustawieniach** zakładki **Sesje**. Program widzi tylko logi gry z tego komputera. |
| Pisanie: „W tym Windows nie ma polskiego słownika” | Dodaj w Windows język polski: **Ustawienia → Czas i język → Język** (w Windows 11: **Język i region**) **→ Dodaj język**, a potem uruchom program ponownie. Do tego czasu błędy podkreśla przeglądarka, a niektóre przeglądarki sprawdzają pisownię w internecie. |
| Pancerze: „Tych części program nie liczy” | Zestaw ma rzeczy, których nie ma w cenniku Twojej wersji programu. Jeśli ktoś ułożył go w nowszej wersji, zaktualizuj swoją (rozdział 14). Jeśli wycofano je z systemu, kliknij **Usuń je z zestawu** i zapisz zestaw jeszcze raz. |
| Pancerze: „Ten zestaw ma już nowszą wersję” | Zestaw zmienił się w innym oknie albo na innym komputerze. Otwórz go z listy jeszcze raz. Swoje zmiany możesz wcześniej zapisać osobno przyciskiem **Klonuj**. |
| Galeria pokazuje skin na złym modelu | Program źle rozpoznał model. Na stronie skina wybierz właściwy w **Pokaż na modelu** (rozdział 9). W grze liczy się tylko model ustawiony u NPC. |

---

## 16. Słowniczek

| Słowo | Znaczenie |
|---|---|
| **GitHub** | serwis internetowy, w którym przechowywane są skiny |
| **Repozytorium (repo)** | „folder” na GitHubie, w którym leżą wszystkie skiny |
| **Klucz dostępu (token)** | coś jak hasło dla programu. Pozwala dodawać skiny. Każda osoba ma własny |
| **Nick** | Twoja nazwa w programie. Zapisuje się przy każdym dodanym skinie i jest widoczna publicznie. Galeria grupuje po niej skiny |
| **Plik konta** | `data\konto.bin`: Twój klucz i nick, zaszyfrowane kontem Windows. Działa tylko na tym komputerze i na Twoim koncie |
| **Ekran powitalny** | strona z prośbą o klucz i nick, którą galeria pokazuje, dopóki ich nie wpiszesz |
| **Link stały** | link przypięty do konkretnej wersji repozytorium. Program daje taki domyślnie. Działa zawsze, nawet gdyby ktoś usunął albo podmienił plik |
| **Link raw** | krótszy link do pliku z obrazkiem w obecnej wersji repozytorium (ustawienie `LINK_STYLE=raw`) |
| **Strażnik** | automat na GitHubie, który przywraca usunięte skiny |
| **Ikonka przy zegarze** | mała ikonka programu w prawym dolnym rogu ekranu (obszar powiadomień paska zadań). Czasem jest schowana pod strzałką **^** |
| **Mob Cloner** | narzędzie CustomNPC do zapisywania NPC jako „klonów” w plikach |
| **RandomPatches** | mod z poprawkami błędów gry. Jego opcja `fix_mc-2025` sprawia, że NPC postawiony z klonu znika (rozdział 7) |
| **Warstwa zewnętrzna** | druga warstwa skina: kaptur, kurtka, rękawy, nogawki |
| **Model klasyczny / smukły** | szerokość rąk postaci: 4 piksele (Steve) albo 3 piksele (Alex) |
| **Model moba** | kształt NPC w CustomNPC, np. świnia albo pająk. Skin moba pasuje tylko do swojego modelu (rozdział 10) |
| **Skin HD** | skin z większą liczbą pikseli niż 64×64, np. 128×128. W grze postać ma ten sam rozmiar, ale drobniejsze szczegóły |
| **Log gry** | plik, w którym Minecraft sam zapisuje m.in. cały czat. Zakładki **Sesje** i **Pisanie** tylko go czytają (rozdziały 18 i 19) |
| **Webhook** | adres, przez który program może wysłać wiadomość na kanał Discorda (rozdział 18) |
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
6. Przekaż klucz tej osobie prywatnie, nie na publicznym kanale. Wpisze go na ekranie powitalnym galerii (rozdział 2).

Program sprawdza każdy wpisany klucz. Gdy klucz nie zaczyna się od `github_pat_` (klucz klasyczny działa we wszystkich Twoich repozytoriach) albo pozwala zmieniać repozytorium z kodem programu `Norundria_skins_system`, program pokazuje ostrzeżenie. Taki klucz działa, ale lepiej od razu wystawić nowy według kroków powyżej, a stary usunąć.

W historii repozytorium skinów zobaczysz czasem pusty commit „Sprawdzenie strażnika: program zauważył brakujące albo zmienione skiny”. To program, który zauważył brak skina, od razu uruchomił strażnika. Taki commit niczego nie zmienia w plikach.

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

---

## 18. Raporty z sesji RP

Ten rozdział jest dla osób, które prowadzą sesje. Minecraft zapisuje czat w plikach na Twoim komputerze. Program je czyta, znajduje sesje, które prowadzisz, i układa raport z tej, którą wybierzesz: uczestników, NPC, nagrody i straty. Opis akcji pisze AI albo Ty. Zostaje sprawdzić całość i wkleić ją na Discordzie.

> **Nie widzisz zakładki „Sesje”?** Na razie sama pojawia się tylko u właściciela repozytorium ze skinami. Żeby ją włączyć u siebie, wpisz w pliku `.env` linię `SESSION_REPORTS=true` (rozdział 3) i uruchom program ponownie.

### Raport krok po kroku

1. Poprowadź sesję, rozdaj punkty jak zwykle i zamknij grę. Jeśli program działa w tle, po kilku minutach zobaczysz powiadomienie **Sesja skończona**: kliknij je, a otworzy się raport. Możesz też wejść w galerii w zakładkę **Sesje** i kliknąć **Zrób raport** przy najnowszej sesji.
2. Sprawdź to, co program wpisał z logów. Kliknij imię, żeby je poprawić albo przenieść osobę między uczestnikami a NPC. **×** usuwa ją z raportu, a **+ Dodaj** dopisuje nową. Nagrody i straty poprawiasz jak zwykły tekst.
3. Kliknij **Napisz opis z AI** albo napisz opis samodzielnie.
4. Przeczytaj opis i popraw go w tym samym polu. Obok masz całą rozmowę z sesji, a pod przyciskiem **Podgląd raportu** to, co zobaczą inni na Discordzie.
5. Kliknij **Kopiuj raport** i wklej go na kanale (**Ctrl+V**). Długi raport program dzieli na części, które mieszczą się w jednej wiadomości: kopiuj je po kolei.

Zmiany zapisują się same, więc do raportu możesz wrócić później. Raport powstaje zawsze z jednej sesji, tej, którą otworzysz.

### Skąd program to wie

- **Tytuł** wpisuje się sam z opisu w komendzie `/punkty dodaj nick ilość opis`, ale tylko wtedy, gdy serwer pokazuje ten opis na czacie razem z „Dodałeś… punktów”: samych wpisanych komend Minecraft nie zapisuje. Bez tytułu z gry raport dostanie ten od AI. Możesz też wpisać własny, a wyczyszczone pole wraca do tytułu z gry.
- **Uczestnicy** to postacie graczy, które w tej sesji mówiły albo walczyły, i gracze, którym przyznajesz punkty. Poprawione imię program zapamiętuje dla tej postaci także w innych sesjach.
- **NPC** to postacie, którymi mówi narrator, i przeciwnicy z walki.
- **Postać w masce** nazywa się w raporcie „Zamaskowany”, żeby nie zdradzić, kto to był. Imię możesz wpisać, klikając ją.
- **Nagrody i straty** to punkty i przedmioty, które przekazujesz graczom albo od nich dostajesz.
- **Walka** jest skrócona do kilku zdań: kto walczył, kto był ranny i kto padł.
- **Nieznany język:** gdy ktoś mówi językiem, którego Twoja postać nie zna, gra pokazuje losowe znaki. W zapisie jest wtedy tylko informacja, że ta osoba mówi coś w nieznanym języku.
- **Wiadomości prywatne i rozmowy poza fabułą (OOC)** program pomija: nie ma ich ani na stronie, ani w tym, co dostaje AI.

### Opis pisany przez AI

Potrzebny jest własny klucz jednej z dwóch firm. Zakładasz go raz: przy pierwszym kliknięciu **Napisz opis z AI** program pokaże, gdzie go wziąć i gdzie wkleić.

| | Gemini od Google | Claude od Anthropic |
|---|---|---|
| Koszt | za darmo, z dziennym limitem | płatny: od ok. 0,01 $ do 0,20 $ za opis, zależnie od modelu i długości sesji |
| Skąd klucz | na [aistudio.google.com/apikey](https://aistudio.google.com/apikey) kliknij **Create API key** | na [platform.claude.com/spending/billing](https://platform.claude.com/spending/billing) doładuj konto przyciskiem **Buy credits** (najmniej za 5 $), a potem na [platform.claude.com/keys/api-keys](https://platform.claude.com/keys/api-keys) kliknij **Create key** |
| Co firma robi z tekstem | według regulaminu teksty osób z Unii Europejskiej nie służą do ulepszania jej produktów; klucz jest dla osób, które mają co najmniej 18 lat | według zasad teksty nie służą do uczenia modeli i znikają w ciągu 30 dni, a dłużej zostają tylko te, które naruszają zasady |

- Do wybranej firmy trafia zapis tylko tej sesji, z której robisz opis: z imionami postaci zamiast nicków i bez rozmów poza fabułą.
- **Zmień model** (obok przycisków) pozwala wybrać, który model pisze. Na początku jest to **Gemini Helium**. Od Google na liście są tylko modele darmowe.
- Darmowy model bywa przeciążony, a jego dzienny limit może się skończyć. Program sam prosi wtedy inny darmowy model Google, a obok przycisków pokazuje, który napisał opis i dlaczego. Płatnego nie włączy bez Ciebie. Limity odnawiają się rano, około 9:00.
- Chcesz coś zmienić? Wpisz to w polu **Uwagi dla AI**, np. „krócej, podkreśl rozmowę z kapitanem”, i kliknij **Napisz jeszcze raz**. Poprzedni opis wróci przyciskiem **Przywróć poprzedni opis**.
- Pod nagrodami AI może podpowiedzieć coś, o czym była mowa tylko w rozmowie, np. obiecaną zapłatę. Do raportu trafi to dopiero po kliknięciu **Dodaj**.
- **Bez klucza też się da:** **Kopiuj polecenie** kopiuje tekst do wklejenia w dowolnym czacie z AI. Odpowiedź wklejasz z powrotem w raporcie.

> ⚠️ AI czasem coś pomyli albo pominie. Zawsze przeczytaj opis, zanim wyślesz raport.

### Gdy sesja jest rozbita albo ma za dużo

Jedna sesja może leżeć w kilku logach, bo ktoś stracił połączenie, gra się zamknęła albo minęła północ. Program sam skleja takie części. Gdy się pomyli, popraw go:

| Sytuacja | Co zrobić |
|---|---|
| Sesja miała długą przerwę albo dokończyliście ją innego dnia | **Połącz z inną sesją** u góry raportu, a potem **Połącz** przy właściwej |
| Na początku albo na końcu jest rozmowa, która nie należy do sesji | kliknij linię w rozmowie i wybierz **Zacznij raport od tej linii** albo **Zakończ raport na tej linii** |
| W jednym raporcie są dwie różne sesje | przy przerwie w rozmowie kliknij **Rozdziel tutaj na dwie sesje** |
| To nie była sesja | **To nie sesja** ukrywa ją na liście |

Niczego przy tym nie tracisz: odcięta część staje się osobną sesją i dołączysz ją z powrotem przyciskiem **Połącz z inną sesją**, a ukryta wraca po zaznaczeniu na liście **Pokaż też sesje, których nie prowadzę, i ukryte**.

### Ustawienia sesji

Przycisk **Ustawienia** jest u góry zakładki **Sesje**:

- **Model AI:** który model pisze opisy. Pod listą dodasz klucz drugiej firmy albo usuniesz ten, którego już nie chcesz używać.
- **Po każdej sesji sam napisz szkic** (na początku wyłączone): po skończonej sesji program od razu wysyła jej zapis do AI, więc z powiadomienia otwierasz gotowy szkic. Z modelem Claude każdy taki szkic kosztuje.
- **Jak ma pisać?** Uwagi, które AI dostaje przy każdej sesji.
- **Powiadom, gdy sesja się skończy** (na początku włączone).
- **Wysyłanie na Discorda:** jeśli kanał ma webhook, wklej tu jego adres, a przy raporcie pojawi się przycisk **Wyślij na Discorda**. Webhook tworzy się na Discordzie: **Edytuj kanał → Integracje → Webhooki**. Kto zna ten adres, może pisać na kanale, więc nikomu go nie podawaj.
- **Inne konta, z których prowadzisz sesje:** ich nicki, oddzielone przecinkami.

Na Discorda nic nie trafia bez Twojego kliknięcia.

### Gdzie to się zapisuje

Raporty i poprawki są w folderze `data\sesje`. Klucze AI, adres webhooka i ustawienia sesji są w pliku `data\sesje.bin`, zaszyfrowanym tak samo jak klucz do skinów (rozdział 3). **Usuń klucz z tego komputera** w Narzędziach usuwa też klucze AI i adres webhooka.

Logów gry program nie zmienia i nie kopiuje. Gdy stare logi znikną z komputera, zaczęte i gotowe raporty zostają: znajdziesz je na dole listy sesji.

> **Zanim włączysz tę zakładkę innym osobom:** regulamin Google wymaga płatnego planu Gemini, gdy program z niego korzystający udostępnia się innym w Unii Europejskiej. Bez klucza wszystko poza pisaniem opisu działa tak samo, a opis przygotuje **Kopiuj polecenie**.

---

## 19. Pisanie na czat

Zakładka **Pisanie** w galerii to miejsce na kwestie i narrację, zanim wkleisz je do gry. Program podkreśla literówki, brakujące przecinki i słowa w złej formie, podpowiada poprawki i dzieli długi tekst na wiadomości, które mieszczą się na czacie.

### Krok po kroku

1. Otwórz w galerii zakładkę **Pisanie** i pisz. Czynności oddzielaj gwiazdkami jak w grze, np. `Dobrze. *kiwa głową* Ruszajmy.`
2. Błędy podkreślają się same: na czerwono słowa, których nie ma, a na żółto miejsca, w których chyba brakuje przecinka albo pasuje inna forma. Kliknij podkreślone słowo i wybierz poprawkę. Z klawiatury: **Ctrl+Spacja** otwiera podpowiedzi do ostatniego błędu przed kursorem, strzałki wybierają, a **Enter** wstawia.
3. Naciśnij **Ctrl+A** i **Ctrl+C**, a w grze otwórz czat i wklej tekst klawiszami **Ctrl+V**. Gdy bloczków jest kilka, do następnego przechodzi **Tab**.
4. **Wyczyść** opróżnia wszystkie bloczki naraz. Jeśli to pomyłka, **Ctrl+Z** przywraca tekst.

### Bloczki

Jeden bloczek to jedna wiadomość: najwyżej 256 znaków razem z komendą, bo tyle mieści czat. Licznik jest w rogu bloczka.

- Gdy brakuje miejsca, tekst sam przechodzi do następnego bloczka i piszesz dalej.
- Komendę, np. `/nar 25` albo `/me`, wpisz na początku. Dalszy ciąg w następnym bloczku zaczyna się od tej samej komendy.
- Przerwana czynność dostaje gwiazdkę na końcu bloczka i na początku następnego.
- **Enter** zaczyna nową wiadomość, a **Backspace** na początku bloczka dołącza go do poprzedniego.

### Żółte podpowiedzi

Program ocenia całe zdanie, więc żółte podkreślenie pojawia się na końcu zdania albo po krótkiej przerwie w pisaniu.

- **Brakujący przecinek**, np. „Wiem że kłamiesz”. Podkreślone jest słowo, za którym powinien stać.
- **Inna forma słowa**, np. „*wstaje i ruszą do drzwi*”. Takie słowo istnieje, ale tu pasuje „rusza”. Program widzi przede wszystkim pomylone ogonki. Inną złą odmianę, np. „Karczmarz przynoszą”, często przeoczy, bo mówi o niej tylko wtedy, gdy jest prawie pewny.

To domysły, a nie reguły: na próbnych tekstach w stylu RP program znalazł 82% brakujących przecinków i wszystkie pomylone ogonki, a dobrego tekstu czepił się 2 razy na prawie 3 tysiące słów. Zbędnych przecinków nie szuka. Jeśli podpowiedź jest zła, zostaw tekst bez zmian, bo podkreślenia i tak się nie kopiują.

### Które słowa program zna

- **Zwykłe polskie słowa:** sprawdza je korektor wbudowany w Windows.
- **Imiona i nazwy:** imiona postaci i nazwy, które często padają w fabule, program bierze z logów gry na tym komputerze (tylko je czyta), także w odmianie. Pisz je wielką literą.
- **Twój słownik:** dobre słowo, które jest podkreślone na czerwono, kliknij i wybierz **Dodaj … do słownika**. Program zapamięta je razem z odmianą. Słownik jest pod bloczkami, a kliknięcie słowa usuwa je z niego.

> **Tekst nigdzie się nie zapisuje i nie wychodzi z Twojego komputera.** Znika, gdy odświeżysz albo zamkniesz stronę. Na dysku zostają tylko słowa dodane do słownika (plik `data\slownik.txt`).

---

## 20. Zestawy pancerzy NPC

Zakładka **Pancerze** w galerii liczy punkty, cenę i wagę pancerza według „Cennika 3.0”. Wybierasz, co NPC ma na sobie, a program podaje liczby do wklejenia w grze.

### Krok po kroku

1. Kliknij miejsce na postaci, np. **G. głowa**. Po prawej pojawi się lista przedmiotów, które można tam założyć.
2. Przy przedmiocie kliknij jakość: od **Beznadziejnej** do **Unikatu**. Na przyciskach są punkty cięte/kolne/obuchowe, a pod nimi cena w arjonach (₳). **Zdejmij** opróżnia miejsce.
3. Rzeczy na ręce, dłonie, nogi i stopy zakładają się i schodzą od razu po obu stronach. Drugie miejsce ma wtedy przerywaną ramkę. Jeśli strony mają się różnić, odznacz **Obie strony naraz** nad listą.
4. Chcesz mocniejszą albo słabszą wersję całego zestawu? Przyciski **▲ Wyższa** i **▼ Niższa** obok głowy zmieniają jakość wszystkich części naraz o jeden stopień. Część, która ma już skrajną jakość, przy niej zostaje.
5. Pomyłkę wycofa **↶ Cofnij** obok nazwy albo **Ctrl+Z**. **Ctrl+Y** przywraca to, co się cofnęło.
6. Liczby na dole zmieniają się od razu. **Kopiuj** daje całą linijkę, np. `34/26/32 27/18/13 30/20/16 30/20/16 18/12/18 18/12/18`. Kolejne trójki to: głowa, tułów, lewa ręka, prawa ręka, lewa noga, prawa noga. Obok widać **wagę** i **cenę** całego zestawu.
7. Postać ma specjalizację **Chodząca twierdza**? Kliknij jej poziom (1–4) obok liczb. Każdy dodaje 15% do punktów pancerza, więc czwarty daje 60%. **Kopiuj** bierze wtedy powiększone liczby.
8. Jeśli chcesz wrócić do zestawu później, wpisz nazwę i kliknij **Zapisz**. Obok nazwy możesz dodać etykiety, np. `Straż, Brama`: łatwiej go potem znajdziesz.

### Szablony

Nie musisz układać zestawu od zera. Na liście po lewej jest osiem szablonów, od najlżejszego i najtańszego do najcięższego, a wszystko w nich ma jakość standardową:

| Szablon | Co ma na sobie |
|---|---|
| Bandyta | kirys skórzany na przeszywanicy, bez hełmu |
| Zwiadowca | cała zbroja skórzana |
| Łucznik | łebka, kolcza kamizelka na przeszywanicy i skórzane naręczaki |
| Piechur | hełm stożkowy, kolczuga na przeszywanicy, a na nogach skóra |
| Strażnik miejski | kapalin z kapturem kolczym, brygantyna na przeszywanicy, a na rękach i nogach skóra |
| Najemnik | barbuta i zbroja brygantynowa, a pod nią kolcza kamizelka |
| Rycerz | armet i cała zbroja płytowa, a pod nią kolczuga |
| Rycerz zakonny | hełm garnczkowy, kirys i naręczaki na długiej kolczej tunice, a na nogach kolcze nogawice |

Kliknij szablon, a liczby na dole są od razu gotowe do skopiowania. Możesz go też potraktować jako początek własnego zestawu: zmień jakość albo części, kliknij **Klonuj**, wpisz nazwę i kliknij **Zapisz**. Sam szablon zostaje wtedy bez zmian.

### Miejsca na postaci

**P.** i **L.** to prawa i lewa strona postaci. Postać stoi przodem do Ciebie, więc jej prawa strona jest po lewej stronie ekranu. **G.**, **Ś.** i **D.** to górna, środkowa i dolna warstwa: górna jest na wierzchu, a dolna przy ciele.

| Miejsce | Co się tam zakłada |
|---|---|
| G. głowa | hełm |
| D. głowa | kaptur kolczy albo czepiec pikowany |
| G. tors | kirys, brygantyna albo kirys skórzany |
| Ś. tors | kolcza kamizelka, kolczuga albo kolcza tunika |
| D. tors | kamizelka przeszywana, przeszywanica albo tunika przeszywana |
| Ręka i dłoń | naręczak i rękawica, osobno na każdą stronę |
| Noga i stopa | bigwant i trzewik, osobno na każdą stronę |
| Spodnie | nogawice kolcze albo pikowane, jedne na obie nogi |

Miejsca stoją tak jak na ekwipunku w grze. Spodni tam nie ma, ale są w cenniku, więc mają pole między stopami.

### Jak program liczy

- Punkty wszystkich przedmiotów, które chronią daną część ciała, dodają się. Niektóre chronią kilka naraz, np. kolcza tunika: tors, ręce i nogi. Widać to przy nazwie przedmiotu na liście. Rękawica liczy się do ręki, a trzewik do nogi.
- Gra przyjmuje tylko całe liczby, więc gotowa suma jest zaokrąglona **w dół**. Dokładna suma stoi pod spodem małymi cyframi.
- **Chodząca twierdza** powiększa dokładną sumę, a w dół zaokrągla się dopiero wynik. Pod spodem zostaje wtedy suma bez specjalizacji. Cena i waga się nie zmieniają. Poziom nie zapisuje się w zestawie: gdy otworzysz inny zestaw albo odświeżysz stronę, wraca do 0.
- **Cena** to suma cen wszystkich rzeczy na postaci, w arjonach (₳). Cena każdej z nich stoi przy jej miejscu.
- **Waga** to suma wag tych rzeczy. Od jakości dobrej wzwyż są w cenniku lżejsze.
- Naręczaki, rękawice, bigwanty i trzewiki są w cenniku na sztuki, więc para kosztuje i waży dwa razy tyle. Spodnie i ubrania z rękawami albo nogawkami liczą się raz.
- Ceny i wagi nie wkleja się do gry, dlatego **Kopiuj** ich nie bierze.

### Zapisane zestawy

Lista zestawów jest po lewej: najpierw Twoje, potem szablony, a pod nimi zestawy innych osób.

- **Zestawy są wspólne.** Każdy, kto ma ten program, widzi je razem z Twoim nickiem.
- **Zmienić albo usunąć** zestaw może tylko jego autor. Usuwa go **×** przy nazwie.
- **Klonuj** robi z otwartego zestawu osobną kopię. Tak przerobisz cudzy zestaw albo zrobisz podobny do własnego.
- **Szukaj zestawu** nad listą sprawdza nazwy, nicki i etykiety. Polskie znaki i wielkość liter nie mają znaczenia.
- **Etykiety** oddzielasz przecinkami, a w jednym zestawie może ich być najwyżej 8. Kliknij etykietę nad listą, żeby zostały na niej tylko zestawy, które ją mają. Drugie kliknięcie pokazuje znowu wszystkie.
- **Starsze wersje** pod nazwą to daty poprzednich zapisów zestawu (najwyżej 50 ostatnich). Kliknij datę, a tamta wersja pokaże się na postaci. Chcesz do niej wrócić? Kliknij **Zapisz**. W cudzym zestawie zamiast tego kliknij **Klonuj**.
- Zestaw pamięta **części i ich jakość, a nie liczby**. Gdy zmienią się punkty albo ceny w cenniku, po aktualizacji programu wszystkie zestawy same pokażą nowe.
- Niezapisane zmiany przetrwają odświeżenie strony i zamknięcie przeglądarki, ale nie da się ich już wtedy cofnąć przyciskiem **↶ Cofnij**. Zanim otworzysz inny zestaw, program zapyta, czy je porzucić.

> **Zestawy są publiczne, tak jak skiny.** Leżą w tym samym miejscu na GitHubie, a ich poprzednie i usunięte wersje zostają tam na zawsze. Nie zdradzaj więc w nazwach i etykietach niczego, o czym gracze nie powinni wiedzieć.
