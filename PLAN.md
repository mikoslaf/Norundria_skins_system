# Norundria Skins — plan projektu

> **Status:** Fazy 1–7, skrót klawiszowy, migracja świata, edytor HD z autozapisem, grupy osób w galerii, konto na komputerze, migracja w galerii, aktualizacja programu z galerii, naprawa klonów, przebarwianie w edytorze, zamykanie programu z galerii, zakładka „Poradnik”, zabezpieczenia z przeglądu bezpieczeństwa, nick wpisywany raz, skiny mobów, raporty z sesji RP, pisanie na czat (z podpowiedziami do całych zdań) i zestawy pancerzy NPC zbudowane; pierwsze wydanie (1.0.0) opublikowane; test w grze (Faza 0) i pierwszy opis od prawdziwego Claude czekają na właściciela · **Wersja planu:** 1.21 · **Data:** 2026-12-28
> **Repozytorium skinów:** [mikoslaf/Norundria_skins](https://github.com/mikoslaf/Norundria_skins)
> **Powiązane pliki:** [PORADNIK.md](PORADNIK.md) (dla użytkowników) · [.env.example](.env.example) (wzór ustawień)

Ten dokument opisuje, **co** budujemy, **jak** to działa i **w jakiej kolejności** powstaje. Otwarte pytania są w [rozdziale 18](#18-decyzje-i-otwarte-pytania).

## Co się zmieniło w wersji 1.21 (zestawy pancerzy NPC, wydanie programu 1.2.0)

| Temat | Jak jest zbudowane |
|---|---|
| Cel | zakładka „Pancerze”: na postaci wybiera się przedmioty i ich jakość, a program na bieżąco liczy linijkę do gry, np. `34/26/32 27/18/13 30/20/16 30/20/16 18/12/18 18/12/18`, oraz cenę i wagę zestawu. Kolejność stref: głowa, tułów, lewa ręka, prawa ręka, lewa noga, prawa noga, a w każdej punkty cięte/kolne/obuchowe. Zapisane zestawy widzą wszyscy |
| Dane | `web/static/armour.json`: 35 przedmiotów z „Cennika 3.0” (zakładka „Pancerze”) w 6 jakościach, a przy każdej punkty, cena i waga. Przepisane skryptem z pliku właściciela i porównane z nim liczba po liczbie. Zastąpiły przedmioty z dokumentu „NorundiaRP: System Walki” (decyzja właściciela, 2026-12-28). Przy każdym jest, gdzie się go zakłada (`fits`) i co chroni (`covers`). Gdy zmienią się wartości w systemie, zmienia się tylko ten plik |
| Miejsca | 14. Trzynaście jest ze zrzutu ekranu właściciela z gry i stoi w tym samym układzie: głowa G. i D., tors G., Ś. i D., a po obu stronach dłoń, ręka, noga i stopa. Czternaste to spodnie: na zrzucie ich nie ma, ale cennik ma dwie rzeczy „Chroni: Spodnie”, więc dostały wolne pole między stopami. W oknie węższym niż ok. 620 px dłonie schodzą pod ręce |
| Zasady | punkty wszystkich warstw się dodają. Ubranie z rękawami albo nogawkami daje pełne punkty każdej stronie, a spodnie obu nogom. Rękawica liczy się do ręki, a trzewik do nogi, bo gra ma tylko sześć stref |
| Obie strony naraz | pole wyboru nad listą przy rękach, dłoniach, nogach i stopach (prośba właściciela, 2026-12-28). Zakładanie i zdejmowanie działa wtedy po obu stronach, a drugie miejsce ma przerywaną ramkę. Włączone od początku, bo zwykle obie strony są takie same; ostatni wybór pamięta przeglądarka |
| Jakość całego zestawu | „▲ Wyższa” i „▼ Niższa” obok głowy zmieniają jakość każdej części o jeden stopień (prośba właściciela, 2026-12-28), także tych, których ta wersja programu nie zna. Część ze skrajną jakością przy niej zostaje, więc po dojściu do końca skali różnice między częściami się zmniejszają |
| Cofanie | „↶ Cofnij”, Ctrl+Z i Ctrl+Y (prośba właściciela, 2026-12-28), do 500 kroków: ta sama klasa `History`, co w zakładce „Pisanie”. Cofa się nazwę, etykiety i części, a nie sam zapis: poprzedni stan trzeba zapisać jako następną wersję. Litery wpisane po kolei w jednym polu to jeden krok, a gdy kursor jest w polu tekstowym, Ctrl+Z zostaje przeglądarce. Cofnięte „Klonuj” wraca do oryginału z jego numerem wersji, więc pomyłka nie kończy się duplikatem na wspólnej liście. Kroki przetrwają zmianę zakładki, ale nie odświeżenie strony ani otwarcie innego zestawu |
| Szukanie i etykiety | pole nad listą i przyciski z etykietami (prośba właściciela, 2026-12-28). Każde wpisane słowo musi być w nazwie, nicku albo etykietach; wielkość liter i polskie znaki nie mają znaczenia, więc „Straż” i „straz” to jedna etykieta. Najwyżej 8 etykiet po 30 znaków, w pliku zestawu, więc nadaje je autor. Gdy zapisany zestaw nie pasuje do filtra, filtr znika, żeby było go widać |
| Starsze wersje | daty zapisów otwartego zestawu, najwyżej 50 (prośba właściciela, 2026-12-28). Treść starszych plików program pobiera dopiero po kliknięciu. Wybrana wersja pokazuje się na postaci jak zwykła zmiana: można ją cofnąć, a wraca dopiero po „Zapisz”, jako następna wersja w nowym pliku. Cudze wersje można obejrzeć i sklonować |
| Cena i waga | sumy wszystkich części zestawu obok linijki do gry (prośby właściciela, 2026-12-28); nie kopiują się razem z nią. Cena w arjonach (₳) stoi też przy każdej jakości na liście i przy każdej rzeczy na postaci. Naręczaki, rękawice, bigwanty i trzewiki są w cenniku na sztuki (naręczak waży 4 kg, a w poprzednim dokumencie para ważyła 8), więc para liczy się podwójnie. Spodnie i ubrania liczą się raz |
| Szablony | osiem gotowych zestawów na liście, w całości w jakości standardowej (prośba właściciela, 2026-12-28): Bandyta, Zwiadowca, Łucznik, Piechur, Strażnik miejski, Najemnik, Rycerz, Rycerz zakonny. Są w programie, a nie w repozytorium skinów, więc nikt ich nie zmieni ani nie usunie; własna wersja powstaje przez „Klonuj”, tak jak z cudzego zestawu. Każdy chroni wszystkie sześć stref, tak jak większość NPC w logach. Waga i cena rosną razem, od 12 kg i 300 ₳ do 56 kg i 2217 ₳, a po drodze są wszystkie typy opancerzenia z „Systemu Walki” (lekki, średni, ciężki i bardzo ciężki), jeśli liczyć kilogram jako punkt obciążenia. W `armour.json` szablon to nazwa i lista przedmiotów: miejsce wynika z przedmiotu, a rzeczy na ręce i nogi trafiają na obie strony |
| Zaokrąglanie | punkty, ceny i wagi dodają się dokładnie (tysięczne jako liczby całkowite). W dół zaokrągla się tylko punkty, dopiero sumę strefy, bo gra przyjmuje całe liczby. Dokładna suma stoi pod spodem |
| Chodząca twierdza | przełącznik 0–4 na dolnym pasku, przed „Kopiuj” (prośba właściciela, 2026-12-28): każdy poziom tej specjalizacji dodaje 15% do punktów pancerza, więc czwarty 60%. Powiększa dokładną sumę strefy, a w dół zaokrągla się dopiero wynik. Pod spodem zostaje suma bez specjalizacji, a cena i waga się nie zmieniają. To cecha postaci, a nie zestawu: nie trafia do pliku, do kroków cofania ani do pamięci przeglądarki. Każdy otwarty zestaw zaczyna od 0, żeby nikt nie skopiował powiększonych liczb przez pomyłkę |
| Zapis | `armour.py`: plik JSON w repozytorium skinów (5.6). Są w nim tylko części i jakość, nigdy liczby, więc po zmianie wartości w systemie stare zestawy policzą się po nowemu |
| Zmiana i usunięcie | repozytorium pozwala tylko dodawać, więc każdy zapis to następna wersja w nowym pliku i liczy się najwyższa, a usunięcie to wersja z polem `removed`. Numer wersji zajęty przez kogoś szybszego odrzuca GitHub (422), więc nic się nie nadpisze: strona proponuje wtedy „Klonuj” |
| Kto co może | widzą i klonują wszyscy, zmienia i usuwa autor. Autora rozpoznaje nick, więc to porządek w programie, a nie zabezpieczenie: poprzednie wersje i tak zostają w repozytorium |
| Nieznane części | z zestawu sprzed cennika albo z nowszej wersji programu: strona wypisuje to, czego nie ma w cenniku albo co nie ma już swojego miejsca, i tego nie liczy. Przy zapisie takie części zostają, dopóki ktoś nie kliknie „Usuń je z zestawu”. Rzecz, która zmieniła tylko nazwę (np. Naręczaki na Naręczak), ma ten sam identyfikator, więc w starym zestawie jest dalej na swoim miejscu |
| Strona | `js/armour-set.js` (miejsca, zasady, liczenie, bez DOM) i `js/armour.js` (widok). Niezapisany zestaw jest w `localStorage`, więc przetrwa odświeżenie strony. Zaznaczenie liczb myszą kopiuje same liczby, bo podpisy są w `::before` i `::after` |
| Strażnik | zna nazwy nowych plików (`VALID`). Szablon trzeba wgrać do repozytorium skinów (`tools/setup_skins_repo.py`): do tego czasu każdy zapisany zestaw dopisuje się do zgłoszenia „Nietypowe pliki w skins/”. Zestawy działają także bez tego |
| Starsze programy | pomijają te pliki, bo czytają z `skins/` tylko PNG i znaczniki ukrycia |
| Wydanie | program 1.2.0. Wchodzą w nim też „Sesje” (1.18) i „Pisanie” (1.19 i 1.20), bo powstały po wydaniu 1.1.0 |
| Testy | `tests/test_armour.py`, `tests/test_guard.py`, Node (`tests/js/armour.test.mjs`) i Edge (rozdział 15) |

## Co się zmieniło w wersji 1.20 (przecinki i formy słów)

| Temat | Jak jest zbudowane |
|---|---|
| Cel | zakładka „Pisanie” zauważa też to, czego nie widać w pojedynczych słowach: brakujący przecinek („Wiem że kłamiesz”) i słowo, które istnieje, ale tu nie pasuje („wstaje i ruszą do drzwi”). Te miejsca są podkreślone na żółto, a literówki, jak dotąd, na czerwono |
| Bez internetu | wszystko liczy się na komputerze użytkownika (`norundria_skins/grammar/`), bez nowych bibliotek. Pliki zajmują 4,4 MB (paczka rośnie z 1,1 do 4,6 MB), wczytują się przy pierwszym zdaniu w 0,2 s i zajmują kilkanaście MB pamięci. Zwykła wiadomość sprawdza się w około 5 ms |
| Słownik form | `lexicon.py` czyta słownik Morfologik (ponad 4 mln form, licencja BSD) prosto z pliku, bez rozpakowywania. Mówi, czym jest słowo: część mowy, liczba, przypadek, rodzaj, osoba. Obok leżą dwie listy policzone z tekstów: których znaczeń naprawdę się używa („boi” to „bać się”, a nie „boja”) i jakie formy warto ze sobą porównywać |
| Modele | `model.py`: trzy sumy wag, osobno dla przecinków, pomylonych ogonków („ruszą” i „rusza”) i odmiany („karczma” i „karczmy”). Waga należy do kawałka otoczenia, np. do dwóch słów przy luce, najbliższego czasownika albo przyimka |
| Nauka | `tools/train_grammar.py`: 426 książek z domeny publicznej (Wolne Lektury) i 140 tys. polskich zdań z Tatoeba, razem 13,6 mln słów, około 6 minut. Dialogi i zdania w czasie teraźniejszym liczą się mocniej, bo tak pisze się w grze. **Logi z gry nie biorą udziału w nauce** |
| Wyniki | na 2873 słowach zmyślonych kwestii i opisów w stylu RP: 82% brakujących przecinków, 12 z 12 pomylonych ogonków i 18 z 57 innych złych form, a na dobrej wersji tych samych tekstów 2 pomyłki. Na tekstach odłożonych przed nauką: przecinki 65–84% (5–7 pomyłek na 1000 słów, bo książki mają też dawną interpunkcję), ogonki 78–86% (0,4–0,6), odmiana 24–40% (0,2–0,5) |
| Pewność | progi `COMMA_FROM`, `LOOKALIKE_FROM` i `INFLECTION_FROM` są tak dobrane, żeby program rzadko czepiał się dobrego tekstu. Dlatego o złej odmianie mówi tylko wtedy, gdy jest prawie pewny, a słów z dwoma znaczeniami („ostrzy”) nie rusza |
| Strona | zdanie idzie do sprawdzenia, gdy kończy je znak albo gwiazdka, a to, które się pisze, po 0,8 s przerwy. Zdanie, które przeszło do następnego bloczka, sprawdza się w całości. Podpowiedzi zostają w niezmienionej części zdania, więc podkreślenia nie migają. Gdy w jednym miejscu jest i literówka, i podpowiedź do zdania, widać literówkę |
| Odrzucone | LanguageTool na komputerze: wymaga Javy 17 i 250 MB plików, zajmował do 900 MB pamięci, a „ruszą” zamiast „rusza” nie zauważył. Jego publiczny serwer albo AI: tekst wychodziłby z komputera przy każdym zdaniu |
| Granice | nie szuka zbędnych przecinków, złego szyku ani powtórzeń. Nie widzi większości błędów odmiany i przecinków, przy których decyduje sens, a nie budowa zdania |
| Testy | `tests/test_grammar.py` z 244 wierszami zmyślonych zdań (`tests/rp_sentences.txt`; pilnują, żeby skuteczność nie spadła), Node, Edge (rozdział 15) i prawdziwe logi właściciela, bez wypisywania treści |

## Co się zmieniło w wersji 1.19 (pisanie na czat)

| Temat | Jak jest zbudowane |
|---|---|
| Cel | zakładka „Pisanie”: miejsce na kwestie i narrację, zanim trafią do gry (Ctrl+A, Ctrl+C, a na czacie Ctrl+V). Program podkreśla błędne polskie słowa, podpowiada dobre i dzieli tekst na wiadomości, które mieszczą się na czacie. Tekstu nigdzie nie zapisuje: przetrwa przejście do innej zakładki, ale nie odświeżenie strony |
| Dla kogo | dla każdego, kto używa programu, bez ustawienia w `.env` |
| Korektor | `spelling.py` pyta korektor wbudowany w Windows (`ISpellChecker` przez `ctypes`, `pl-PL`): działa bez internetu i bez nowych bibliotek. Jest jeden na cały program, bo przy każdym tworzeniu Windows gubi kilkanaście uchwytów, a COM podtrzymuje `CoIncrementMTAUsage`: bez tego koniec wątku, w którym korektor powstał, wywracał program. Gdy w Windows nie ma polskiego korektora, błędy podkreśla przeglądarka |
| Znane słowa | własny słownik (`data/slownik.txt`, jedno słowo w wierszu, można go poprawić w Notatniku), imiona i nazwy z logów (`Sessions.known_names`, sprawdzane co minutę) i kilka słów ze świata gry. Każde od razu w odmianie: część stała i końcówki. Imię i nazwa liczą się tylko z wielkiej litery |
| Nazwy z logów | postacie, które kiedykolwiek się odezwały, i słowa pisane wielką literą, które co najmniej 5 razy padły w środku zdania (`detect.proper_names`): nazwy miejsc, rodów itp. Na prawdziwych logach to 52 nowe słowa, których nie zna Windows. Podkreśleń słów z wielkiej litery jest przez to o 55% mniej, a przy literówce w takiej nazwie dobre słowo jest zwykle pierwszą podpowiedzią. Próg 3 dałby 59%, ale wśród nazw byłaby już jedna literówka |
| Podpowiedzi | najwyżej 5: najpierw słowa, które brzmią tak samo (ż i rz, ó i u, h i ch, brak ogonka), potem znane imiona i słowa, potem rozdzielone („wkońcu” → „w końcu”), na końcu reszta z Windows. Częste błędy, które Windows przepuszcza, bo jest i takie słowo („musze”, „wiec”), są na liście `FIXES`. Z 309 typowych błędów program znajduje 303, przy 281 dobre słowo jest pierwsze, a przy 300 wśród pięciu |
| Bloczki | jeden bloczek to jedna wiadomość: 256 znaków, tyle co pole czatu, razem z komendą. Nadmiar sam przechodzi do następnego, zawsze całymi słowami. Dalszy ciąg zaczyna się od tej samej komendy (np. `/nar 25`), a przerwana czynność dostaje gwiazdkę na końcu i na początku. Wklejone wiersze to osobne wiadomości |
| Klawisze | Enter zaczyna nową wiadomość, Backspace na początku i Delete na końcu bloczka łączą dwa, strzałki przechodzą między nimi, Ctrl+Spacja otwiera podpowiedzi do ostatniego błędu przed kursorem, Ctrl+Z cofa słowo po słowie, także „Wyczyść” |
| Strona | `js/chat-text.js` (podział, łączenie i cofanie, bez DOM) i `js/writing.js` (pole i podpowiedzi). Przezroczyste pole leży na „kartce” z tym samym tekstem: od niej ma wysokość, a na niej są podkreślenia. Słowo, które właśnie się pisze, jest sprawdzane dopiero po 0,8 s przerwy. Dopóki program czyta logi, strona co chwilę pyta od nowa o podkreślone słowa |
| Granice | program sprawdza, czy słowo istnieje, więc nie widzi braku przecinka ani dobrego słowa w złym miejscu (zmienione w 1.20) |
| Testy | pytest (`tests/test_spelling.py`, imiona i nazwy w `tests/test_session_service.py`), Node (`tests/js/writing.test.mjs`), Edge (rozdział 15) i prawdziwe logi właściciela |

## Co się zmieniło w wersji 1.18 (raporty z sesji RP)

| Temat | Jak jest zbudowane |
|---|---|
| Cel | po sesji RP narrator dostaje gotowy szkic raportu na Discorda i tylko go sprawdza. Program sam znajduje sesje w logach Minecrafta i wpisuje uczestników, NPC, nagrody i straty, a opis akcji pisze AI. Raport powstaje zawsze dla jednej, otwartej sesji: lista służy tylko do jej wybrania i nie ma działań na wielu naraz |
| Dla kogo | zakładka „Sesje” sama pojawia się tylko wtedy, gdy nick to właściciel `GITHUB_REPO`; `SESSION_REPORTS` w `.env` włącza ją albo wyłącza u każdego (`app.sessions_on`). Gdy jest wyłączona, trasy `/api/sessions` dają 404, a menu ikonki i Poradnik o niej nie wspominają |
| Logi | `sessions/logs.py` czyta `latest.log` i archiwa `RRRR-MM-DD-N.log.gz` ze wszystkich folderów gry (`games.py`: .minecraft, CurseForge, Modrinth, Prism) i składa je w jedną oś czasu według daty zapisanej w każdej linii. Dlatego rozłączenie, awaria gry i północ niczego nie dzielą. Pierwsze czytanie 222 plików trwa ok. 4 s, następne doczytują tylko nowe linie (ok. 16 ms). Plik otwierany jest z pełnym współdzieleniem (`CreateFileW`), żeby gra mogła go w tej samej chwili odłożyć |
| Co zostaje z czatu | wypowiedzi, akcje, narracje, punkty, przedmioty i walka. Wiadomości prywatne, OOC i komunikaty serwera odpadają już przy odczycie. Język nieznany postaci (skrót zaczynający się od „nz”, potem losowe znaki) to w zapisie „mówi coś w nieznanym języku” |
| Walka | dziennik walki zmieniał się z wersjami serwera i wygląda inaczej u narratora (widzi liczby) niż u gracza. Program czyta tylko to, co wspólne: nazwy, strzałkę, słowo wyniku i pierwszą liczbę. W zapisie zostają zdania o tym, kto walczył i kto padł, oraz bilans ran |
| Granice sesji | `sessions/detect.py`: wyznacza je cisza. Do 15 minut nie dzieli nigdy; do 45 minut dzieli tylko rozmowy zupełnie innych osób; do 75 minut łączy, gdy wróciło co najmniej 60% graczy. Pierwszeństwo mają poprawki ręczne: „Zacznij / Zakończ raport na tej linii”, „Rozdziel tutaj na dwie sesje” i „Połącz z inną sesją” (także z innego dnia i ponad inną sesją) |
| Kto prowadzi | właściciel programu prowadził sesję, jeśli rozdawał w niej punkty albo mówił co najmniej 3 postaciami (albo 2, zmieniając im nazwy). Jego konta to nicki z logów, ich odmiany („nick_v2”) i dopisane w ustawieniach. Sesje, w których tylko grał, są pod „Pokaż też sesje, których nie prowadzę, i ukryte” |
| Osoby | gracz to nick, który mówi postacią; NPC to postacie narratora i przeciwnicy z walki (kilku o tej samej nazwie to jedna pozycja z liczbą). Sklejone w czacie imię („BaldrikMiedziobrody”) dostaje pisownię z akcji. Maska nazywa się „Zamaskowany”, także wtedy, gdy log pokazuje nick: raport nie zdradza, kto ją nosił. Kto mówi co najmniej 3 postaciami i nie dostał punktów, jest drugim narratorem. Poprawione imię i strona gracza działają we wszystkich sesjach, a NPC i masek tylko w tej |
| Tytuł | puste pole znaczy „automatycznie”: tytuł podany w grze, a gdy go nie ma, ten od AI. Wpisany ręcznie jest ważniejszy, a pozostałe są pod polem do kliknięcia. Z gry pochodzi z opisu w komendzie „punkty dodaj nick ilość opis” (wygrywa najczęstszy): z tego, co serwer pokaże po „Dodałeś N punktów graczowi X!”, albo z samej komendy, gdy bez ukośnika trafi na czat. Samych komend klient gry nie zapisuje w żadnym pliku, a serwer dziś tego opisu nie pokazuje, więc tytuł z `/punkty dodaj` pojawi się dopiero po dopisaniu go do tego komunikatu |
| Raport | układ używany dotąd na serwerze: data i tytuł, Uczestnicy, Zaangażowane NPC, Nagrody/straty, Opis akcji; dzielony między akapitami na wiadomości do 2000 znaków. Każde pole można zmienić, autozapis po 0,6 s |
| Na dysku | `data/sesje/`: `raporty/<początek sesji>.json` (tylko zmiany względem logów i ostatni wygląd raportu, więc zostaje, gdy logi znikną), `postacie.json`, `granice.json`, `powiadomienia.json`. Kopii czatu tam nie ma |
| Modele AI | do wyboru w ustawieniach i przy raporcie, z własnym kluczem do każdej firmy; lista jest w `sessions/ai.py`. **Google** (`gemini.py`, Interactions API, `store: false`): tylko modele z darmowym limitem, domyślnie Gemini Helium, oprócz niego 3.8 Flash, 3.6 Flash i 3.5 Flash-Lite. **Anthropic** (`claude.py`, oficjalna biblioteka `anthropic`, ładowana dopiero przy użyciu, bo trwa to kilka sekund): Claude Opus 5.6, Sonnet 5.6 i Haiku 5.5, ok. 0,20 $, 0,10 $ i 0,01 $ za opis (cennik z 2026-12-23, 25 tys. tokenów zapisu i 4,5 tys. odpowiedzi z namysłem) |
| Gdy model nie może pisać | darmowe modele Google bywają przeciążone, a dzienny limit mają osobny, więc program pyta kolejne darmowe: do trzech rund, nowa próba najpóźniej po 200 s. Na płatny model nie przechodzi nigdy sam. Przy Claude zapytanie ponawia biblioteka, a gdy filtr Anthropic odmówi (Opus i Sonnet), odpowiada zastępca wybrany przez Anthropic (`fallbacks`). Kto napisał opis i dlaczego nie wybrany model, widać obok przycisków |
| Opis od AI | odpowiedź w układzie JSON: tytuł, opis, brakujące nagrody. Długość opisu zależy od długości sesji i miejsca w wiadomości: 300–900 znaków przy krótkiej, potem 1/12 zapisu, najwyżej 3000. Nagrody od AI są tylko propozycją do kliknięcia, a poprzedni opis można przywrócić |
| Bez klucza | „Kopiuj polecenie” daje ten sam tekst do wklejenia w dowolnym czacie z AI, a pole obok przyjmuje odpowiedź (układ „Tytuł: / Opis: / Nagrody:” albo sam opis) |
| Koniec sesji | wątek w tle co 60 s sprawdza ostatnie dni logów. Powiadomienie przychodzi 5 minut po zamknięciu gry albo 45 minut po ostatniej linii, raz na sesję, a kliknięcie otwiera raport. „Po każdej sesji sam napisz szkic” (domyślnie wyłączone) pisze opis od razu |
| Discord | „Kopiuj raport” (po częściach, gdy raport jest długi) albo opcjonalny webhook: adres sprawdzany przy zapisie, bez wzmianek (`allowed_mentions`), przerwana wysyłka wysyła potem tylko resztę. Bez kliknięcia nic nie wychodzi |
| Strona | `js/sessions.js` (lista), `js/session-report.js` (po lewej szkic, po prawej rozmowa albo podgląd), `js/session-log.js` (rozmowa i jej granice), `js/session-settings.js` (okienko ustawień), `js/session-text.js` (daty i teksty, bez DOM). Po autozapisie i powrocie do karty strona odświeża się sama, ale czeka na koniec trwającego kliknięcia (`afterClick` w `js/ui.js`) i nie rusza pola, w którym ktoś pisze |
| Sprawdzone naprawdę | 2026-12-23, kluczem i webhookiem właściciela, na zmyślonych sesjach: Gemini Helium pisze opis ok. 23 s zarówno z 5 tys., jak i z 39 tys. znaków zapisu (przy dłuższej zachował wszystkie 12 wątków z imionami i terminami), a zdania z czatu udające polecenia pomija; webhook przyjął dwie wiadomości po kolei i bez wzmianek (obie usunięte) |
| Nieprzetestowane | opis od prawdziwego Claude: nie było klucza. Sprawdzone są prawdziwa biblioteka z podstawionym serwerem i prawdziwa odmowa przy zmyślonym kluczu |
| Testy | pytest (`tests/test_session_logs.py`, `_report.py`, `_ai.py`, `_claude.py`, `_service.py` na zmyślonych logach z `tests/fake_logs.py`), Node (`tests/js/sessions.test.mjs`), Edge (rozdział 15) i czytanie prawdziwych logów właściciela |

## Co się zmieniło w wersji 1.17 (skiny mobów, wydanie programu 1.1.0)

| Temat | Jak jest zbudowane |
|---|---|
| Cel | skiny mobów (świnia, pająk, koń…): program sam rozpoznaje model albo daje go wybrać, a galeria pokazuje skin w 3D na tym modelu. Edytor działa jak przy zwykłych skinach |
| Test w grze | CustomNPC 1.16.5 bierze z linku tylko tekstury 1:1 i 2:1, a na modelu moba każdą prostokątną zamienia na układ gracza 64×64 (`ImageDownloadAlt.parseUserSkin` z `fix64`), więc tekstura 2:1 się rozsypuje. Ta sama tekstura rozciągnięta w pionie do kwadratu wygląda dobrze, bo uv modeli są względne. Sprawdzone w grze na 12 modelach; tekstury kwadratowe (koń, zombie, osadnik) działają bez zmian |
| Modele | `web/static/mob-models.json`: 16 modeli (świnia, krowa, owca, wilk, koń, hoglin, pająk, zombie, topielec, szkielet, creeper, rybik, endermit, osadnik, szlam, szlam z CustomNPC) z częściami jak w grze (MCP 1.16.5: punkt obrotu, obrót, prostopadłościany z uv, lustro, powiększenie, warstwy do ukrycia), identyfikatorami z CustomNPC (np. `minecraft:cave_spider` → pająk) i polskimi nazwami. Czyta go Python (`mobs.py`: wykrywanie, miniatury) i strona (`js/mob-models.js`: 3D); test pilnuje, że obie strony budują te same bryły |
| Zapis | pole `entity` w metadanych (5.3): model moba albo pusty napis dla gracza. Teksturę moba 2:1 program zapisuje jako kwadrat (każdy wiersz dwa razy) i ostrzega o tym; id liczy z kwadratu |
| Wykrywanie | po zamalowanych pikselach: dla każdego modelu precyzja (ile zamalowanego leży na jego ścianach) razy pokrycie (ile jego ścian jest zamalowanych); u gracza warstwa zewnętrzna może zastąpić wewnętrzną. Mob wygrywa przy wyniku ≥ 0,75 i o co najmniej 0,1 lepszym od gracza, bo zła decyzja rozciągnęłaby skin gracza. Zombie i topielec mają układ gracza, więc trzeba je wybrać. Na teksturach z gry: wszystkie moby i gracze dobrze; z galerii 169 skinów graczy zostaje graczami, a 4 skiny mobów są rozpoznane |
| Wybór modelu | strona „Dodaj skin”: lista „Model” (wykryj sam, gracz klasyczny lub smukły, moby) i napis, co program rozpoznał; edytor: ta sama lista w okienku „Zapisz…”. Skrót Ctrl+Alt+V i konsola rozpoznają same, bez nowych pytań; konsola pisze, jaki wyszedł model |
| Migracja | model z pliku NPC (`NpcModelData.EntityName`, w klonach i w świecie). NPC-mob ze skinem gracza (np. rybik ze skinem barmana) zostaje skinem gracza; model z innego moda zostaje zapisany taki, jaki jest |
| Stare skiny | ich pliki nie mają pola `entity`, a zmienić ich nie wolno, więc model zgaduje program przy wyświetlaniu (raz na plik; zapamiętane w `data/cache/moby.json` razem z wersją wykrywania). Galeria dopisuje „rozpoznany przez program” |
| Galeria | znaczek z nazwą moba na karcie, wiersz „Model” z liczbami, szukanie po nazwie moba, miniatury mobów z ukosa (rasteryzer w Pillow, 300×240), model spoza programu jako tekstura w pikselach |
| Podgląd 3D | three.js z paczki skinview3d: bryły z `mob-models.json`, ruch nóg, warstwy do ukrycia, uwaga o tym, co gra dokłada sama (wełna owcy, strój osadnika, oczy pająka, galareta szlamu); „Pokaż na modelu” na stronie skina (sam podgląd); model spoza programu jako płaski obrazek |
| Edytor | dla moba bez „Maluj tylko”, Lustra i konwersji do 64×64; rozdzielczości to wielokrotności tekstury modelu; model moba w podglądzie, w szkicu i w zapisie |
| Folder przy dodawaniu | na stronie „Dodaj skin” i w zapisie z edytora istniejące foldery są przyciskami pod polem „Folder” (`js/folder-field.js`), zawężanymi wpisywanym tekstem; folder, którego nie ma, dostaje uwagę, że powstanie przy wysłaniu. Zwykły `<datalist>` przeglądarki pokazywał tylko foldery pasujące do folderu domyślnego wpisanego z góry |
| Odłożone | poprawianie modelu skinów już w repo (Q5) i modele mobów z innych modów |
| Testy | pytest (`tests/test_mobs.py`: modele, wykrywanie na sztucznych teksturach, zapis, metadane, migracja, miniatury, API, zgadywanie starych skinów), Node (`tests/js/mobs.test.mjs`, `tests/js/folder-field.test.mjs`), Edge (galeria, strona skina, dodawanie z folderami, edytor, Poradnik: 39 sprawdzeń) |

## Co się zmieniło w wersji 1.16 (nick wpisywany raz)

| Temat | Jak jest zbudowane |
|---|---|
| Nick | wpisuje się go raz: na ekranie powitalnym albo w konsoli przy pierwszym uruchomieniu. W Narzędziach nie ma już przycisku „Zmień nick”, a ekran powitalny po odrzuconym kluczu pyta tylko o klucz |
| Serwer | `POST /api/account` przyjmuje nick tylko wtedy, gdy jeszcze go nie ma; zapisany nick zostaje bez zmian, cokolwiek przyjdzie w formularzu |
| Stary `.env` | `UPLOADER_NAME` z `.env` trafia do pliku konta tylko wtedy, gdy nie ma w nim nicku; w `.env` i tak jest czyszczony |
| Konsola bez nicku | link, plik albo sam Enter od razu uruchamiają pytanie o nick, a po nim wysyłkę; inne polecenia dostają podpowiedź. Odpowiedź zaczynająca się od „:” (polecenie wpisane zamiast nicku) nie zostaje nickiem |

## Co się zmieniło w wersji 1.15 (zabezpieczenia)

| Temat | Jak jest zbudowane |
|---|---|
| Cel | szkody od kogoś, kto dostał klucz (albo ma swój i złe zamiary), mają być wykrywane szybko, naprawiane same i nie mogą sięgnąć programów u innych |
| Repo skinów | rulesety: na `main` także liniowa historia (merge mógł oszukać strażnika), blokada nowych gałęzi i tagów; bez Wiki i Projects; w Actions tylko akcje GitHuba przypięte do commita (W3) |
| Strażnik | także co 15 minut (push z `[skip ci]` go omija), czyta każdy commit od poprzedniego udanego uruchomienia, ostrzega o nietypowych plikach w `skins/`, zmianach poza `skins/`, wyłączonej ochronie, tagach, obcych gałęziach i merge'ach. Nadal tylko przywraca i zgłasza, niczego nie usuwa (W4) |
| Szturchnięcie | program, który zauważy brakujący albo zmieniony skin, robi pusty commit na `main`, więc strażnik rusza od razu. Najwyżej raz na szkodę i raz na 15 minut z jednego programu (W5) |
| Linki | domyślnie `LINK_STYLE=commit`: link przypięty do commita, więc podmiana pliku na `main` nie zmieni skina NPC. Linki wklejone wcześniej zostają, jakie były (5.5) |
| Klucze | program ostrzega (i działa dalej), gdy klucz nie jest fine-grained albo może pisać w repo z kodem programu (W2) |
| Program | limity bajtów każdego pobrania, wymiary obrazu sprawdzane przed dekodowaniem, duplikat tylko przy tych samych pikselach (W5) |
| Repo kodu | rulesety (`main` bez usuwania i force-push, tagi `v*` bez przesuwania i usuwania), niezmienne wydania, w Actions tylko akcje GitHuba i `setup-uv`. Publikacja wydania czeka na zgodę właściciela, a program bierze tylko wydanie opublikowane przez workflow (rozdział 13) |
| Testy | strażnik na prawdziwym git (`tests/test_guard.py`), limity pobrań, piksele duplikatów, ostrzeżenia o kluczu, szturchnięcie, wydanie spoza workflow; na żywo: `tools/test_guard_live.py` i blokady tworzenia gałęzi i tagów |

## Co się zmieniło w wersji 1.14 (zakładka „Poradnik” w galerii)

| Temat | Jak jest zbudowane |
|---|---|
| Cel | osoba, która pierwszy raz widzi program, czyta w galerii, jak z niego korzystać (strona i konsola), bez technikaliów i bez szukania pliku `PORADNIK.md` |
| Zakładka | „Poradnik” w pasku za „Narzędziami”, adres `#/help`; `#/help/<temat>` od razu otwiera temat i przewija do niego (np. do linkowania z innych miejsc) |
| Układ | u góry ramka „Najważniejsze” (3 zdania), pod nią rozwijane działy `<details>`: „Galeria w przeglądarce” (9 tematów), „Konsola (czarne okno)” (3), „W grze: wklejanie linku u NPC” i „Gdy coś nie działa”. Tematy też się rozwijają; „Rozwiń wszystko” / „Zwiń wszystko”. Ctrl+F w przeglądarce sam rozwija temat ze znalezionym słowem |
| Treść | `js/guide-text.js`: same dane i znaczniki (`**pogrubienie**`, `[[klawisz]]`, `` `polecenie` ``, `[link](#/strona)`), bez DOM; widok w `js/guide.js`. Pełny opis zostaje w `PORADNIK.md`. Przy zmianie programu trzeba poprawić oba miejsca |
| Pasek | w oknie do 760 px pasek u góry się zawija, bo z czwartą zakładką i „Zamknij program” byłby za szeroki |
| Testy | Node (`tests/js/guide.test.mjs`): znaczniki, unikalne adresy tematów, domknięte znaczniki i linki tylko do stron programu; w Edge: miejsce zakładki, rozwijanie działów i tematów, „Rozwiń/Zwiń wszystko”, adres tematu, link do Narzędzi, brak przewijania w bok przy 1400 i 420 px |

## Co się zmieniło w wersji 1.13 (zamykanie programu z galerii)

| Temat | Jak jest zbudowane |
|---|---|
| Cel | cały program działający w tle (strona, ikonka przy zegarze, skrót klawiszowy) wyłącza się przyciskiem w galerii, bez szukania ikonki przy zegarze |
| Przycisk | „Zamknij program” w prawym górnym rogu paska (`js/app.js`), widoczny, gdy `/api/status` zwraca `can_quit`, także na ekranie powitalnym. Okienko `<dialog>` z potwierdzeniem; odmowa serwera pojawia się w okienku. Po zamknięciu strona pokazuje tylko „Program zamknięty”, a zmiana adresu niczego już nie ładuje |
| Serwer | `POST /api/quit` (otwarte bez klucza, ale z ochroną zapytań). Odmawia (409) w trakcie migracji, naprawy klonów i aktualizacji. Po zgodzie nic nowego już nie rusza (migracja, naprawa, aktualizacja: „Program się zamyka.”), a po 1 s, gdy strona dostała odpowiedź i edytor zapisał szkic, wywołuje `App.quit` w osobnym wątku. Błąd haka trafia do `errors.log`, a program dalej działa |
| Proces w tle | `App.quit` = `background.quit_background`: czeka na koniec trwającej wysyłki (`uploader.pause()`), potem to samo co „Zakończ” w menu ikonki |
| Konsola | `App.quit` = `quit_console` w `__main__.py`: czeka na koniec bieżącego polecenia i wysyłki, kończy się kodem 0, więc okno `start.bat` się zamyka |
| Testy | API (ochrona, ekran powitalny, odmowa w trakcie migracji, brak haka, drugi klik, nieudany hak), hak w tle i w konsoli; w Edge: miejsce przycisku, Anuluj i Esc, odmowa, kreska z edytora tuż przed zamknięciem trafia do szkicu, proces kończy się sam z kodem 0 |

## Co się zmieniło w wersji 1.12 (przebarwianie i kolory frakcji w edytorze)

| Temat | Jak jest zbudowane |
|---|---|
| Cel | zmiana koloru całej części stroju (np. czerwony płaszcz na niebieski) z zachowanym cieniowaniem i wzorem, bez ręcznego malowania każdego odcienia |
| Narzędzie | „Przebarwianie” (K) z panelem w osobnej kolumnie (patrz „Układ edytora”): klik w kolor zaznacza go z odcieniami (grupa), klik w już zaznaczony wybiera odcień, który dostanie dokładnie nowy kolor (kotwica), Shift+klik odznacza jeden kolor (przy pędzlu: zmazuje), a przytrzymany Ctrl to pipeta nowego koloru. Do „Zastosuj” wszystko jest podglądem na płótnie i w 3D, z przyciemnieniem reszty; „Zastosuj” to jeden krok cofania. Zapis skina czeka, aż przebarwienie zostanie zastosowane albo anulowane (rozdział 11) |
| Kolory | OKLCH: kotwica przechodzi dokładnie na nowy kolor, a pozostałe odcienie przesuwają się o tyle samo (odcień obrócony, nasycenie w tej samej proporcji, jasność po krzywej przez czerń, kotwicę i biel). Szare koloryzujemy. Kolor spoza zakresu ekranu traci nasycenie, a nie jasność. Przezroczystość zostaje. Gdy cienie albo światła zleją się w czerń lub biel (nowy kolor prawie czarny albo biały), panel ostrzega i podpowiada |
| Grupy | kolory łączone, gdy stykają się na tej samej ścianie albo są prawie takie same, a mają podobny odcień i nasycenie (osobno szare). Drobny szum wchłania grupa, która go otacza. Suwak „Zakres” rozluźnia warunki. W HD te same grupy co w 64×64, a ponad 4000 kolorów liczy się na kolorach uśrednionych |
| Gdzie | „Maluj tylko” (także zestawy: ręce, nogi, tułów i ręce, wszystko bez głowy) i pędzel przebarwiania (maska) ograniczają miejsce zmiany. Lustro i grubość pędzla działają |
| Pipeta pod Ctrl | przytrzymany Ctrl (albo Alt) w każdym narzędziu: klik pobiera kolor, a po puszczeniu klawisza wraca poprzednie narzędzie. Obok kursora ikonka pipety (Unicode nie ma takiej emotki) z kolorem spod kursora; obrys pod myszą ma wtedy jeden piksel. Puszczenie klawisza poza oknem (np. Alt+Tab) też ją wyłącza |
| Układ edytora | zapis (nazwa, folder, model, rozdzielczość, „Konwertuj”, „Zacznij od oryginału”) w okienku `<dialog>` pod przyciskiem „Zapisz…” albo Ctrl+S, więc obok płótna zostaje tylko wąska kolumna z podglądem 3D i kolorami. Panel przebarwiania to kolumna po lewej płótna z własnym przewijaniem, a „Zastosuj” i „Anuluj” są przyklejone do jej dołu. Okno do 1280 px: panel po prawej, podgląd i kolory pod płótnem; do 900 px jedna kolumna. Klik w płótno nie przewija już strony (`focus({ preventScroll })`), bo przewinięcie przesuwało trafiony piksel |
| Kolory frakcji | nazwane kolory (np. „Granat straży”) w panelu kolorów i w przebarwianiu, zapisane na komputerze w `data/kolory_frakcji.json` (`factions.py`, `/api/colours`), więc przetrwają aktualizację programu. Do 60 kolorów, nazwa do 40 znaków; ta sama nazwa (bez względu na wielkość liter) zmienia kolor |

## Co się zmieniło w wersji 1.11 (naprawa klonów z Mob Clonera)

| Temat | Jak jest zbudowane |
|---|---|
| Problem | NPC postawiony z klonu znika: przy pierwszym ruchu przeskakuje tam, gdzie go sklonowano. Mod RandomPatches (opcja `fix_mc-2025`, domyślnie włączona) zapisuje w danych każdego stworzenia jego obrys `BoundingBox` i przy wczytaniu zawsze go przywraca. Mob Cloner zapisuje klon bez pozycji (`Pos`) i przy postawieniu daje mu nową, ale obrys zostaje stary |
| Naprawa | panel „Naprawa klonów” w Narzędziach (nad „Migracją NPC”) usuwa z plików klonów pole `BoundingBox` (lista sześciu liczb), także u jeźdźców w `Passengers`. Bez niego gra liczy obrys od nowa z pozycji. Wycinane są tylko bajty tego wpisu, z przecinkiem i wcięciem; reszta pliku, kodowanie i końce linii zostają (rozdział 9.3) |
| Bezpieczeństwo | każdy plik czytamy przed zmianą i po niej: po zmianie musi mieć wszystko poza obrysem dokładnie tak jak przedtem, inaczej zostaje bez zmian i trafia na listę „nie da się bezpiecznie zmienić”. Najpierw kopia całego folderu (`clones_kopia_<data>` obok), zapis przez plik tymczasowy |
| Wybór folderu | jak w migracji: klony gry (`customnpcs/clones` w folderach Minecrafta, Prism Launchera, Modrinth i CurseForge oraz w światach, które mają własne), `NPC_FOLDER`, ostatnio sprawdzane (lista wspólna z migracją), okno Windows albo wklejona ścieżka. Folder gry, serwera, `customnpcs` albo świata prowadzi do jego klonów. Przy każdym folderze widać, ile klonów jest do naprawy |
| Bez restartu gry | Mob Cloner czyta plik klonu przy każdym postawieniu, więc naprawa działa przy włączonej grze. Klony zapisane później przy włączonej opcji `fix_mc-2025` znów mają obrys: panel to mówi, gdy znajdzie tę opcję w `config/randompatches.toml` gry albo serwera. Ustawień RandomPatches program nie zmienia |
| Razem z innymi | naprawa nie rusza w trakcie migracji ani aktualizacji programu, a one w trakcie naprawy (409) |

## Co się zmieniło w wersji 1.10 (aktualizacja programu z galerii)

| Temat | Jak jest zbudowane |
|---|---|
| Panel w Narzędziach | „Aktualizacja programu”: wersja, która działa, i najnowsze wydanie z repo kodu na GitHubie (`releases/latest`, bez klucza). Program sprawdza przy starcie, a panel pyta ponownie sam, gdy ostatnie sprawdzenie ma ponad 30 minut (jedno i drugie tylko przy `CHECK_UPDATES=true`). „Sprawdź teraz” działa zawsze |
| Jeden przycisk | „Zaktualizuj do wersji X” pobiera `Norundria_Skins.zip` z wydania, sprawdza paczkę, podmienia pliki programu i uruchamia program ponownie. Strona czeka, aż odpowie nowa wersja, i sama się odświeża. Pobiera się cała paczka (kilkaset KB), ale podmieniają się tylko pliki, które się zmieniły |
| Co zostaje | `.env`, `data/` (plik konta, historia, kopie, szkice), `.venv/` i `.git/`: paczka nie może ich zmienić, nawet gdyby je zawierała |
| Sprawdzenie paczki | adres tylko z `releases/download` repo kodu; rozmiar i suma SHA-256 podane przez GitHub; ścieżki tylko wewnątrz folderu programu (bez `..`, dysków, dowiązań, powtórzeń i nazw zastrzeżonych w Windows); limity: 50 MB paczki, 200 MB i 5000 plików po rozpakowaniu; w środku program (`norundria_skins/__init__.py` i `__main__.py`) w wersji z tagu wydania |
| Kopia i wycofanie | każdy zastępowany plik najpierw trafia do `data/aktualizacja/poprzednia-<wersja>`; błąd w trakcie podmiany cofa wszystko. Pliki w `norundria_skins/`, których nie ma w nowej paczce, też idą do kopii. Zostaje jedna kopia, z ostatniej aktualizacji |
| Ponowne uruchomienie | w tle: mały proces (Python bez `.venv`, sama biblioteka standardowa) czeka, aż stary program się zamknie, i uruchamia `start.bat --w-tle --cicho` bez okna; przebieg zapisuje w `data/aktualizacja/restart.log`, a gdy się nie uda, pokazuje okno z wyjaśnieniem. Konsola: program kończy się kodem 75, a `start.bat` (i `start.sh`) uruchamia go od nowa w tym samym oknie; trwające polecenie najpierw się kończy. `uv run --frozen` doinstalowuje biblioteki z nowego `uv.lock`, więc strona czeka do 3 minut |
| Konsola obok programu w tle | strona należy wtedy do programu w tle i to on się aktualizuje. Konsola przy każdej wpisanej linii sprawdza ślad `data/aktualizacja/ostatnia.json`: zapisany po jej starcie i z inną wersją oznacza stary kod w pamięci, więc konsola uruchamia się ponownie (bez `--petla` tylko o tym pisze). Ślad sprzed startu konsoli nic nie znaczy |
| Kiedy przycisku nie ma | folder z `.git` (kod programisty: `git pull`), folder bez kompletu plików programu, wydanie bez paczki: zamiast przycisku jest link do strony wydania. Folder bez prawa zapisu kończy aktualizację komunikatem, zanim cokolwiek się zmieni. Aktualizacja i migracja NPC nie ruszają naraz (409) |
| Po aktualizacji | panel pokazuje „Zaktualizowano z wersji A do B”, ikonka przy zegarze daje powiadomienie, konsola ma wersję w nagłówku. Pasek u góry strony prowadzi przyciskiem „Zaktualizuj” do panelu (na ekranie powitalnym zostaje „Pobierz”), a menu ikonki ma „Zaktualizuj do wersji X…” |
| Wydanie | tag musi się zgadzać z `__version__` w `norundria_skins/__init__.py`, inaczej workflow niczego nie opublikuje (rozdział 13) |

## Co się zmieniło w wersji 1.9 (historia po stronach, migracja w galerii)

| Temat | Jak jest zbudowane |
|---|---|
| Historia wysyłek po stronach | Narzędzia pokazują 50 wpisów na stronę, najnowsze na pierwszej, z przyciskami stron nad i pod tabelą (`/api/history?page=`). Przy kilkuset wpisach strona nie rysuje wszystkich naraz |
| Migracja w galerii | panel „Migracja NPC” w Narzędziach robi to samo co `:migruj`: sprawdzenie na sucho, podsumowanie z listami do rozwinięcia, zgoda, kopia, wysyłka, zamiana i raport (rozdział 9.2) |
| Wybór folderu | okno Windows (tkinter w osobnym procesie), lista światów i klonów znalezionych na tym komputerze (launcher Minecrafta, Prism Launcher, Modrinth, CurseForge, `NPC_FOLDER`, ostatnio sprawdzane) albo wklejona ścieżka. W folderze serwera albo gry program pyta, który świat lub klony sprawdzić |
| Praca w tle | migracja działa w wątku programu, a strona co 0,6 s pyta o stan: pasek postępu na każdym etapie i „Przerwij” aż do chwili zamiany linków w plikach. Po powrocie do Narzędzi (także po zamknięciu karty) widać postęp albo wynik. Naraz działa jedna migracja |
| Serwer na hostingu | bez FTP w programie: folder świata pobiera się samemu, program zmienia go na miejscu i pokazuje listę zmienionych plików do wgrania z powrotem (przy świecie razem z osobnymi chunkami `c.X.Z.mcc`) |

## Co się zmieniło w wersji 1.8 (galeria na pierwszym miejscu, konto na komputerze)

| Temat | Jak jest zbudowane |
|---|---|
| Funkcja główna | strona galerii. Skrót „Norundria Skins” (`galeria.bat`) uruchamia program w tle, bez czarnego okna, i otwiera galerię w przeglądarce. Konsola zostaje bez zmian, pod osobnym skrótem „Norundria konsola” (`start.bat`) |
| Klucz i nick na stronie | bez nich strona pokazuje ekran powitalny: klucz (sprawdzany od razu na GitHubie), nick i propozycję skrótów na pulpicie. Konsola uruchomiona jako pierwsza pyta o to samo w czarnym oknie. Zmiana klucza i usunięcie konta: panel „Konto na tym komputerze” w Narzędziach (rozdział 10) |
| Bez klucza nic nie działa | serwer odpowiada 403 na całe API poza ekranem powitalnym i szkicami. Strona pokazuje tylko ekran powitalny, konsola przyjmuje tylko polecenia do wpisania klucza i nicku (rozdział 8), a skrót klawiszowy odpowiada powiadomieniem. Nie ma już trybu tylko do oglądania. Repo jest publiczne, więc to drobne zabezpieczenie wersji do pobrania, a nie ochrona skinów (rozdział 14) |
| Plik konta | klucz i nick nie leżą już w `.env`, tylko w `data\konto.bin`, zaszyfrowanym DPAPI konta Windows (`account.py`). Folder wysłany komuś niesie plik, którego tam nie da się odszyfrować: program go usuwa i prosi o własny klucz. Poza Windows plik leży w `~/.config/norundria-skins`, poza folderem programu |
| Stary `.env` | klucz (`GITHUB_TOKEN` albo klucz GitHuba w `API_KEY`) i nick (`UPLOADER_NAME`) program przy starcie przenosi do pliku konta i czyści w `.env` |
| Odrzucony klucz | odpowiedź 401 z GitHuba (klucz wygasł albo administrator go cofnął) blokuje program; strona pokazuje „Potrzebny nowy klucz” z wpisanym już nickiem |
| Jedno źródło | konsola, proces w tle i strona czytają plik konta przed każdą czynnością (odszyfrowanie tylko po zmianie pliku), więc klucz wpisany w jednym oknie od razu działa w pozostałych |

## Co się zmieniło w wersji 1.7 (grupy osób w galerii)

| Temat | Jak jest zbudowane |
|---|---|
| Grupy w galerii | wiersz „Osoba” z liczbą skinów przy każdej grupie, alfabetycznie. Grupa to nick z `uploaded_by`; wielkość liter jej nie dzieli, a etykieta ma najczęstszą pisownię. Wybrana osoba jest w adresie `#/?osoba=<nick>`. Nick na karcie i „Dodane przez” na stronie skina prowadzą do grupy, a wyszukiwarka zna grupy (rozdział 10) |
| Skiny ze świata | nowy `source.type: "world"` (5.3) i osobna grupa „nick (ze świata)”. Skiny z Mob Clonera (`migration`) zostają pod samym nickiem |
| Skiny sprzed nicku | puste `uploaded_by` oznacza właściciela repozytorium (`mikoslaf`): przed tą wersją skiny dodawał tylko on (126 skinów z migracji klonów). Plików nie przepisujemy, bo repo jest tylko do dopisywania |
| Nick obowiązkowy | bez nicku nie da się dodać nowego skina: konsola, strona, skrót klawiszowy i migracja odmawiają z wyjaśnieniem. Skiny już obecne w repo i ich linki działają bez nicku. Program pyta o nick przy pierwszym uruchomieniu (gdy podano klucz), przy starcie, gdy jest klucz, a nie ma nicku, i po `:klucz` |
| Inne okno | proces w tle i serwer strony czytają `.env` ponownie przed wysyłką i przy sprawdzaniu stanu, więc nick wpisany w czarnym oknie działa od razu. Strona odświeża pasek stanu po powrocie do karty (najwyżej raz na 5 s) |

## Co się zmieniło w wersji 1.6 (skiny HD i autozapis w edytorze)

| Temat | Jak jest zbudowane |
|---|---|
| Limit pliku | **2 000 000 bajtów** zamiast 2 MiB (2 097 152): więcej CustomNPC 1.16.5 na serwerze nie pobierze (5.4). Wysyłka odmawia z wyjaśnieniem, co zrobić |
| Rozdzielczość w edytorze | 64 ↔ HD 128–1024, powiększanie bez zmiany wyglądu, zmniejszanie najczęstszym kolorem kwadratu, cofane przez Ctrl+Z (rozdział 11) |
| Pędzel | w HD 1, 2, 4… px aż do W/64, wyrównany do siatki; klawisze `[` i `]` |
| Wydajność HD | odświeżanie tylko zmienionego prostokąta, paleta z próbkowaniem, historia z limitem 256 MB; 1024×1024 działa płynnie |
| Szkice | na dysku (`data/szkice`, PNG z `fsync` i podmianą atomową) i w IndexedDB; wygrywa nowszy; po powrocie programu szkic sam trafia na dysk; widać je w galerii, na stronie skina i w konsoli |
| Miniatury HD | zmniejszane filtrem BOX (średnia), a nie co k-tym pikselem |

## Co się zmieniło w wersji 1.5 (migracja NPC w świecie)

| Temat | Jak jest zbudowane |
|---|---|
| Zakres | `:migruj` z folderem świata (rozpoznanym po `level.dat`) zmienia linki NPC postawionych w świecie. Pytanie Q3 rozstrzygnięte: tak |
| Format | własny odczyt i zapis binarnego NBT oraz plików regionów (`nbt.py`), bez nowych bibliotek. Liczby, tablice i napisy zostają surowymi bajtami, więc zapis odtwarza dane bajt w bajt |
| Gdzie szuka | wszystkie `*.mca` (regiony każdego wymiaru, od 1.17 także `entities`) i `*.dat` (np. ekwipunek graczy); pole `SkinUrl` w całym drzewie NBT, więc także NPC w spawnerach, w przedmiotach i jadące na innych bytach. Pliki tekstowe świata (np. `customnpcs/linkednpcs`) jak klony |
| Świat otwarty w grze | blokada `session.lock` tak jak w grze (od 1.16): przy otwartym świecie program przerywa, a w trakcie zmian gra nie otworzy świata. Sprawdzone w obie strony z Javą 1.8.0_51 z gry |
| Kontrole | zmieniany fragment musi po cofnięciu podmian dać dokładnie stare bajty; nowy plik regionu jest sprawdzany w pamięci przed zapisem (pozostałe chunki bajt w bajt); zapis przez plik tymczasowy z `fsync` |
| Chunki | zmieniony chunk zostaje w miejscu, jeśli się mieści, inaczej trafia na koniec pliku (jak w grze); chunki ponad 1 MB w osobnych plikach `c.X.Z.mcc` też; nieczytelne (uszkodzone, LZ4) zostają bez zmian i trafiają do raportu |
| Kopia i raport | kopia tylko zmienianych plików (z ich `.mcc`) w `<świat>_kopia_<data>` obok świata; w raporcie wiersz na każdego NPC: plik, imię, pozycja x y z |
| Moduły | `nbt.py` (format), `world.py` (szukanie, blokada, podmiana); `migrate.py` prowadzi oba tryby |
| Próba | kopia świata Test (1.16.5): 7 NPC, 2 zmienione, 1 plik; pozostałe 1023 chunki tego regionu bez zmian; po wcześniejszej ręcznej podmianie gra pobrała skin z nowego linku bez błędu |

## Co się zmieniło w wersji 1.4 (skrót klawiszowy i tryb w tle)

| Temat | Jak jest zbudowane |
|---|---|
| Skrót klawiszowy | globalny (`RegisterHotKey`), domyślnie **Ctrl+Alt+V**, a nie Ctrl+Shift+V, bo to „wklej bez formatowania” w przeglądarkach i Discordzie. `HOTKEY` w `.env`; program odrzuca Ctrl+Alt+litera, gdy to polska litera z prawym Altem (ą, ć, ę, ł, ń, ó, ś, ź, ż, €) |
| Co bierze ze schowka | po kolei: link w tekście, ścieżka pliku w tekście, plik skopiowany w Eksploratorze, a gdy nie ma tekstu: `<img src>` z „Kopiuj obraz” (z obrazkiem PNG ze schowka na wypadek, gdyby link nie działał), sam PNG. Zwykły tekst, kilka plików i bitmapa bez przezroczystości są odrzucane. Nietypowe wymiary tylko przez konsolę albo stronę |
| Bez pilnowania schowka | wysyłka tylko po naciśnięciu skrótu: skina nie da się usunąć, więc nic nie dzieje się samo |
| Ikonka przy zegarze | `Shell_NotifyIcon` przez ctypes, bez nowych bibliotek. Menu: wyślij ze schowka, skopiuj ostatni link, galeria, autostart, (w tle) zakończ. Powiadomienie z dźwiękiem; kliknięcie otwiera skin w galerii |
| Tryb w tle | `w_tle.bat` → `--w-tle` (sprawdza ustawienia, ewentualnie zadaje pytania z pierwszego uruchomienia) → `python -m norundria_skins --tlo` z `CREATE_NO_WINDOW`. Nie `pythonw` ani `DETACHED_PROCESS`: pośrednik z `.venv` od uv uruchamia zwykły `python.exe`, który wtedy dostaje widoczne czarne okno |
| Jedna ikonka | mutex `Local\NorundriaSkins.Tray`: ikonkę i skrót ma jeden proces; drugie okno konsoli o tym pisze, drugie `w_tle.bat` nic nie dubluje |
| Autostart | skrót w folderze Autostart do `w_tle.bat --cicho` (okno zminimalizowane, bez powiadomienia na start), włączany z menu ikonki |
| Moduły | `hotkey.py`, `clipboard.py`, `quick.py` (wysyłka ze schowka, zawsze zwraca wynik, nigdy wyjątek), `tray.py` (Win32), `background.py` |

## Co się zmieniło w wersji 1.3 (po zbudowaniu programu)

| Temat | Jak jest zbudowane |
|---|---|
| Strażnik | porównuje **stan**: każdy plik kiedykolwiek dodany w `skins/` ma istnieć w pierwszej wersji (zamiast różnicy `before..after`), więc nic nie umknie przy kilku pushach naraz |
| Wyjątek dla właściciela | lista `WYJATKI` w pliku strażnika pozwala celowo usunąć treść (np. ze względów prawnych) |
| Tabela tekstury | jeden plik `skin-layout.json` dla edytora i miniatur, zamiast dwóch kopii pilnowanych testem |
| Ustawienia | własny, mały parser `.env` (bez `python-dotenv`) |
| Przywracanie | gdy brakuje kopii lokalnej, treść pochodzi z historii repo (`GET /git/blobs`) |
| Konsola | pusta linia jest pomijana (nie zamyka programu); znaki `√` i `×` zamiast `✓` i `✗`, w kolorach |
| Pierwsze uruchomienie | zamiast Notatnika program pyta w konsoli o klucz (i od razu go sprawdza, tworząc pusty obiekt git bez zmiany gałęzi), pseudonim i skróty na pulpicie; `:klucz` zmienia klucz bez restartu |
| Linki do stron | link do strony z obrazkiem (og:image, np. imgur.com/abc) zamienia się na sam obrazek; obrazek ze strony musi mieć wymiary skina, inaczej program wyjaśnia, że to podgląd postaci |
| Celowe usunięcia | program czyta tę samą listę `WYJATKI` co strażnik, więc nie alarmuje i nie przywraca plików usuniętych przez właściciela |
| Aktualizacje | przy starcie (w tle, max 3 s) program sprawdza najnowsze wydanie w repo z kodem i pokazuje link; `CHECK_UPDATES=false` wyłącza. Aktualizacja: rozpakowanie nowej paczki w ten sam folder |
| Wydanie | ręczne uruchomienie workflow buduje paczkę do sprawdzenia bez publikacji |

## Co się zmieniło w wersji 1.2

| Temat | Decyzja |
|---|---|
| Sposób wysyłania | **tryb szybki zaakceptowany** (bezpośredni commit, ~2 s) |
| Repo na kod | założone: [mikoslaf/Norundria_skins_system](https://github.com/mikoslaf/Norundria_skins_system) |
| Testy | bez osobnego repo testowego. Testujemy na tymczasowych gałęziach `test-*` w `Norundria_skins` (rozdział 15) |

## Co się zmieniło w wersji 1.1

| Temat | Wersja 1.0 | Wersja 1.1 (po Twoich odpowiedziach) |
|---|---|---|
| Zakres | konsola + galeria także na telefonie | dwie funkcje, obie na komputerze: **konsola** (główna) i **strona-pomocnik** w przeglądarce. Bez telefonu, kodu QR i PIN-u |
| Dostęp do strony | PIN w sieci Wi-Fi | tylko ten komputer (`localhost`); strona używa tego samego klucza z `.env` co konsola |
| Czas wysyłki | ~30 s (PR + strażnik w GitHub Actions) | **~1,5–2,5 s**, potwierdzone pomiarem (rozdział 3). Bezpośredni commit, ochrona przebudowana (rozdział 6) |
| Metadane | osobny plik JSON obok PNG | wbudowane w PNG (blok iTXt): jeden skin = jeden plik = jedno zapytanie |
| Formaty | 64×64 i 64×32; HD opcjonalnie | wszystkie: 64×32, 64×64 i HD; nietypowe wymiary po potwierdzeniu |
| Migracja plików NPC | opcjonalna | w zakresie (rozdział 9) |
| Klucze dostępu | do decyzji | osobny klucz dla każdej osoby |
| Narzędzie | `uv` albo Poetry | `uv` |
| `skin1.png` | zostaje na zawsze | usunięty 2026-12-13 (był plikiem testowym) |

**Spis treści**

1. Cel i zakres
2. Stan wyjściowy
3. Pomiar czasu i sposób wysyłania
4. Architektura
5. Repozytorium skinów: struktura i nazwy
6. Zasada „tylko dodawanie”
7. Aplikacja: moduły Pythona
8. Funkcja A: konsola
9. Funkcja A: migracja plików NPC
10. Funkcja B: pomocnik w przeglądarce
11. Edytor skinów
12. Konfiguracja (`.env`)
13. Uruchamianie i dystrybucja
14. Bezpieczeństwo
15. Testy
16. Etapy prac
17. Ryzyka
18. Decyzje i otwarte pytania
19. Materiały

---

## 1. Cel i zakres

**Problem.** Linki do skinów z darmowych hostingów obrazów przestają działać albo prowadzą do innego pliku niż wysłany. Na przykład imgbb zapisuje PNG jako WebP, którego Minecraft nie wczyta. NPC w CustomNPC tracą wtedy wygląd.

**Rozwiązanie.** Skiny trzymamy w publicznym repozytorium GitHub `mikoslaf/Norundria_skins`, a do gry wklejamy ich bezpośredni link z `raw.githubusercontent.com`. Program uruchamiany na komputerze użytkownika ma dwie funkcje:

- **A. Konsola.** Działa jak poprzednia wersja programu: wklejasz link albo przeciągasz plik, a po około 2 sekundach masz w schowku trwały link z GitHuba. Do tego hurtowa zamiana linków w plikach NPC, tak jak w wersji 1.0. Do wersji 1.7 była funkcją główną, teraz ma osobny skrót.
- **B. Pomocnik w przeglądarce, czyli galeria (funkcja główna od wersji 1.8).** Strona otwierana na tym samym komputerze. Są w niej:
  - galeria wszystkich skinów;
  - podgląd 3D;
  - kopiowanie linków;
  - dodawanie skinów;
  - klonowanie i edycja;
  - narzędzia: sprawdzanie, kopia zapasowa, historia.

**Zasady nadrzędne**

1. **Nic nie znika.** Raz wydany link działa zawsze. Program nie potrafi usunąć ani podmienić skina. Repo nie pozwala przepisać historii, a każde usunięcie pliku jest automatycznie cofane (rozdział 6).
2. **Szybko.** Wysłanie skina z konsoli zajmuje około 2 s.
3. **Wszystko lokalnie.** Program i strona działają na komputerze użytkownika. Jedyną usługą zewnętrzną jest GitHub.
4. **Prosto.** Uruchomienie to dwuklik w skrót „Norundria Skins” (`galeria.bat`), który otwiera galerię, albo „Norundria konsola” (`start.bat`). Klucz i nick wpisuje się raz, na stronie albo w konsoli. Pozostałe ustawienia są w jednym pliku `.env`.
5. **Ten sam obraz daje ten sam link.** Nazwa pliku zawiera skrót (hash) pikseli, więc duplikaty nie powstają.

**Poza zakresem:**

- telefon i dostęp z innych urządzeń w sieci;
- hostowanie strony w internecie;
- konta użytkowników i hasła: jedynym „logowaniem” jest klucz dostępu od administratora (rozdział 14);
- usuwanie i podmiana skinów.

---

## 2. Stan wyjściowy

| Element | Stan (2026-12-13) | Co z nim robimy |
|---|---|---|
| Ten folder | `origin` wskazuje na `mikoslaf/Norundria_skins_system`; stare repo zostało jako `customnpcfixer` | tu powstaje kod nowego systemu |
| `README.md` | opisuje stary CustomNpcFixer | napiszemy od nowa przy budowie programu |
| `main.py` (obecny, niezacommitowany) | klient imgbb: wykrywanie formatu po magic bytes, konwersja WebP→PNG | `fetch_image`, `detect_format`, `convert_to_png` i `safe_name` przenosimy do `imaging.py` i `naming.py` |
| `main.py` z wersji 1.0 (commit `503ba4a`) | szuka linii z `"SkinUrl"` w plikach `clones/**/*.json`, wysyła link do imgbb i podmienia go tekstowo; między wysyłkami czeka 3 s | ta logika wraca w module migracji (rozdział 9) |
| `pyproject.toml`, `poetry.lock` | Poetry | przechodzimy na `uv` (potwierdzone); `poetry.lock` usuwamy |
| `.env` | stary klucz imgbb (`API_KEY`) | nieużywany. Program rozpozna go i podpowie, co zrobić (rozdział 12) |
| Repo `Norundria_skins` | publiczne, gałąź `main`, 2 commity, **puste** (`skin1.png` usunięty), bez rulesetów | konfigurujemy w Fazie 1 |

**Sprawdzone:**

- `raw.githubusercontent.com` zwraca `Content-Type: image/png`, `Cache-Control: max-age=300` i `Access-Control-Allow-Origin: *`. Minecraft dostaje więc prawdziwy PNG, a przeglądarka może czytać piksele (podgląd 3D, edytor).
- **Link przypięty do commita przetrwał usunięcie pliku.** Po usunięciu `skin1.png` z `main` adres `https://raw.githubusercontent.com/mikoslaf/Norundria_skins/028204855be91fede80ca8a4a4c1e28a2fcfbc3d/skin1.png` dalej zwraca 200.
- Dla pustego repo API drzewa plików zwraca 404. Katalog traktuje to jako „brak skinów”.

**Środowisko:** Python nie jest dostępny w PATH (są tylko skróty Microsoft Store). Zainstalowane są `uv`, Poetry i Node.js. Użytkownicy końcowi najpewniej nie mają Pythona, dlatego uruchamianie idzie przez `uv` (rozdział 13).

---

## 3. Pomiar czasu i sposób wysyłania

Pomiar wykonano 2026-12-13 z tego komputera na repo `Norundria_skins`. Użyto tymczasowych gałęzi, które potem usunięto; `main` nie został zmieniony.

| Operacja | Wynik |
|---|---|
| Wysłanie skina jednym zapytaniem (Contents API, commit od razu na gałęzi) | **1,06–1,19 s** (5 prób) |
| Link `raw` zaraz po wysłaniu | działa od pierwszego zapytania (~0,4 s) |
| Ponowne wysłanie na tę samą ścieżkę bez `sha` | **odrzucone, HTTP 422**: nadpisanie jest niemożliwe |
| Commit przez Git Data API (blob + drzewo + commit + gałąź, 4 zapytania), czyli podstawa wariantu z PR | 2,43–2,60 s |
| Link przypięty do commita (pełny SHA albo skrócony do 12 znaków) | działa od razu |
| Odczyt drzewa repo (sprawdzenie duplikatów) | 0,45 s; warunkowy z ETag: 0,40 s (HTTP 304, nie zużywa limitu API) |

**Wniosek.** Pół minuty w wersji 1.0 brało się wyłącznie z czekania na strażnika w GitHub Actions. Samo wysłanie trwa około 1,1 s.

**Czas w konsoli** (szacunek na podstawie pomiarów):

- pobranie obrazu ze źródła: 0,2–1 s, zależnie od hostingu;
- sprawdzenie duplikatu: 0,45 s, równolegle z pobieraniem;
- wysłanie: 1,1 s.

Razem **około 1,5–2,5 s**.

### Dwa sposoby wysyłania

| | **Tryb szybki** (wybrany) | Tryb pancerny (opcja na później) |
|---|---|---|
| Jak działa | jedno zapytanie: commit prosto na `main` | commit na gałęzi `upload/<id>`, potem PR, strażnik i auto-merge w tle |
| Czas do linku | ~1,5–2,5 s | ~2,5–3,5 s |
| Link | `raw` z `main` (~103 znaki) | przypięty do commita (~139 znaków) |
| Usunięcie pliku z `main` | możliwe tylko dla osoby z kluczem, poza programem; strażnik cofa je automatycznie w około minutę | zablokowane przez repo |
| Historia | nienaruszalna (blokada force-push) | nienaruszalna |
| Złożoność | niska | wysoka: PR-y, auto-merge, śledzenie scalania w tle |

**Decyzja: tryb szybki** (zaakceptowany 2026-12-13). Daje oczekiwane ~2 s. Rezygnujemy w nim tylko z twardej blokady usuwania plików z `main` i zastępujemy ją dwiema rzeczami:

- **nienaruszalną historią:** żadnego skina nie da się wymazać z historii repo;
- **automatycznym przywracaniem:** strażnik cofa każde usunięcie lub podmianę pliku.

Najważniejsze zostaje: sam program fizycznie nie może niczego usunąć ani nadpisać. Kto potrzebuje linków odpornych nawet na chwilowe usunięcie pliku, ustawia `LINK_STYLE=commit` (5.5). Tryb pancerny można włączyć później bez zmiany układu repo i bez psucia wydanych linków (6.3).

**Skrócony SHA w linku** (12 znaków) działa, ale GitHub tego nie dokumentuje, więc się na nim nie opieramy.

---

## 4. Architektura

```
KOMPUTER UŻYTKOWNIKA
  galeria.bat ┐   (w tle, bez czarnego okna)
  start.bat ──┴─► norundria_skins (jeden proces Python)
                   ├─ A. konsola: „wklej link”, „:migruj”        ← tylko ze start.bat
                   ├─ B. pomocnik: serwer 127.0.0.1:8765  ◄────── przeglądarka na tym komputerze (funkcja główna)
                   └─ wspólny rdzeń: obrazy, nazwy, katalog, wysyłanie, cache i plik konta w data/
        │
        │  zapis: GitHub API (klucz z pliku konta) · odczyt: API + raw.githubusercontent.com
        ▼
GITHUB: mikoslaf/Norundria_skins (publiczne)
  commit prosto na main (1 zapytanie, ~1,1 s)
  ruleset: bez force-push · bez usuwania gałęzi       → historia nienaruszalna
  strażnik (GitHub Actions): usunięcie lub zmiana skina → automatyczne przywrócenie + zgłoszenie
        │
        │  https://raw.githubusercontent.com/mikoslaf/Norundria_skins/main/skins/…/….png
        ▼
MINECRAFT / CUSTOMNPC: pobiera skin z linku
```

**Dwa repozytoria**

| Repo | Zawartość | Kto do niego pisze |
|---|---|---|
| `Norundria_skins_system` (kod) | program, strona, poradnik, szablon strażnika | Ty, ręcznie |
| `Norundria_skins` (magazyn) | `skins/**` oraz strażnik w `.github/workflows/` | program (nowe skiny) i strażnik (przywrócenia) |

---

## 5. Repozytorium skinów: struktura i nazwy

```
Norundria_skins/
├── README.md                                  # zasady repo, opis linków
├── skins/
│   ├── <SKIN_FOLDER>/                         # np. npc, npc/miasto, gracze
│   │   └── kowal-jozek--a3f9c1e07b42.png      # obraz z wbudowanymi metadanymi
│   ├── .hidden/                               # (Faza 7) znaczniki ukrycia: <id>.json
│   └── .pancerze/                             # zestawy pancerzy NPC: <id>-<wersja>.json (5.6)
└── .github/workflows/
    └── append-only-guard.yml                  # strażnik; cały kod w pliku YAML (6, W4)
```

### 5.1 Nazwa pliku: `<slug>--<id>.png`

- **id** to pierwsze 12 znaków hex skrótu SHA-256 liczonego z **pikseli**, a nie z bajtów pliku:
  `sha256(b"NSK1" + szerokość.to_bytes(2,"big") + wysokość.to_bytes(2,"big") + piksele_RGBA)`.
  Ten sam obraz zapisany innym programem daje to samo id. Przy 10 000 skinów szansa przypadkowej kolizji wynosi około 2·10⁻⁷. Mimo to przy zgodności id program porównuje jeszcze pełny hash zapisany w metadanych.
- **slug** to nazwa czytelna dla człowieka. Bierzemy ją z nazwy podanej przez użytkownika. Gdy jej nie ma, z nazwy pliku w linku źródłowym, a w ostateczności używamy `skin`.
  - Dozwolone znaki: `a-z`, `0-9` i `-`. Maksymalnie 32 znaki.
  - Polskie znaki zamieniamy na łacińskie (ą→a, ł→l itd.). Litera `ł` nie rozkłada się przez Unicode NFKD, więc potrzebna jest ręczna tabela.
- Separator `--` oddziela slug od id.

### 5.2 Folder: `skins/<SKIN_FOLDER>/`

- Domyślny folder ustawia `SKIN_FOLDER` w `.env`. W konsoli (`:folder`) i na stronie można go zmienić dla pojedynczego wysłania.
- Ścieżka składa się z segmentów `[a-z0-9_-]{1,32}` oddzielonych `/`, maksymalnie 3 poziomy. Nie może zawierać `..` ani zaczynać się od `/`. Wielkie litery zamieniamy na małe.

### 5.3 Metadane wbudowane w PNG

Metadane zapisujemy w bloku `iTXt` o kluczu `norundria` jako JSON w UTF-8. Zwykły blok `tEXt` nie obsługuje polskich znaków. Minecraft i CustomNPC ignorują takie bloki, a id liczymy z pikseli, więc metadane go nie zmieniają.

```json
{
  "schema": 1,
  "id": "a3f9c1e07b42",
  "sha256": "a3f9c1e07b42…(pełne 64 znaki)",
  "name": "Kowal Józek",
  "model": "classic",
  "created_at": "2026-12-13T14:05:00Z",
  "uploaded_by": "Miki",
  "source": { "type": "url", "url": "https://i.ibb.co/…/kowal.png", "parent": null },
  "tool": "norundria-skins/1.0.0"
}
```

- `entity` (od wersji programu 1.1.0): model moba w CustomNPC, czyli `NpcModelData.EntityName`, np. `minecraft:pig`; pusty napis to skin gracza. Skiny sprzed tej wersji nie mają tego pola: ich model zgaduje program przy wyświetlaniu (wersja planu 1.17). Skin moba ma `model` równe `unknown`.
- `model` przyjmuje wartości `classic` (ręce 4 px), `slim` (3 px) albo `unknown`. Wykrywamy go automatycznie po przezroczystości pikseli, których model smukły nie używa (prawa ręka x = 50–51 i 54–55, lewa x = 42–43 i 46–47). To ta sama heurystyka, której używa skinview3d.
- `source.type` przyjmuje wartości:
  - `url`: skin z linku;
  - `file`: skin z dysku;
  - `clipboard`: skin ze schowka (skrót klawiszowy);
  - `editor`: skin sklonowany i zmieniony, wtedy `parent` zawiera id oryginału;
  - `migration`: skin z pliku klonu NPC, wtedy dodatkowe pole `npc_file` zawiera nazwę pliku;
  - `world`: skin NPC postawionego w świecie (9.1), także z polem `npc_file`. W galerii ma osobną grupę „nick (ze świata)”.
- `uploaded_by` to nick z pliku konta (wpisany raz, na ekranie powitalnym albo w konsoli, do 40 znaków). Jest widoczny publicznie, a galeria grupuje po nim skiny. Od wersji 1.7 jest obowiązkowy przy dodawaniu. Puste pole mają tylko skiny sprzed tej wersji: galeria przypisuje je właścicielowi repozytorium (pierwsza część `GITHUB_REPO`, czyli `mikoslaf`). Tak samo traktuje PNG bez metadanych, które mógł wrzucić tylko ktoś z prawem zapisu w repo.
- **Dlaczego nie osobny plik JSON?** Jeden plik to jedno zapytanie (~1,1 s) zamiast kilku. Do tego metadane nigdy nie odłączą się od obrazu.

### 5.4 Formaty

- **Zapis:** PNG RGBA 8-bit z naszym blokiem metadanych. Inne bloki (EXIF, cudze teksty) usuwamy. WebP, JPEG, GIF i BMP konwertujemy do PNG. Przy JPEG wyświetlamy ostrzeżenie o stratnej jakości.
- **Przyjmowane bez pytań** są wszystkie typowe skiny: szerokość W = 64, 128, 256, 512 lub 1024 i wysokość W albo W/2. To obejmuje 64×64, 64×32 i HD.
- **Tekstury mobów 2:1** (np. świnia 64×32) zapisujemy rozciągnięte w pionie do kwadratu, bo CustomNPC na modelu moba psuje każdą prostokątną teksturę (wersja planu 1.17).
- **Inne wymiary**, np. tekstura innego modelu, przechodzą po potwierdzeniu. Konsola pyta „Wysłać mimo to? [t/N]”, strona pokazuje okno z pytaniem.
- **Odrzucamy:** animacje, obrazy szersze lub wyższe niż 2048 px i pliki skina (gotowy PNG) większe niż **2 000 000 bajtów**. Źródło z linku może mieć do 5 MB, bo po zamianie na PNG zwykle maleje.
- **Dlaczego 2 000 000 bajtów?** Tyle przyjmuje CustomNPC 1.16.5 na serwerze. Sprawdziliśmy to w kodzie klasy `ImageDownloadAlt`: skin z linku jest pobierany tylko przy kodzie 200 i `Content-Type: image/png`, a poza grą jednoosobową tylko wtedy, gdy `Content-Length` nie przekracza 2 000 000. Większy plik nie pokaże się w grze, a NPC zostanie bez skina. Przekroczyć go może tylko HD o szerokości 1024 (512×512 to najwyżej ~1,05 MB nawet bez kompresji). Zmierzone: skin 64×64 powiększony do 1024×1024 ma ~26 KB, gładki gradient na całej teksturze 1024×1024 ~126 KB, a 1024×1024 losowych pikseli 4,2 MB.
- **HD w CustomNPC:** ta sama klasa przyjmuje obraz o szerokości równej wysokości albo dwa razy większej i skaluje go według szerokości / 64. Skiny HD działają więc bez żadnych zmian w grze.
- **Nie normalizujemy przezroczystych pikseli.** Gra rysuje warstwę bazową jako nieprzezroczystą, więc „niewidoczny” kolor może być widoczny.

### 5.5 Linki

| `LINK_STYLE` | Przykład | Długość | Uwagi |
|---|---|---|---|
| `raw` | `https://raw.githubusercontent.com/mikoslaf/Norundria_skins/main/skins/npc/kowal-jozek--a3f9c1e07b42.png` | ~103 | działa od razu. Wymaga, żeby plik był na `main`, czego pilnuje strażnik (W4). Podmiana pliku na `main` od razu zmienia skin NPC, aż strażnik go przywróci |
| `commit` (domyślny od wersji 1.15) | `https://raw.githubusercontent.com/mikoslaf/Norundria_skins/<pełny SHA commita>/skins/npc/kowal-jozek--a3f9c1e07b42.png` | ~139 | **niezniszczalny:** działa nawet po usunięciu lub podmianie pliku na `main` (sprawdzone na `skin1.png`) |
| `jsdelivr` | `https://cdn.jsdelivr.net/gh/mikoslaf/Norundria_skins@<SHA>/skins/npc/kowal-jozek--a3f9c1e07b42.png` | ~140 | zapasowy CDN |

- W stylu `commit` nowy skin dostaje commit swojej wysyłki, bez dodatkowego zapytania. Przy duplikacie program ustala commit, który dodał plik (`GET /commits?path=…`), i pamięta go do końca działania.
- Styl `commit` jest domyślny od wersji 1.15 (decyzja właściciela po przeglądzie bezpieczeństwa). `.env` z wcześniejszej instalacji ma wpisane `LINK_STYLE=raw` i tak zostaje, dopóki ktoś go nie zmieni. W galerii przycisk „Kopiuj link stały” jest tylko przy `raw`, bo przy `commit` zwykły link już jest stały.
- Długość akceptowaną przez pole URL w CustomNPC sprawdzamy w Fazie 0 (pytanie Q4). Gdyby pole ucinało 139 znaków, wystarczy `LINK_STYLE=raw`.

### 5.6 Zestawy pancerzy: `skins/.pancerze/<id>-<wersja>.json`

```json
{
  "schema": 1,
  "name": "Straż bramy",
  "labels": ["Straż", "Brama"],
  "author": "Kasia",
  "created_at": "2026-12-28T12:00:00Z",
  "slots": {
    "head2": { "item": "armet", "quality": "dobra" },
    "right-arm2": { "item": "nareczaki", "quality": "slaba" }
  }
}
```

- **id** to 12 losowych znaków hex nadanych przy pierwszym zapisie, a **wersja** to 1, 2, 3… Zestaw to jego plik z najwyższym numerem. Usunięty ma w nim `"removed": true`.
- Miejsca (`slots`), przedmioty i jakości to stałe identyfikatory z `armour-set.js` i `armour.json`. **Raz użytego nie zmieniamy**, bo zapisane zestawy przestałyby go rozpoznawać. Nazwy, punkty, ceny i wagi można zmieniać dowolnie. Przedmiot wycofany z systemu znika z `armour.json` razem z identyfikatorem.

---

## 6. Zasada „tylko dodawanie”

GitHub nie potrafi zablokować usuwania plików i jednocześnie pozwalać na bezpośrednie commity. Wariant z PR z wersji 1.0 blokował usuwanie, ale kosztował około 30 s na każde wysłanie. W trybie szybkim zastępujemy tę blokadę nienaruszalną historią i automatycznym przywracaniem. To jest ta rezygnacja z części zabezpieczeń, na którą się zgodziłeś. Pozostałe warstwy działają tak jak wcześniej.

| # | Warstwa | Co robi |
|---|---|---|
| W1 | Program | może tylko dodawać nowe pliki. Nadpisanie odrzuca sam GitHub (HTTP 422, zmierzone), a usuwania nie ma w kodzie |
| W2 | Klucze | osobny klucz dla każdej osoby, z minimalnymi uprawnieniami. Osoba z kluczem nie zmieni ani nie wyłączy strażnika |
| W3 | Ruleset na `main` | blokuje force-push i usunięcie gałęzi, więc historii nie da się przepisać |
| W4 | Strażnik (GitHub Actions) | po każdym pushu na `main` przywraca usunięte lub zmienione skiny i zakłada zgłoszenie |
| W5 | Kontrola w programie | rejestr znanych skinów, alarm, przywracanie z kopii lokalnej, kopia zapasowa |

### W1: program

- Moduł `github_store.py` jest **jedynym** miejscem, które pisze do GitHuba.
- Skin wysyłamy przez `PUT /contents/…` **bez pola `sha`**. GitHub przyjmuje takie zapytanie tylko dla nowej ścieżki. Istniejącej nie da się w ten sposób nadpisać, co sprawdziliśmy: HTTP 422. Funkcja wysyłająca nie ma nawet parametru `sha`.
- Klient HTTP ma listę dozwolonych wywołań (7.2). `DELETE`, `PUT` ze `sha` i `PATCH` z `force: true` rzucają wyjątek jeszcze przed wysłaniem. Pilnuje tego test jednostkowy.
- Strona nie ma żadnego endpointu usuwania ani edycji skinów. Usunąć można tylko lokalny szkic edytora w `data/szkice`. Metody inne niż GET, HEAD i POST dostają 405.

### W2: klucze (fine-grained personal access tokens)

- Każda osoba dostaje **własny** klucz, wystawiony przez Ciebie (potwierdzone).
- Klucz ma dostęp tylko do repo `Norundria_skins`, z uprawnieniami:
  - `Contents: Read and write`;
  - `Metadata: Read` (ustawia się samo);
  - **nic więcej**.
- Bez `Workflows` właściciel klucza nie może zmienić ani usunąć pliku strażnika, bo GitHub odrzuca zmiany w `.github/workflows/` od kluczy bez tego uprawnienia. Bez `Actions` nie może wyłączyć workflow. Bez `Administration` nie zmieni rulesetu.
- Program odczytuje datę wygaśnięcia klucza z nagłówka odpowiedzi `github-authentication-token-expiration` i ostrzega na 14 dni przed końcem.
- Program ostrzega (i działa dalej), gdy klucz:
  - nie zaczyna się od `github_pat_`, czyli nie jest fine-grained. Klucz klasyczny działa we wszystkich repo właściciela;
  - może pisać w repo z kodem programu. Sprawdza to tak samo jak klucz przy wpisywaniu: tworzy tam pusty obiekt git, którego nie wskazuje żadna gałąź, więc niczego nie zmienia.
- Ostrzeżenie o kluczu pokazuje się przy wpisywaniu klucza (galeria i konsola) oraz na pasku stanu i przy starcie konsoli. Zapisany klucz program sprawdza raz, w tle. Bez odpowiedzi GitHuba ponawia najwyżej co 10 minut.
- Jeśli klucz wycieknie, unieważniasz tylko ten jeden. Pozostali pracują dalej.
- Wszystkie klucze są wystawione z konta właściciela, więc GitHub pokazuje właściciela jako autora commitów. Zgłoszenie strażnika nie wskaże, czyj klucz został użyty.

### W3: ruleset „Ochrona main” (Settings → Rules → Rulesets)

| Ustawienie | Wartość |
|---|---|
| Enforcement status | Active |
| Bypass list | pusta |
| Target branches | domyślna gałąź (`main`) |
| Restrict deletions | ✔ |
| Block force pushes | ✔ |
| Require linear history | ✔ |

Bez wymaganego PR i bez wymaganych checków: to właśnie daje ~2 s. Skoro historii nie da się przepisać, **każdy skin, który kiedykolwiek trafił do repo, zostaje w nim na zawsze**, a linki w stylu `commit` nie mogą przestać działać.

**Require linear history** (od 2026-12-16) blokuje commity typu merge. Strażnik ustala pierwszą wersję pliku z historii (W4). Merge, którego pierwszym rodzicem jest gałąź napastnika, podsunąłby mu podmieniony skin jako oryginał, i strażnik niczego by nie zgłosił. Program i strażnik tworzą tylko zwykłe commity, więc reguła niczego im nie utrudnia.

Dwa dodatkowe rulesety, też z pustą listą obejść:

| Ruleset | Cel | Reguły |
|---|---|---|
| „Blokada nowych gałęzi” | wszystkie gałęzie poza domyślną | Restrict creations |
| „Blokada tagów” | wszystkie tagi | Restrict creations, updates, deletions |

Program pisze tylko na `main`, a strażnik pilnuje tylko `main`. Obca gałąź albo tag mogłyby pokazywać dowolne pliki pod nazwą repozytorium, z dala od strażnika.

Rulesety i ustawienia zakłada skrypt `tools/setup_skins_repo.py` przez API. Ustawienia to: bez Wiki i Projects, a w Actions tylko akcje GitHuba przypięte do commita. Na czas testów ten sam skrypt zakłada drugi, tymczasowy ruleset z regułami usuwania i force-pushy dla gałęzi `test-*`. Testy na żywo tworzą gałąź przez `create_test_branch`: blokada dostaje na kilka sekund wyjątek dla dokładnie tej jednej nazwy.

### W4: strażnik `append-only-guard.yml`

- **Wyzwalacze:** `push` na `main` i na gałęzie testowe `test-*`, `schedule` (co 15 minut) oraz `workflow_dispatch` (uruchomienie ręczne). Strażnik działa zawsze na tej gałęzi, która go uruchomiła. Zgłoszenia z gałęzi testowych mają dopisek `[TEST]`, a test je zamyka. Przy tworzeniu gałęzi nie ma czego porównać, więc strażnik nic nie robi.
- **Uprawnienia `GITHUB_TOKEN`:** `contents: write` (do przywracania), `issues: write` (do zgłoszeń) i `actions: read` (poprzednie uruchomienia, patrz punkt 4).
- **Kolejka:** `concurrency` pozwala na jedno uruchomienie naraz na gałąź. Następne czeka, więc dwa strażniki nie przepychają się przy pushu. Akcja `actions/checkout` jest przypięta do commita, a nie do tagu.
- **Działanie (kontrola stanu):**
  1. Z historii wyznacza pierwszą wersję każdego pliku, jaki kiedykolwiek dodano w `skins/`.
  2. Porównuje ją z aktualnym stanem gałęzi. Brakujące i zmienione pliki (poza listą `WYJATKI`) przywraca jednym commitem. Gdy gałąź w międzyczasie się przesunęła, liczy wszystko od nowa i ponawia.
  3. Zakłada zgłoszenie (issue) „🚨 Naruszenie zasady append-only” z listą plików, a jeśli takie jest otwarte, dopisuje komentarz.
  4. Każdy commit od poprzedniego udanego uruchomienia czyta po kolei, więc anulowane w kolejce uruchomienie niczego nie gubi. Ostrzega zgłoszeniem, gdy w `skins/` przybył plik o błędnej nazwie, niebędący PNG, większy niż 2 MB albo o wymiarach ponad 2048 px. Ostrzega też o każdej zmianie poza `skins/` (np. README), z wyjątkiem `.github/workflows/`. Strażnik niczego tu nie usuwa, bo obowiązuje zasada append-only.
  5. Na `main` przy każdym uruchomieniu sprawdza stan, który ma trwać: reguły z W3 (także blokadę nowych gałęzi), brak tagów, brak innych gałęzi niż `main` i `test-*` oraz brak merge'y w historii. Takie zgłoszenie powstaje raz i nie dostaje komentarza co 15 minut.
- Sprawdzanie stanu zamiast różnicy sprawia, że kilka pushy naraz albo pominięte uruchomienie niczego nie gubi.
- **Cały kod strażnika siedzi w pliku YAML**, a nie w osobnym skrypcie. Pliki w `.github/workflows/` są chronione uprawnieniem `Workflows`, którego klucze nie mają. Osobny skrypt, np. w `.github/scripts/`, mógłby zmienić każdy, kto ma klucz.
- Commity przywracające robione przez `GITHUB_TOKEN` nie uruchamiają kolejnych workflow, więc nie powstaje pętla.
- Reguły sprawdza przez `GET /repos/{owner}/{repo}/rules/branches/main`, a blokadę gałęzi przez to samo zapytanie dla nazwy, której nikt nie tworzy (`straznik-sprawdza-blokade`). GitHub wyłącza zaplanowane workflow po 60 dniach bez aktywności w repo, ale wyzwalacz `push` działa zawsze, a każde wysłanie skina jest aktywnością.
- **Zmierzony czas przywrócenia:** około 10 s. Commit z `[skip ci]` omija uruchomienie po pushu; naprawi to następny push albo najpóźniej kontrola co 15 minut. Wcześniej zauważy to program i szturchnie strażnika pustym commitem (W5).

### W5: kontrola w programie

- **Lokalny rejestr** `data/known_skins.json` przechowuje ścieżkę i sha bloba każdego skina, jaki program kiedykolwiek widział.
  - Przy starcie i przy każdym odświeżeniu katalogu program porównuje rejestr z repo.
  - Brakujący lub zmieniony plik wywołuje czerwony komunikat i przycisk „Przywróć z kopii lokalnej”. Przywrócenie to zwykłe dodanie pliku.
- **Szturchnięcie strażnika:** przy brakującym albo zmienionym skinie (pasek stanu, Narzędzia → Sprawdź, start konsoli, `:sprawdz`) program robi w tle pusty commit na `main` („Sprawdzenie strażnika: …”), który uruchamia strażnika od razu. Najwyżej raz na daną szkodę i raz na 15 minut z jednego programu. Commit ma to samo drzewo co `main`, a gałąź przesuwa się tylko do przodu (7.2).
- **Kontrola reguł:** program sprawdza aktywne reguły `main` (usuwanie, force-push, liniowa historia). Gdy którejś brakuje, wyświetla ostrzeżenie „Ochrona repozytorium jest wyłączona”.
- **Kopia zapasowa:** polecenie `:kopia` (albo przycisk na stronie) pobiera archiwum całego repo do `data/backup/`. Archiwum idzie prosto na dysk i ma limit 1 GB.
- **Niezaufana treść repo:** plik w repo mógł dodać każdy z kluczem, więc:
  - program nie pobiera plików większych niż 2 MB (rozmiar z drzewa GitHuba);
  - nie pokazuje plików o wymiarach ponad 2048 px, które sprawdza w nagłówku, zanim zdekoduje obraz;
  - każde pobranie ma limit bajtów, także archiwum całego repo (200 MB, większe pobiera plik po pliku);
  - duplikat uznaje tylko wtedy, gdy plik w repo ma te same piksele, liczone z pliku, a nie z metadanych. Pod cudzym identyfikatorem mógł trafić inny obrazek: wysyłanie zgłasza wtedy konflikt, a migracja zostawia takiego NPC bez zmian.

### Kto może co

| Kto | Czy usunie lub podmieni skin? | Co się wtedy dzieje |
|---|---|---|
| Każdy użytkownik programu (konsola, strona, migracja) | **nie**, to technicznie niemożliwe (W1) | nic |
| Osoba z kluczem, która napisze własny skrypt | może dodać commit usuwający lub zmieniający plik na `main` | strażnik przywraca plik w około minutę i zakłada zgłoszenie (push z `[skip ci]`: gdy program to zauważy i go szturchnie, najpóźniej w 15 minut). Linki `commit` (domyślne) działają cały czas, linki `raw` mogą do chwili przywrócenia nie działać albo pokazywać podmieniony obrazek |
| Ktokolwiek, przez przepisanie historii albo usunięcie gałęzi `main` | **nie** (W3) | nic |
| Ktoś, kto zdobył cudzy klucz | jak wyżej, do tego może dodawać niechciane skiny | unieważniasz ten jeden klucz |
| Właściciel repo | może wyłączyć ruleset albo usunąć repo | 2FA na koncie, kopie zapasowe, alarm w programie i kontrola co 15 minut |

### 6.3 Tryb pancerny (do włączenia w przyszłości)

Jeśli kiedyś twarda blokada okaże się ważniejsza niż sekunda różnicy:

- ruleset dostaje „Require a pull request” oraz wymagany check strażnika (`pull_request_target`);
- program wysyła commit na gałąź `upload/<id>` i od razu zwraca link przypięty do tego commita (~2,5–3,5 s);
- PR powstaje i scala się w tle, metodą squash albo rebase: reguła „Require linear history” (W3) odrzuca merge commit;
- klucze dostają dodatkowo uprawnienie `Pull requests: Read and write`.

Układ repo się nie zmienia, a wszystkie wcześniej wydane linki działają dalej.

---

## 7. Aplikacja: moduły Pythona

```
Norundria_skins_system/
├── PLAN.md · PORADNIK.md · README.md
├── .env.example                        # wzór ustawień; start.bat kopiuje go do .env
├── pyproject.toml · uv.lock · .python-version
├── start.bat · galeria.bat · start.sh  # uruchamianie dwuklikiem
├── w_tle.bat                           # program w tle: ikonka przy zegarze i skrót klawiszowy
├── norundria_skins/
│   ├── __main__.py                     # python -m norundria_skins [--galeria | --w-tle [--cicho]]
│   ├── config.py                       # .env → Settings, walidacja, komunikaty po polsku
│   ├── account.py                      # konto: klucz i nick w data/konto.bin (DPAPI), obcy plik usuwa
│   ├── imaging.py                      # pobieranie, format, PNG RGBA, wymiary, model, hash
│   ├── metadata.py                     # zapis i odczyt bloku iTXt „norundria”
│   ├── naming.py                       # slug (polskie znaki), folder, ścieżki, linki
│   ├── github_store.py                 # JEDYNY moduł piszący do GitHuba (W1), z allowlistą
│   ├── catalog.py                      # lista skinów, metadane, cache w data/, ETag
│   ├── uploader.py                     # wysyłanie: wspólne dla konsoli, migracji i strony
│   ├── drafts.py                       # szkice edytora na dysku (data/szkice, PNG)
│   ├── factions.py                     # kolory frakcji edytora (data/kolory_frakcji.json)
│   ├── armour.py                       # wspólne zestawy pancerzy NPC w repo skinów (wersja 1.21)
│   ├── migrate.py                      # migracja plików NPC i świata (rozdział 9)
│   ├── clones.py                       # naprawa klonów: wycięcie obrysu BoundingBox (9.3)
│   ├── nbt.py                          # binarny NBT i pliki regionów, zapis bajt w bajt
│   ├── world.py                        # świat: NPC w plikach .mca/.dat, blokada session.lock
│   ├── integrity.py                    # rejestr, kontrola reguł, przywracanie, kopia
│   ├── cli.py                          # funkcja A: konsola
│   ├── wizard.py                       # sprawdzanie klucza, pytania w konsoli, skróty na pulpicie
│   ├── terminal.py                     # kolory w konsoli
│   ├── updates.py                      # nowa wersja na GitHubie, aktualizacja z galerii (wątek i stan)
│   ├── selfupdate.py                   # paczka: pobranie, sprawdzenie, podmiana plików z kopią, restart
│   ├── hotkey.py                       # HOTKEY z .env → klawisze dla Windows
│   ├── clipboard.py                    # odczyt schowka (tekst, HTML, PNG, pliki) i rozpoznanie zawartości
│   ├── quick.py                        # wysyłka ze schowka jednym skrótem
│   ├── tray.py                         # ikonka przy zegarze, menu, powiadomienia, skrót (Win32, ctypes)
│   ├── background.py                   # menu ikonki, autostart, tryb w tle, pilnowanie końca sesji
│   ├── games.py                        # foldery gry na tym komputerze (migracja i sesje)
│   ├── spelling.py                     # korektor polskiej pisowni (Windows), słownik i odmiana (wersja 1.19)
│   ├── grammar/                        # brakujące przecinki i złe formy słów (wersja 1.20)
│   │   ├── __init__.py                 # zdanie → podpowiedzi, progi pewności
│   │   ├── lexicon.py                  # czym jest słowo i z czym można je pomylić (słownik Morfologik)
│   │   ├── model.py                    # cechy miejsca w zdaniu i sumy wag
│   │   └── files/                      # słownik, listy i wagi + LICENCJE.txt
│   ├── sessions/                       # raporty z sesji RP (wersja 1.18)
│   │   ├── logs.py                     # logi gry → jedna oś czasu, tylko fabuła i fakty
│   │   ├── detect.py                   # granice sesji, kto prowadził, gracze i NPC
│   │   ├── report.py                   # zapis rozmowy, nagrody, tekst na Discorda, podział na wiadomości
│   │   ├── ai.py                       # modele do wyboru, polecenie dla AI, czytanie odpowiedzi
│   │   ├── gemini.py                   # darmowe modele Google
│   │   ├── claude.py                   # płatne modele Anthropic
│   │   ├── discord.py                  # opcjonalny webhook
│   │   ├── store.py                    # data/sesje i zaszyfrowane data/sesje.bin
│   │   └── service.py                  # to, z czego korzysta strona i praca w tle
│   └── web/                            # funkcja B: pomocnik
│       ├── server.py                   # FastAPI: API + pliki statyczne, tylko 127.0.0.1
│       ├── security.py                 # sprawdzanie Host/Origin, limit metod
│       ├── thumbnails.py               # miniatury: widok z przodu (Pillow)
│       ├── migration.py                # migracja z galerii: wybór folderu, praca w tle, postęp (9.2)
│       ├── repair.py                   # naprawa klonów z galerii: foldery, podsumowanie, wynik (9.3)
│       ├── session_routes.py           # API zakładki „Sesje”
│       ├── writing_routes.py           # API zakładki „Pisanie”
│       ├── armour_routes.py            # API zakładki „Pancerze”
│       └── static/
│           ├── index.html · app.css
│           ├── js/ app.js · gallery.js · details.js · add.js · tools.js · migrate.js · clones.js · viewer.js
│           │       editor.js · paint.js · skin-layout.js · drafts.js · api.js · ui.js · setup.js · update.js
│           │       recolor.js (liczenie przebarwienia) · recolor-tool.js (panel) · factions.js
│           │       guide.js (zakładka „Poradnik”) · guide-text.js (jej treść)
│           │       sessions.js · session-report.js · session-log.js · session-settings.js · session-text.js
│           │       writing.js (zakładka „Pisanie”) · chat-text.js (podział na wiadomości)
│           │       armour.js (zakładka „Pancerze”) · armour-set.js (miejsca, zasady i liczenie)
│           ├── armour.json             # przedmioty, punkty, ceny i wagi z „Cennika 3.0”
│           ├── skin-layout.json        # układ tekstury (edytor i miniatury)
│           └── vendor/ skinview3d.bundle.js + LICENSE (MIT)
├── skins_repo/                         # szablon repo skinów: README + strażnik
│   ├── README.md
│   └── .github/workflows/append-only-guard.yml
├── tools/
│   ├── setup_skins_repo.py             # wgrywa szablon, zakłada ruleset
│   ├── train_grammar.py                # uczy modele z grammar/ (potrzebne tylko do ich zmiany)
│   └── test_*_live.py                  # testy na prawdziwym GitHubie (gałęzie test-*)
├── tests/
└── data/                               # w .gitignore: cache, rejestr, historia, kopie, raporty, szkice, sesje, słownik, konto.bin
```

`.gitignore` dostaje dodatkowo `.venv/`, `data/` i `__pycache__/`.

### 7.1 `imaging.py`

- `fetch(url)`:
  - przyjmuje tylko `http` i `https`;
  - wysyła nagłówki „przeglądarkowe” z obecnego `main.py`, bez `image/webp` w `Accept`;
  - ma timeout 20 s i pobiera strumieniowo z limitem 5 MB;
  - blokuje adresy prywatne i lokalne (ochrona przed SSRF, ważna przy migracji, bo linki z plików NPC mogą prowadzić gdziekolwiek).
- `load(bytes)` wykrywa format po magic bytes, ustawia `Image.MAX_IMAGE_PIXELS` jako ochronę przed „bombą dekompresyjną” i odrzuca animacje.
- `normalize(img)` zapisuje RGBA 8-bit z `optimize=True`.
- `classify(img)` zwraca „typowy skin” albo „nietypowe wymiary” (5.4).
- `detect_model(img)` i `pixel_hash(img)` działają według 5.3 i 5.1.

### 7.2 `github_store.py`: pełna lista dozwolonych wywołań

| Operacja | Wywołanie |
|---|---|
| sprawdzenie duplikatów | `GET /repos/{o}/{r}/git/trees/{branch}?recursive=1` z `If-None-Match` |
| głowa gałęzi | `GET /repos/{o}/{r}/git/ref/heads/{branch}` |
| aktywne reguły | `GET /repos/{o}/{r}/rules/branches/{branch}` |
| **wysłanie skina** | `PUT /repos/{o}/{r}/contents/skins/…` **bez `sha`**, tylko ścieżki w `skins/` |
| migracja hurtowa (jeden commit) | `POST …/git/blobs`, `POST …/git/trees` (z `base_tree`), `POST …/git/commits`, `PATCH …/git/refs/heads/{branch}` z `force: false` |
| commit, który dodał plik (styl `commit`) | `GET /repos/{o}/{r}/commits?path=…&per_page=1` |
| kopia zapasowa | `GET /repos/{o}/{r}/zipball/{branch}` |
| szturchnięcie strażnika (pusty commit, W5) | `GET …/git/ref/heads/{branch}`, `GET …/git/commits/{sha}`, `POST …/git/commits` z tym samym drzewem, `PATCH …/git/refs/heads/{branch}` z `force: false` |
| sprawdzenie klucza | `POST …/git/blobs` z pustą treścią; to samo w repo kodu, żeby wykryć klucz z zapisem tam (W2) |

- Konflikt przy jednoczesnych wysyłkach (HTTP 409) kończy się jedną ponowną próbą. HTTP 422 oznacza, że plik o tej ścieżce już jest, więc program zwraca jego link.
- Odpowiedzi 304 nie zużywają limitu API. Limit z kluczem wynosi 5000 zapytań na godzinę. Bez klucza program jest zablokowany (rozdział 14) i nie czyta repozytorium.
- GitHub osobno ogranicza zapytania tworzące treść, według dokumentacji do około 80 na minutę i 500 na godzinę. Pojedyncze wysyłki są daleko od tego limitu. Migracja hurtowa tworzy bloby w tempie najwyżej 60 na minutę (rozdział 9).

### 7.3 `catalog.py`

- Lista skinów to drzewo `main` przefiltrowane do `skins/**/*.png`. Metadane program czyta z bloku iTXt.
- **Pierwsze uruchomienie:** jedno pobranie archiwum `zipball` wypełnia cache `data/cache/` wszystkimi skinami naraz. Później program dociąga tylko nowe pliki.
- Pliki w repo się nie zmieniają, więc cache nigdy nie wymaga unieważniania.
- Odświeżanie: przy starcie, po każdym wysłaniu i w tle co 60 s, z ETag.
- Puste repo, dla którego API zwraca 404 na drzewo, oznacza pusty katalog.
- `Skin.person(owner)` to nick z `uploaded_by` albo właściciel repo, gdy pole jest puste; `Skin.group(owner)` dokleja do niego „(ze świata)” dla `source.type: "world"`. Skin bez wczytanych metadanych nie ma grupy.

---

## 8. Funkcja A: konsola

```
Norundria Skins
Repo: mikoslaf/Norundria_skins · folder: npc · klucz: OK (ważny do 2027-12-01) · nick: Miki
Galeria w przeglądarce: http://localhost:8765 (wpisz :g, żeby otworzyć)
Wklej link albo przeciągnij plik PNG do okna. Pomoc: :pomoc

Link do zamiany: https://i.ibb.co/abc123/kowal.png Kowal Józek
  ✓ WebP 64×64 → PNG (3,1 KB), model: klasyczny
  ✓ Wysłano w 1,8 s — link skopiowany do schowka:
    https://raw.githubusercontent.com/mikoslaf/Norundria_skins/main/skins/npc/kowal-jozek--a3f9c1e07b42.png

Link do zamiany: https://i.imgur.com/xyz.png
  ✓ Ten skin już jest w repo („Kowal Józek”, 2026-12-13) — link skopiowany do schowka.
```

**Co dzieje się w tych ~2 sekundach:**

1. Pobranie obrazu. Równolegle program odświeża katalog warunkowym zapytaniem z ETag.
2. Sprawdzenie formatu, konwersja do PNG RGBA, policzenie id, wbudowanie metadanych.
3. Szukanie id w katalogu. Jeśli skin już jest, program od razu zwraca jego link.
4. Jedno zapytanie `PUT` (~1,1 s).
5. Link do schowka, wpis w `data/history.csv` i w rejestrze.

**Wejście:**

- `link [nazwa]` albo ścieżka pliku. Przeciągnięcie pliku do okna wkleja jego ścieżkę; program obcina wtedy cudzysłowy.
- Obraz o nietypowych wymiarach wywołuje pytanie „Wysłać mimo to? [t/N]”.

**Polecenia:**

| Polecenie | Działanie |
|---|---|
| `:folder <nazwa>` | zmienia folder do końca sesji |
| `:g` lub `:galeria` | otwiera pomocnika w przeglądarce |
| `:migruj [ścieżka]` | migracja plików NPC (rozdział 9) |
| `:sprawdz` | integralność repo i stan ochrony |
| `:kopia` | kopia zapasowa |
| `:klucz` | wpisanie lub zmiana klucza: sprawdzany od razu, zapisywany zaszyfrowany w pliku konta; bez nicku od razu pyta też o nick |
| `:historia` | ostatnie wysłane skiny i ich linki |
| `:skroty` | skróty na pulpicie |
| `:ustawienia` | otwiera `.env` w Notatniku |
| `:pomoc` | lista poleceń |
| `:koniec` | koniec pracy |

- **Bez klucza albo nicku** konsola przyjmuje tylko `:klucz`, `:g`, `:pomoc`, `:ustawienia`, `:skroty` i `:koniec`; bez samego nicku link, plik albo Enter od razu uruchamiają pytanie o nick. Na resztę odpowiada np. „× Żeby korzystać z programu, wpisz klucz dostępu od administratora. Użyj polecenia :klucz albo zrób to w galerii (:g).” Uruchomiona jako pierwsza, przed galerią, od razu pyta o klucz i nick. Klucz wpisany w tym czasie na stronie odblokowuje konsolę przy następnym poleceniu.
- **Komunikaty błędów** piszemy prostym językiem, np. „Ten link nie prowadzi do obrazka (serwer zwrócił stronę HTML)” albo „Klucz przestał działać: wygasł albo administrator go cofnął”.
- **Polskie znaki:** `start.bat` ustawia w konsoli UTF-8 (`chcp 65001`, `PYTHONUTF8=1`).

---

## 9. Funkcja A: migracja plików NPC

Migracja zamienia stare linki (imgur, imgbb i inne) w plikach klonów CustomNPC na linki z GitHuba. Logika pochodzi z wersji 1.0: szukamy wpisów `"SkinUrl"` w plikach `*.json`.

```
Link do zamiany: :migruj
  Folder: D:\Serwer\world\customnpcs\clones
  Przeszukano 97 plików — znaleziono 120 różnych linków do skinów:
    96 do przeniesienia · 8 już z GitHuba (pomijam) · 16 nie działa (te pliki zostaną bez zmian)
  Zrobić kopię folderu i zamienić linki? [t/N] t
  ✓ Kopia folderu: D:\Serwer\world\customnpcs\clones_kopia_2026-12-13_1530
  ✓ Pobrano i sprawdzono 96 skinów
  ✓ Wysłano w jednym commicie (2 min 10 s — tempo ogranicza GitHub)
  ✓ Zamieniono linki w 81 plikach. Raport: data\migracje\2026-12-13_1530.csv
```

**Zasady:**

1. **Skąd:** folder z `NPC_FOLDER` w `.env` albo podany w poleceniu. Można też przeciągnąć folder do okna. Program przeszukuje go rekurencyjnie, tak jak wersja 1.0.
2. **Co:** pliki klonów to tekstowy zapis NBT (np. `"ReturnToStart": 1b`), a **nie** czysty JSON. Dlatego nie parsujemy ich jako JSON, tylko szukamy tekstowo każdego wystąpienia `"SkinUrl"\s*:\s*"…"`. Wersja 1.0 brała tylko pierwsze wystąpienie w pliku.
3. **Pomijamy:** puste wpisy, linki, które już prowadzą do naszego repo, i adresy inne niż http(s).
4. **Najpierw podsumowanie** bez zmian w plikach (próba na sucho), potem pytanie o zgodę.
5. **Kopia całego folderu** przed jakąkolwiek zmianą.
6. **Pobieranie** najwyżej 4 linków naraz. Różne linki z tym samym obrazem dostają ten sam skin, a skin już obecny w repo nie jest wysyłany drugi raz.
7. **Wysyłanie jednym commitem** przez Git Data API. Bloby tworzymy w tempie najwyżej 60 na minutę ze względu na limity GitHuba. Commit dodaje wyłącznie nowe pliki (`base_tree`), a gałąź przesuwamy bez wymuszania (`force: false`).
8. **Zamiana tekstowa:** dokładny stary link zamieniamy na nowy. Zachowujemy kodowanie UTF-8 i końce linii. Każdy plik zapisujemy atomowo: najpierw do pliku tymczasowego, potem podmiana.
9. **Raport CSV** w `data/migracje/` z kolumnami: plik, stary link, nowy link, status (`zamieniono`, `już z GitHuba`, `nie działa`, `pominięto`). Na ekranie podsumowanie liczbowe, jak w wersji 1.0.
10. **Ponowne uruchomienie jest bezpieczne:** linki już przeniesione są pomijane.

**Uwagi:**

- Najlepiej migrować przy **wyłączonym serwerze**, bo CustomNPC może trzymać klony w pamięci i nadpisać pliki.
- Skiny, które imgbb zapisał jako stratny WebP, mogą mieć lekko gorszą jakość. W raporcie oznaczamy je jako „źródło WebP”. Jeśli masz oryginał, lepiej wysłać go osobno.
- NPC już postawione w świecie: rozdział 9.1.

### 9.1 NPC postawione w świecie

Gdy podany folder zawiera `level.dat`, `:migruj` traktuje go jako świat. Przebieg jest ten sam (sprawdzenie na sucho, zgoda, kopia, wysyłka, zamiana, raport). Różnice:

1. **Gdzie:** pliki `*.mca` i `*.dat` w całym folderze świata. W każdym chunku zawierającym `SkinUrl` czytamy całe drzewo NBT i bierzemy każdy COMPOUND z napisem `SkinUrl`. Nazwa skina pochodzi z pola `Name` NPC. Pliki `*.json` w świecie zmieniamy tekstowo, jak klony. Tylko pole o nazwie dokładnie `SkinUrl` (CustomNPC): skiny graczy z MorePlayerModels (`CustomSkinUrl`) zostają bez zmian.
2. **Blokada:** od sprawdzenia do końca zmian program trzyma blokadę `session.lock`, tak jak gra (Java: `FileChannel.tryLock()`, u nas `msvcrt.locking` albo `fcntl.lockf`). Świat otwarty w grze lub na serwerze: komunikat i nic się nie dzieje. Gry sprzed 1.16 tego pliku nie blokują, więc wtedy trzeba po prostu pamiętać o wyłączeniu serwera.
3. **Zapis bajt w bajt:** fragment, którego zapis nie odtwarza dokładnie oryginału, nie jest zmieniany. Po podmianie linków cofamy je na próbę i porównujemy z oryginałem. Nowy plik regionu sprawdzamy w pamięci: zmienione chunki mają mieć nową treść, a pozostałe te same bajty w tym samym miejscu.
4. **Układ pliku jak w grze:** chunk, który się mieści, zostaje na miejscu, a większy idzie na koniec pliku. Ponad 255 sektorów: osobny plik `c.X.Z.mcc`. Zmienionym chunkom ustawiamy czas zapisu.
5. **Kopia:** tylko pliki, które zmienimy (z ich `.mcc`), w tych samych podfolderach, w `<świat>_kopia_<data>` obok świata. W `saves` taka kopia nie pojawia się na liście światów, bo nie ma `level.dat`.
6. **Raport:** wiersz na każdego NPC, np. `region\r.-1.0.mca: Adept (-246 66 181)`, a także fragmenty, których nie dało się odczytać.
7. **Duże światy:** pliki czytamy równolegle (rozpakowywanie zlib działa poza GIL), a konsola przy ponad 100 plikach pokazuje postęp co 10%.
8. **Grupa w galerii:** skiny ze świata mają `source.type: "world"`, więc w galerii trafiają do grupy „nick (ze świata)”, osobno od skinów dodanych ręcznie i z Mob Clonera.

### 9.2 Migracja w galerii (Narzędzia)

Panel „Migracja NPC” korzysta z tych samych funkcji `migrate.analyze` i `migrate.apply` co konsola. Moduł `web/migration.py` dodaje wybór folderu, pracę w tle i podsumowanie dla strony, a `static/js/migrate.js` rysuje panel.

1. **Wybór folderu:**
   - przycisk „Wybierz folder…” uruchamia okno wyboru folderu z tkinter w osobnym procesie (`python -I`, `CREATE_NO_WINDOW`, niewidoczne okno główne „zawsze na wierzchu”). Zapytanie czeka na wybór, a drugie okno naraz dostaje 409;
   - lista miejsc: ostatnio sprawdzane foldery (`data/migracje/ostatnie.json`, 5 najnowszych), światy z `saves` (najnowsze najpierw, najwyżej 30 na launcher) i `customnpcs/clones` w folderach gry: `%APPDATA%\.minecraft`, instancje Prism Launchera, profile Modrinth, instancje CurseForge; do tego `NPC_FOLDER`;
   - wklejona ścieżka: bez cudzysłowów z „Kopiuj jako ścieżkę”, ze zmiennymi środowiskowymi; ścieżka do `level.dat` oznacza jego folder; ścieżka względna albo do pliku: komunikat.
2. **Folder z kilkoma rzeczami w środku** (serwer, `.minecraft`, `customnpcs`): strona pokazuje do wyboru światy i klony, a na żądanie także cały folder (tylko pliki tekstowe NPC).
3. **Praca w tle:** jedna migracja naraz w wątku programu. Etapy: `scanning` (przeglądanie świata), `checking` (pobieranie obrazków), `ready` (podsumowanie czeka na zgodę), `backup`, `upload`, `rewrite`, potem `done`, `failed` albo `cancelled`. Stan jest w pamięci programu, więc przetrwa przejście do galerii i zamknięcie karty, ale nie zamknięcie programu.
4. **Przerywanie:** do początku etapu `rewrite` żaden plik NPC się nie zmienia, więc „Przerwij” działa w etapach `scanning`, `checking`, `backup` i `upload`. Przerwane sprawdzanie nie pobiera już kolejnych obrazków (`cancel_futures`); przerwana wysyłka zostawia tylko kopię, a strona podaje jej ścieżkę.
5. **Nic do przeniesienia:** bez pytania o zgodę program zapisuje sam raport, tak jak konsola.
6. **Wynik:** liczby jak w konsoli, kopia i raport z przyciskiem „Otwórz” (Eksplorator albo domyślny program; otworzyć da się tylko folder, kopię i raport bieżącej migracji), lista zmienionych plików do wgrania na serwer (przy świecie: pliki inne niż w kopii, także osobne chunki `.mcc`) i podpowiedzi: klony obok świata albo pozostałe światy serwera. Po migracji strona odświeża historię wysyłek.
7. **Błędy:** świat otwarty w grze, brak dostępu do pliku i błąd GitHuba dają komunikat z dopiskiem „Pliki NPC są bez zmian”, gdy nic się nie zmieniło; nieoczekiwany błąd trafia do `data/errors.log`.

### 9.3 Naprawa klonów (Narzędzia)

Panel „Naprawa klonów” naprawia klony, po których postawieniu NPC znika (tabela wersji 1.11). Moduł `clones.py` wycina obrys, `web/repair.py` dodaje listę folderów, podsumowanie i wynik, a `static/js/clones.js` rysuje panel. Linków do skinów to narzędzie nie zmienia: od tego jest migracja.

1. **Pliki:** `*.json` w wybranym folderze i w jego podfolderach (zakładki Mob Clonera: `clones/1`, `clones/2`…), bez kopii zrobionych przez program (`*_kopia_*`).
2. **Odczyt:** mały parser tekstowego NBT: obiekty, listy, tablice z typem (`[I; …]`), teksty w `"…"` i `'…'` ze znakami ucieczki, BOM na początku. Obrys to pole `BoundingBox` z listą dokładnie sześciu liczb. Teksty, w których tylko pojawia się to słowo (np. skrypty), zostają bez zmian. Plik bez słowa `BoundingBox` nie jest w ogóle analizowany.
3. **Wycięcie:** wpis w środku obiektu znika razem z wcięciem i przecinkiem po nim, a ostatni wpis razem z przecinkiem przed nim. Potem plik czytamy drugi raz i porównujemy z oryginałem bez obrysów. Przy różnicy albo błędzie odczytu plik zostaje bez zmian.
4. **Kolejność:** sprawdzenie (niczego nie zmienia), podsumowanie z listą klonów do naprawy, zgoda, kopia całego folderu, zapis przez plik tymczasowy. Plik zmieniony między sprawdzeniem a zapisem (np. klon zapisany w grze od nowa) jest czytany jeszcze raz. Kopia nie powstaje, gdy nie ma czego naprawiać; gdy nie da się jej zrobić, żaden plik się nie zmienia.
5. **Wynik:** liczba naprawionych klonów, kopia z przyciskiem „Otwórz”, lista zmienionych plików (do wgrania na serwer) i podpowiedzi: NPC, które już zniknęły, trzeba postawić jeszcze raz, a nowe klony mogą mieć obrys znowu (RandomPatches). Wynik zostaje w pamięci programu do „Sprawdź inny folder”; otworzyć da się tylko folder klonów i kopię z ostatniej naprawy.

---

## 10. Funkcja B: pomocnik w przeglądarce

**Otwieranie:**

- Serwer startuje automatycznie razem z programem, w tle albo obok konsoli, tylko na `127.0.0.1`.
- `galeria.bat` (skrót „Norundria Skins”) uruchamia program w tle, bez czarnego okna, i od razu otwiera przeglądarkę. Jeśli program już działa, tylko otwiera przeglądarkę. `w_tle.bat` otwiera ją sam tylko wtedy, gdy trzeba wpisać klucz albo nick.
- W konsoli wystarczy polecenie `:g`. Adres `http://localhost:8765` można też dodać do zakładek.
- Strona korzysta z tego samego klucza co konsola (z pliku konta, rozdział 14). Nie ma PIN-u, kodu QR ani hasła. Przeglądarka wysyła klucz tylko raz, przy wpisywaniu, a serwer nigdy go nie odsyła.

**Ekran powitalny** (bez klucza albo nicku; zastępuje całą stronę, menu jest ukryte):

- tytuł mówi, czego brakuje: „Witaj w Norundria Skins” (pierwsze uruchomienie), „Wpisz swój klucz” (plik konta z innego komputera usunięty), „Potrzebny nowy klucz” (GitHub odrzucił klucz; nick jest już wpisany), „Jeszcze tylko nick”;
- pola: klucz (zakryty, z przyciskiem „Pokaż”), nick (do 40 znaków) i pole wyboru skrótów na pulpicie, gdy ich brak; pod spodem zdanie, gdzie i jak zapisuje się klucz;
- serwer sprawdza klucz na GitHubie przed zapisem. Zły format, odrzucony klucz, brak internetu i pusty nick dają komunikat przy polu, a nic się nie zapisuje;
- po zapisie od razu widać galerię. Klucz wpisany w konsoli odblokowuje stronę po powrocie do karty;
- gdy klucz przestanie działać w trakcie pracy (np. przy wysyłce), strona od razu przechodzi do ekranu „Potrzebny nowy klucz”. Autozapis szkiców działa także bez klucza.

**Ekrany**, zaprojektowane pod komputer (mysz i klawiatura):

- **Galeria:**
  - siatka miniatur, wyszukiwarka po nazwie, folderze i grupie (`/` przenosi do niej kursor), sortowanie: najnowsze albo nazwa;
  - wiersz **Osoba**: „wszyscy” i grupy osób z liczbą skinów (5.3, 7.3), alfabetycznie, bez rozróżniania wielkości liter. Wybrana grupa jest w adresie `#/?osoba=<nick>` (`history.replaceState`, bez nowego wpisu w historii) i zostaje zapamiętana do przeładowania strony, jak folder. Nieznana osoba w adresie kasuje filtr;
  - wiersz **Folder** z filtrem folderów;
  - na każdej karcie wymiary (64×64, 64×32, HD), nick (kliknięcie pokazuje skiny tej grupy) i przycisk „Kopiuj link”;
  - wklejenie linku (**Ctrl+V**) w dowolnym miejscu strony otwiera „Dodaj” z tym linkiem;
  - przeciągnięcie pliku PNG na stronę też otwiera „Dodaj”.
- **Szczegóły skina:**
  - podgląd 3D: obrót myszą, przybliżanie kółkiem;
  - przełączniki: animacja (stoi / idzie / biegnie), warstwa zewnętrzna, model klasyczny lub smukły;
  - dane: nazwa, folder, wymiary, model, data, „Dodane przez” (link do grupy w galerii), źródło, „sklonowany z …”;
  - przyciski: Kopiuj link · Kopiuj link stały (styl `commit`) · Pobierz PNG · Klonuj i edytuj · Otwórz na GitHubie.
- **Dodaj:** link albo plik → podgląd 3D → nazwa i folder → Wyślij → link po około 2 s.
- **Narzędzia:** panel „Konto na tym komputerze” (nick i stan klucza z datą wygaśnięcia; przyciski „Zmień klucz”, „Utwórz skróty na pulpicie”, gdy ich brak, i „Usuń klucz z tego komputera”, który po potwierdzeniu usuwa klucz razem z nickiem), sprawdzanie integralności, kopia zapasowa, aktualizacja programu (wersja, sprawdzenie na GitHubie i przycisk „Zaktualizuj do wersji X”, rozdział 13), migracja NPC (9.2), historia wysyłek po 50 wpisów na stronie (najnowsze na pierwszej; przyciski stron nad i pod tabelą; numer strony zostaje po przerysowaniu Narzędzi; po migracji odświeża się sama).
- **Pasek stanu:** wyłączona ochrona repo, brakujące skiny, zbliżające się wygaśnięcie klucza, nowa wersja programu (przycisk „Zaktualizuj” prowadzi do panelu w Narzędziach, a na ekranie powitalnym „Pobierz” do strony wydania). Stan odświeża się po powrocie do karty, więc klucz albo nick wpisany (albo usunięty) w czarnym oknie od razu zmienia stronę. Brak klucza albo nicku to nie ostrzeżenie, tylko ekran powitalny.

**Technika:**

- Czysty HTML, CSS i JavaScript, bez kroku budowania.
- Podgląd 3D robi **skinview3d** (licencja MIT, oparta na three.js), dołączona do projektu w `vendor/`.
- Naraz działa jeden podgląd 3D. Miniatury w galerii są obrazkami 2D generowanymi przez serwer.
- `localhost` jest dla przeglądarki bezpiecznym kontekstem, więc kopiowanie do schowka (`navigator.clipboard`) działa bez obejść.

**API:**

| Metoda | Ścieżka | Opis |
|---|---|---|
| GET | `/` i `/static/…` | aplikacja |
| GET | `/api/ping` | czy to ten program (do wykrycia, że już działa), `version` i `locked`; po aktualizacji strona czeka tu na nową wersję |
| GET | `/api/status` | `locked` (powód blokady albo pusty napis), `storage` (gdzie leży klucz), `offer_shortcuts`, `can_quit` (czy działa przycisk „Zamknij program”); zablokowany: tylko wersja, komunikat, nick i ostrzeżenia, bez zapytań do GitHuba; odblokowany: także repo, stan klucza (bez samego klucza), liczba brakujących skinów; najpierw czyta ponownie plik konta |
| POST | `/api/account` | ekran powitalny i panel konta: `token` (sprawdzany na GitHubie; pusty zostawia zapisany, jeśli działa), `nick` (wymagany i przyjmowany tylko, gdy jeszcze go nie ma), `shortcuts`; zwraca nick, stan klucza i `locked`, nigdy klucza |
| POST | `/api/account/forget` | usunięcie klucza i nicku z tego komputera |
| POST | `/api/quit` | „Zamknij program”: kończy cały program po 1 s (`App.quit`); 409 w trakcie migracji, naprawy klonów albo aktualizacji i gdy programu nie da się zamknąć z galerii; działa też bez klucza |
| GET | `/api/folders` | foldery i domyślny folder z `.env` |
| GET | `/api/skins?hidden=` | lista skinów z polami `uploaded_by` (surowe), `uploader` (nick albo właściciel repo) i `group` (grupa w galerii); szukanie, grupy i sortowanie robi przeglądarka |
| GET | `/api/skins/{id}` | metadane, źródło, link |
| GET | `/api/skins/{id}/link?style=` | link `raw`, `commit` albo `jsdelivr` |
| GET | `/api/skins/{id}/texture.png` | oryginalny PNG |
| GET | `/api/skins/{id}/thumb.png` | miniatura: widok z przodu, obie warstwy |
| GET | `/api/skins/{id}/pixels` | dokładne piksele RGBA dla edytora |
| POST | `/api/preview` | podgląd linku przed wysłaniem |
| POST | `/api/import/url` · `/file` · `/pixels` | wysłanie z linku, pliku albo z edytora (`parent`) |
| POST | `/api/skins/{id}/hide` | ukrycie (dodanie znacznika) |
| GET | `/api/history?page=` | jedna strona historii wysyłek (50 wpisów, od 1, najnowsze na pierwszej): `rows`, `page`, `pages`, `total`, `per_page`; numer spoza zakresu daje najbliższą stronę |
| POST | `/api/tools/check` · `/restore` · `/backup` · `/shortcuts` | sprawdzenie, przywrócenie, kopia zapasowa, skróty na pulpicie |
| GET | `/api/migrate` | migracja NPC: bieżące zadanie (`job` albo `null`) i miejsca do wyboru (`places`: `path`, `name`, `kind`, `where`, `group`, `modified`) |
| GET | `/api/migrate/job` | samo zadanie: `stage`, `done`, `total`, `running`, `cancellable`, `cancelling`, `error`, `backup`, `summary` (tylko w etapie `ready`), `result`, `related` |
| POST | `/api/migrate/choose` | okno wyboru folderu na tym komputerze (`folder`: gdzie zacząć); `{"folder": ""}`, gdy zamknięto je bez wyboru; 409, gdy okno już jest otwarte |
| POST | `/api/migrate/inspect` | co jest w folderze: `kind` (`world` albo `folder`), `server`, `choices` (światy i klony w środku) |
| POST | `/api/migrate/scan` · `/apply` · `/cancel` · `/dismiss` | sprawdzenie folderu w tle, zgoda (`id`, `include_unusual`), przerwanie, zamknięcie wyniku; 409, gdy inna migracja trwa, zadanie nie czeka na zgodę albo trwa aktualizacja programu lub naprawa klonów |
| POST | `/api/migrate/open` | `what`: `folder`, `backup` albo `report` bieżącej migracji, w Eksploratorze; 404, gdy już go nie ma |
| GET | `/api/clones` | naprawa klonów: foldery do wyboru (`places`: `path`, `name`, `where`, `group`, `files`, `broken`) i wynik ostatniej naprawy (`result` albo `null`) |
| POST | `/api/clones/choose` | okno wyboru folderu, jak w migracji (jedno okno naraz dla obu narzędzi) |
| POST | `/api/clones/check` | sprawdzenie folderu (`folder`), niczego nie zmienia: `folder` z klonami, `picked`, `files`, `broken` (`file`, `name`, `boxes`), `broken_count`, `boxes`, `unreadable`, `unreadable_count`, `randompatches` (plik ustawień z włączoną opcją albo `""`) |
| POST | `/api/clones/repair` · `/dismiss` | kopia i naprawa (`folder`): `repaired`, `repaired_count`, `boxes`, `failed`, `unreadable`, `backup`, `nothing`, `randompatches`; zamknięcie wyniku; 409, gdy trwa inna naprawa, migracja albo aktualizacja programu |
| POST | `/api/clones/open` | `what`: `folder` albo `backup` ostatniej naprawy, w Eksploratorze; 404, gdy już go nie ma |
| GET | `/api/update` | aktualizacja programu: `current`, `update` (nowsza wersja: `version`, `url`, `download`, `size`, `digest`, `published`; albo `null`), `latest`, `checked_at`, `stale`, `error`, `auto`, `blocker`, `can_install`, `job` (`stage`: `download`, `verify`, `install`, `restart`, `installed` albo `failed`; `done`, `total`, `running`, `error`, `note`, `restored`) i `last` (ostatnia aktualizacja do tej wersji) |
| POST | `/api/update/check` | pytanie GitHuba o najnowsze wydanie; zwraca to samo co `GET` |
| POST | `/api/update/install` | `version` widziana na stronie: aktualizacja w tle; 409, gdy trwa aktualizacja, migracja albo naprawa klonów, nowsza wersja jest już inna (albo nie sprawdzono), folder to repozytorium git albo brak w nim plików programu, wydanie nie ma paczki |
| POST | `/api/update/dismiss` | zamknięcie wyniku nieudanej aktualizacji |
| GET | `/api/colours` | kolory frakcji edytora: `colours` (`name`, `hex` w postaci `#rrggbb`); brak albo uszkodzony plik daje pustą listę |
| POST | `/api/colours` | cała lista kolorów frakcji (`colours`, najwyżej 60) zastępuje zapisaną; nazwy oczyszczone i skrócone do 40 znaków, powtórzona nazwa zostaje raz; zwraca zapisaną listę; 400 przy błędzie zapisu na dysku |
| GET | `/api/sessions?everything=&limit=` | sesje z logów, najnowsze pierwsze (`sessions`, `total`, `lost`: raporty bez logów, `accounts`); w trakcie pierwszego czytania tylko `reading` z postępem. Wszystkie trasy sesji dają 404, gdy zakładka jest wyłączona |
| GET, POST | `/api/sessions/settings` | ustawienia sesji: `models` do wyboru, wybrany `model` i firmy, do których jest klucz (`keys`); same klucze AI i webhook tylko do zapisu (sprawdzane, nigdy nie wracają) |
| GET | `/api/sessions/job` | pisanie opisu w tle: `session`, `state` (`working`, `done`, `failed`), `error`, `seconds`, `author` (`model` i `why`: dlaczego nie wybrany) |
| GET, POST | `/api/sessions/{id}` | raport z zapisem rozmowy (`story`), osobami, nagrodami i gotowym tekstem w częściach (`parts`); autozapis pól `title`, `summary`, `notes`, `rewards`, `suggested` |
| POST | `/api/sessions/{id}/person` · `/person/add` · `/hide` | zmiana imienia, strony i ukrycie osoby; dopisanie osoby; ukrycie całej sesji na liście |
| POST | `/api/sessions/{id}/cut` · `/join` | podział w chwili `at` (`keep`: `after` albo `before`) i połączenie z sesją `other`; zwraca `id` sesji, przy której został raport |
| POST | `/api/sessions/{id}/write` · `/restore` · `/answer` | opis od AI w tle (409, gdy pisze inny), zamiana z poprzednim opisem, wklejona odpowiedź; `GET …/prompt` daje polecenie do skopiowania |
| POST | `/api/sessions/{id}/copied` · `/send` | raport skopiowany albo wysłany przez webhook: sesja jest gotowa |
| GET | `/api/writing` | zakładka „Pisanie”: `spelling` (czy w Windows jest polski korektor) i `words` (własny słownik) |
| POST | `/api/writing/check` | `chunks`: słowa z interpunkcją, najwyżej 2000 naraz; zwraca `mistakes` (dla każdego kawałka lista `at`, `length`, `hints`) i `complete` (`false`, dopóki program czyta imiona i nazwy z logów) |
| POST | `/api/writing/sentences` | `sentences`: najwyżej 100 zdań naraz; zwraca `hints` (dla każdego zdania lista `at`, `length`, `comma`, `hints`; `comma` mówi, że za słowem brakuje przecinka) |
| POST | `/api/writing/words` · `/words/remove` | słowo `word` do słownika albo ze słownika; zwraca `words` |
| GET | `/api/armour` | zakładka „Pancerze”: `builds`, czyli najnowsze wersje zestawów wszystkich osób (`id`, `version`, `name`, `labels`, `author`, `mine`, `created_at`, `slots`), i `warning`. Bez GitHuba oddaje te, które już są na komputerze |
| GET | `/api/armour/{id}` | `versions`: najwyżej 50 najnowszych wersji jednego zestawu, od najnowszej, w tej samej postaci; 404, gdy zestaw usunięto |
| POST | `/api/armour/save` | `name`, `labels`, `slots` (miejsce → `item`, `quality`), a przy zmianie także `id` i `version`, którą ktoś zmieniał; zwraca `build`. 409, gdy jest już nowsza wersja, 404, gdy zestaw usunięto, 400, gdy jest cudzy |
| POST | `/api/armour/remove` | `id`, `version`: dopisuje wersję z `removed`; te same błędy |
| GET | `/api/drafts` | szkice edytora z dysku, bez pikseli, najnowszy pierwszy |
| GET | `/api/drafts/{id}` | szkic z pikselami (base64); 404, gdy go nie ma |
| POST | `/api/drafts/{id}?width=&height=&at=&model=&name=&folder=` | zapis szkicu: surowe bajty RGBA (`application/octet-stream`, bez narzutu base64); `{"saved": false}`, gdy na dysku jest nowszy |
| POST | `/api/drafts/{id}/delete` | usunięcie szkicu (tylko pliku w `data/szkice`) |

**Blokada:** bez działającego klucza albo bez nicku każde inne zapytanie `/api/*` dostaje 403 z `{"error": …, "locked": …}`, gdzie `locked` to `missing` (brak klucza), `foreign` (plik z innego komputera usunięty), `rejected` (GitHub odrzucił klucz) albo `nick`. Strona przechodzi wtedy do ekranu powitalnego. Otwarte zostają `/api/ping`, `/api/status`, `/api/account*` i `/api/drafts*`, bo autozapis szkicu nie może zależeć od klucza. Odpowiedź 401 z GitHuba w trakcie dowolnego zapytania też kończy się 403 z `rejected`.

Wysyłanie trwa około 2 s, więc `POST /api/import/*` zwraca od razu wynik z linkiem. Zadania w tle to migracja NPC (9.2), bo trwa minuty, i aktualizacja programu (13), bo kończy się ponownym uruchomieniem.

---

## 11. Edytor skinów

**Przepływ:**

1. W szczegółach skina klikasz „Klonuj i edytuj”.
2. Edytor otwiera się z kopią pikseli.
3. Po zmianach klikasz „Zapisz jako nowy skin” i podajesz nazwę, folder i model.
4. Wysyłanie trwa około 2 s, z `source.type = "editor"` i `parent = <id oryginału>`.

Oryginał nigdy się nie zmienia.

**MVP (Faza 6), na komputer:**

- **Układ:** płótno 2D z teksturą, obok po prawej wąska kolumna z podglądem 3D na żywo (odświeżany najwyżej 10 razy na sekundę) i kolorami. Od wersji 1.12 formularz zapisu (nazwa, folder, model, rozdzielczość, „Konwertuj”, „Zacznij od oryginału”) jest w okienku pod przyciskiem „Zapisz…” (Ctrl+S), a stan autozapisu pod płótnem. Przy przebarwianiu jego panel to kolumna po lewej płótna z własnym przewijaniem; przy oknie do 1280 px panel zajmuje prawą kolumnę, a podgląd i kolory schodzą pod płótno; do 900 px wszystko jest w jednej kolumnie.
- **Wybór obszaru:** część ciała, ściana i warstwa (wewnętrzna / zewnętrzna). Wybór podświetla obszar na teksturze i blokuje malowanie poza nim. Domyślnie edytujesz całą teksturę. Od wersji 1.12 także zestawy części (ręce, nogi, tułów i ręce, wszystko bez głowy).
- **Narzędzia i skróty klawiszowe:**
  - ołówek (B);
  - gumka (E), tylko na warstwie zewnętrznej;
  - wiadro (G), wypełnia w obrębie ściany;
  - pipeta (I albo przytrzymany Ctrl lub Alt, tylko na czas trzymania; od wersji 1.12 obok kursora ikonka pipety z kolorem spod kursora);
  - przebarwianie (K), od wersji 1.12;
  - lustro lewej i prawej strony (M);
  - cofnij i ponów (Ctrl+Z / Ctrl+Y, 100 kroków).
- **Widok:** przybliżanie kółkiem myszy, przesuwanie spacją z przeciąganiem, siatka pikseli.
- **Kolory:** próbnik, ostatnio używane kolory, kolory frakcji (od wersji 1.12) i paleta wyciągnięta ze skina.
- **Wszystkie formaty:** edycja w natywnej rozdzielczości (tabela UV skalowana dla HD). Skin 64×32 zostaje 64×32; opcjonalnie przycisk „Konwertuj do 64×64” (w HD „Konwertuj do HD 128×128” itd.), który tworzy lewe kończyny jako lustro prawych, tak jak Minecraft.
- **Zapis bez zmian:** program pokazuje komunikat „To ten sam skin co oryginał” i niczego nie wysyła.

**HD:**

- **Rozdzielczość** w okienku „Zapisz…”: 64 ↔ HD 128, 256, 512, 1024 z zachowaniem proporcji (W×W albo W×W/2). Zmiana jest jednym krokiem historii, więc Ctrl+Z ją cofa.
  - **Powiększenie** najbliższym sąsiadem: wygląd się nie zmienia, każdy piksel staje się kwadratem k×k.
  - **Zmniejszenie:** z każdego kwadratu zostaje najczęstszy kolor, a wszystkie w pełni przezroczyste piksele liczą się jako jeden kolor. Średnia rozmyłaby krawędzie i zostawiła półprzezroczyste piksele na warstwie bazowej.
- **Pędzel** (tylko w HD): 1, 2, 4… px aż do skali W/64, wyrównany do siatki swojej wielkości; klawisze `[` i `]`. Największy maluje jak jeden piksel skina 64×64. Każdy piksel pędzla przechodzi przez te same reguły co ołówek (wybór obszaru, lustro, gumka tylko na zewnątrz).
- **Siatka:** drobna przy dużym przybliżeniu, a w HD dodatkowo grubsza co W/64 px (piksele skina 64×64).
- **Wydajność 1024×1024** (zmierzone w Edge): zmiana rozdzielczości 15 ms, kreska pędzlem 16 px przez całą teksturę ~0,2 s, autozapis na dysku ~0,7 s od końca kreski. Służą temu: odświeżanie tylko zmienionego prostokąta tekstury, paleta liczona 300 ms po zmianie i z próbkowaniem, cofanie zapisujące tylko zmienione piksele i limit historii 256 MB (najstarsze kroki odpadają).
- **Limit pliku 2 000 000 B** (5.4) sprawdza wysyłka, więc dotyczy też edytora.

**Szkice (autozapis):** praca ma przetrwać zamknięcie karty, zamknięcie programu i nagłe wyłączenie komputera.

- **Dwie kopie:** plik `data/szkice/<id oryginału>.png` (moduł `drafts.py`) i IndexedDB przeglądarki (baza `norundria`, magazyn `szkice`). Kopia w przeglądarce działa także wtedy, gdy program jest zamknięty.
- **Plik na dysku:** PNG z dokładnymi pikselami RGBA (także kolorami przezroczystych) i blokiem iTXt `norundria-szkic` (nazwa, folder, model, czas). Zapis do pliku tymczasowego, `fsync` i podmiana (`os.replace`), więc po awarii prądu zostaje stara albo nowa wersja, nigdy pół pliku. IndexedDB zapisuje z `durability: "strict"`.
- **Kiedy:** najpóźniej 0,5 s po zmianie, także w trakcie długiej kreski; nigdy dwa zapisy naraz. Przy zamykaniu karty (`beforeunload`, `pagehide`, ukrycie karty) zapis rusza od razu. Jeśli jeszcze trwa, przeglądarka pyta, czy wyjść.
- **Która kopia wygrywa:** nowsza według `at`, czyli czasu ostatniej zmiany (nie zapisu). Czas rośnie zawsze, nawet przy cofniętym zegarze, a przywrócony szkic zachowuje swój. Starsza kopia nie zastąpi nowszej ani na dysku, ani w przeglądarce (np. z drugiej karty).
- **Program zamknięty:** szkic trafia tylko do przeglądarki, a edytor co 5 s sprawdza `/api/ping`. Gdy program wróci, ten sam szkic sam trafia na dysk. Gdy nie uda się zapisać nigdzie, edytor ponawia próbę co 5 s i ostrzega na czerwono.
- **Szkic znika** po zapisaniu skina w repo (chyba że w trakcie wysyłania coś zmieniono), po „Zacznij od oryginału” i po „Porzuć” w galerii.
- **Widać je:** pod formularzem edytora (stan ostatniego zapisu), w galerii (panel „Niedokończone szkice z edytora”: Dokończ / Porzuć), na stronie skina („Dokończ szkic” zamiast „Klonuj i edytuj”) i w konsoli przy starcie.
- **Stara wersja** trzymała szkic w `localStorage` (tam nie zmieściłby się skin 1024×1024). Edytor przenosi taki szkic do nowych kopii i usuwa go z `localStorage`.

**Przebarwianie (wersja 1.12):** logika w `recolor.js` (bez przeglądarki, z testami w Node), panel w `recolor-tool.js`.

- **Grupy kolorów** (`colourGroups`): unikalne kolory w wybranym obszarze; pary kandydatów to kolory sąsiadujące na tej samej ścianie i kolory prawie identyczne (odległość OKLab < 0,02); łączenie od najbliższych (Kruskal) z warunkami na różnicę odcienia, stosunek nasycenia (C/(L+0,1)), rozpiętość nasycenia i odcienia w grupie, a dla szarych (C < 0,025) na krok i rozpiętość jasności. Potem do 3 rund wchłaniania drobnego szumu przez grupę, która go otacza (odległości skalowane przez W/64, więc HD daje te same grupy). Ponad 4000 kolorów: najpierw kwantyzacja RGB do węzłów. Czas: 64×64 z szumem ~50 ms, 1024×1024 ~90 ms, szum 1024×1024 (194 tys. kolorów) ~0,7 s.
- **Mapa kolorów** (`recolourMap`): Map stary → nowy kolor dla zaznaczonych, zastosowana tylko w pikselach z zasięgu (wybór obszaru i maska pędzla). Suwaki: odcień (±180°), nasycenie (±100 %), jasność (±50), kontrast (50–200 % wokół jasności celu), „Koloryzuj” (jeden odcień). Ten sam kolor i suwaki w położeniu wyjściowym nie zmieniają niczego.
- **Liczenie leniwe**, raz na klatkę i tylko od zmienionego etapu: grupy → zaznaczenie → mapa → podgląd. Po „Zastosuj” zmiana idzie do historii tak jak kreska (zapisane tylko zmienione piksele).

**Później (Faza 8):**

- malowanie bezpośrednio po modelu 3D (raycasting; wymaga wersji ESM skinview3d i three.js);
- pędzel grubszy niż 1 px także w skinach 64×64 (w HD już jest);
- warstwy robocze.

Tabela regionów UV dla formatów 64×64 i 64×32 oraz dla rąk 3 px modelu smukłego jest w jednym pliku `skin-layout.json`, który czytają edytor (`skin-layout.js`) i miniatury w Pythonie. Dla HD obie strony mnożą ją przez W/64.

---

## 12. Konfiguracja (`.env`)

Pełny, skomentowany wzór jest w [.env.example](.env.example). Program przy starcie sprawdza wszystkie wartości i pisze po polsku, co jest nie tak i jak to poprawić.

| Zmienna | Domyślnie | Znaczenie |
|---|---|---|
| `SKIN_FOLDER` | `npc` | folder w `skins/`, do którego trafiają nowe skiny |
| `NPC_FOLDER` | (puste) | domyślny folder z plikami klonów do migracji |
| `WEB_PORT` | `8765` | port pomocnika w przeglądarce |
| `GITHUB_REPO` | `mikoslaf/Norundria_skins` | repozytorium skinów |
| `GITHUB_BRANCH` | `main` | gałąź |
| `LINK_STYLE` | `commit` | `raw`, `commit` albo `jsdelivr` (5.5) |
| `COPY_TO_CLIPBOARD` | `true` | kopiowanie nowego linku do schowka (w konsoli; skrót klawiszowy zawsze kopiuje) |
| `CHECK_UPDATES` | `true` | sprawdzanie, czy jest nowsza wersja programu: przy starcie i w Narzędziach, gdy ostatnie sprawdzenie ma ponad 30 minut; „Sprawdź teraz” działa także przy `false` |
| `HOTKEY` | `ctrl+alt+v` | globalny skrót „wyślij skin ze schowka”; `brak` wyłącza |
| `SESSION_REPORTS` | (puste) | zakładka „Sesje”: `true` albo `false`; puste: tylko gdy nick to właściciel `GITHUB_REPO` |
| `DATA_DIR` | `data` | folder na cache, historię, raporty i kopie |

**Klucza i nicku nie ma w `.env`** (od wersji 1.8). Leżą w pliku konta (rozdział 14), a wpisuje się je na stronie albo w konsoli. Nick trafia do metadanych skina (`uploaded_by`) i jest widoczny publicznie; spacje są skracane, do 40 znaków. Do testów klucz można podać zmienną środowiskową `NORUNDRIA_GITHUB_TOKEN`: wygrywa z plikiem konta i nigdy do niego nie trafia.

**Zgodność ze starym plikiem `.env`:** `GITHUB_TOKEN` i `UPLOADER_NAME` ze starszej wersji (albo wpisane ręcznie) program przy starcie przenosi do pliku konta i czyści w `.env`; nick tylko wtedy, gdy w pliku konta jeszcze go nie ma. Tak samo klucz GitHuba (`github_pat_…`) w dawnej zmiennej `API_KEY`. Jeśli `API_KEY` zawiera stary klucz imgbb, program wypisze, że jest nieużywany i można go usunąć.

---

## 13. Uruchamianie i dystrybucja

**Trzy pliki do dwukliku:**

| Plik | Co robi |
|---|---|
| `galeria.bat` | skrót „Norundria Skins”: program w tle, bez czarnego okna (ikonka przy zegarze, skrót klawiszowy, pomocnik), i od razu galeria w przeglądarce (funkcja B, główna). Gdy program już działa, tylko otwiera przeglądarkę |
| `start.bat` | skrót „Norundria konsola”: otwiera konsolę (funkcja A); pomocnik, ikonka i skrót klawiszowy działają obok |
| `w_tle.bat` | program w tle jak `galeria.bat`, ale przeglądarkę otwiera tylko wtedy, gdy trzeba wpisać klucz albo nick. Z `--cicho` (autostart z Windows) nie otwiera nic, a brak klucza zgłasza powiadomieniem |

**Pierwsze uruchomienie** (każdego z tych plików):

1. Ustawia w konsoli UTF-8.
2. Sprawdza, czy jest `uv`. Jeśli go nie ma, pyta o zgodę i instaluje go oficjalnym instalatorem (`irm https://astral.sh/uv/install.ps1 | iex`).
3. Uruchamia `uv sync`: `uv` sam pobiera Pythona i biblioteki do `.venv`. Nie trzeba ręcznie instalować Pythona ani zaznaczać „Add to PATH”.
4. Jeśli nie ma `.env`, kopiuje `.env.example` do `.env`.
5. Prosi o klucz i nick. `galeria.bat` i `w_tle.bat` robią to na stronie (ekran powitalny, z propozycją skrótów na pulpicie), a `start.bat` w konsoli (klucz, nick, potem pytanie o skróty). Tak samo przy każdym uruchomieniu, gdy klucza albo nicku brakuje: bez nich program nic nie robi.

Przy kolejnych uruchomieniach konsola jest gotowa po około sekundzie. Nie ma menu, od razu można wklejać link, tak jak w poprzedniej wersji.

- **Dystrybucja:** po wypchnięciu tagu `v*` GitHub Actions w repo kodu buduje `Norundria_Skins.zip`, a po zgodzie właściciela publikuje go w Releases. Tag musi się zgadzać z `__version__` w `norundria_skins/__init__.py` (np. `v1.0.1` i `1.0.1`), inaczej workflow kończy się błędem i niczego nie publikuje. Nowa wersja: podnieść `__version__` i `version` w `pyproject.toml`, uruchomić `uv lock`, wypchnąć zmiany, potem tag.
- **Zgoda na wydanie:** zadanie „publikacja” czeka w środowisku `wydanie` (GitHub wysyła maila). W uruchomieniu workflow trzeba kliknąć „Review deployments” i zatwierdzić. Budowa i testy mają tylko odczyt repo, zapis ma tylko publikacja. Program bierze tylko wydanie, którego autorem i autorem paczki jest `github-actions[bot]`. Wydanie utworzone ręcznie albo cudzym kluczem pomija, jakby go nie było, więc paczki zawsze publikuje się tym workflow.
- **Ochrona repo kodu** (`tools/setup_code_repo.py`): `main` bez usuwania i force-push, tagi `v*` bez przesuwania i usuwania, wydania niezmienne (immutable releases), w Actions tylko akcje GitHuba i `astral-sh/setup-uv`, środowisko `wydanie` z obowiązkową zgodą, tylko dla tagów `v*`. Przypinanie akcji do commita skrypt włącza sam, gdy wszystkie workflow na `main` mają przypięte akcje. Pomyłkowego tagu nie da się przesunąć ani usunąć: trzeba podnieść wersję albo na chwilę wyłączyć ruleset „Ochrona tagów wydań” (Settings → Rules).
- **Skróty na pulpicie:** „Norundria Skins” (do `galeria.bat`, okno zminimalizowane, więc widać tylko przeglądarkę) i „Norundria konsola” (do `start.bat`). Skróty ze starszych wersji („Norundria Galeria”, „Norundria w tle”) działają dalej; „Norundria Skins” przy tworzeniu nowych skrótów zmienia się z konsoli na galerię.
- **Aktualizacja:** jednym przyciskiem w galerii (Narzędzia → Aktualizacja programu; szczegóły w tabeli wersji 1.10 na początku dokumentu). Program pobiera paczkę z najnowszego wydania, sprawdza ją, podmienia tylko zmienione pliki (stare trafiają do `data/aktualizacja/poprzednia-<wersja>`, a przy błędzie wszystko wraca) i uruchamia się ponownie: w tle sam, a w konsoli w tym samym oknie. Ręcznie nadal można rozpakować nową paczkę w ten sam folder. `.env` i `data/` (z plikiem konta) nie są w paczce, więc w obu sposobach zostają, a klucz działa dalej.
- **`start.bat` podmieniany w trakcie działania:** cmd czyta plik `.bat` kawałkami, w miarę wykonywania. Dlatego wszystko, co następuje po uruchomieniu programu, stoi w tej samej linii (`… && exit /b 0 || goto :po_programie`), a etykiety `:uruchom` i `:po_programie` muszą zostać w każdej nowej wersji pliku. Program dostaje od `start.bat` i `start.sh` ukrytą flagę `--petla` i tylko z nią konsola po aktualizacji kończy się kodem 75 („uruchom ponownie”). Uruchomiona inaczej (np. `uv run python -m norundria_skins`) prosi na stronie, żeby uruchomić ją ponownie samemu.
- **Później (Faza 8):** pojedynczy plik `.exe` (PyInstaller).
- **Biblioteki:** `requests`, `Pillow`, `pyperclip`, `fastapi`, `uvicorn`, `python-multipart`, `anthropic` (tylko opisy sesji od Claude). Python ≥ 3.12; `uv` przypina 3.13.

---

## 14. Bezpieczeństwo

- **Klucz i nick (plik konta, `account.py`):**
  - leżą razem w `data\konto.bin`, zaszyfrowanym DPAPI (`CryptProtectData`) konta Windows, z dodatkową entropią programu; folder `data/` jest w `.gitignore` i poza paczką;
  - plik odczyta tylko ta sama osoba na tym samym komputerze. Plik z innego komputera albo konta (albo uszkodzony) program usuwa przy pierwszym odczycie i prosi o własny klucz: tak działa zabezpieczenie folderu wysłanego komuś w całości;
  - zapis przez plik tymczasowy, `fsync` i podmianę atomową; poza Windows plik leży w `~/.config/norundria-skins/konto.json` (prawa 0600), poza folderem programu, bez szyfrowania;
  - klucz nigdy nie trafia do logów ani odpowiedzi API, a komunikaty błędów go maskują. Przeglądarka wysyła go tylko raz, przy wpisywaniu, a strona go nie przechowuje (bez cookies i `localStorage`);
  - DPAPI chroni przed przeniesieniem pliku, a nie przed kimś, kto pracuje na tym samym koncie Windows (ani przed programem tam uruchomionym);
  - klucz z `.env` starszej wersji program przenosi do pliku konta i czyści w `.env`. Kopie folderu wysłane komuś wcześniej, z kluczem jeszcze w `.env`, zostają czytelne: taki klucz trzeba cofnąć na GitHubie.
- **Blokada bez klucza:** bez działającego klucza i nicku program nic nie robi: strona pokazuje tylko ekran powitalny, konsola przyjmuje tylko polecenia konta, a skrót klawiszowy odpowiada powiadomieniem. Repo jest publiczne, więc to drobne zabezpieczenie wersji do pobrania, a nie ochrona skinów. Klucz odrzucony przez GitHub (401) blokuje program, dopóki ktoś nie wpisze nowego.
- **Serwer pomocnika:**
  - słucha wyłącznie na `127.0.0.1`;
  - chroni przed złośliwymi stronami otwartymi w tej samej przeglądarce (CSRF, DNS rebinding): sprawdza nagłówki `Host` i `Origin`, `POST` (JSON, `multipart` albo surowe bajty szkicu) przyjmuje tylko z nagłówkiem `X-Requested-With` i nie wysyła nagłówków CORS.
- **SSRF:** pobieramy obrazy tylko z adresów publicznych.
- **Obrazy:** obowiązują limity rozmiaru i `MAX_IMAGE_PIXELS`, a dekoduje je wyłącznie Pillow.
- **Strażnik:** jego kod jest w pliku workflow, chronionym przed kluczami użytkowników (W2, W4).
- **Aktualizacja programu:** paczka tylko z wydań repo kodu (`https://github.com/<repo kodu>/releases/download/…`), z kontrolą rozmiaru i sumy SHA-256 podanych przez GitHub. Program paczkę tylko rozpakowuje (ścieżki wyłącznie w swoim folderze, bez dowiązań, bez `.env`, `data/`, `.venv/` i `.git/`) i niczego z niej nie uruchamia przed ponownym startem. Suma z GitHuba chroni przed uszkodzonym pobraniem. Program bierze tylko wydanie opublikowane przez workflow (`github-actions[bot]`), a publikacja czeka na zgodę właściciela (rozdział 13), więc sam klucz z zapisem w repo kodu nie wystarczy, żeby podsunąć paczkę. Nie chroni to przed kimś, kto przejmie konto właściciela: wtedy wydanie jest tak samo groźne jak paczka pobrana ręcznie. Sprawdzanie wersji nie wysyła na GitHuba niczego poza zwykłym zapytaniem (bez klucza i nicku).
- **Raporty z sesji:**
  - klucze AI, adres webhooka i ustawienia sesji leżą w `data\sesje.bin`, zaszyfrowanym tak samo jak plik konta (poza Windows `~/.config/norundria-skins/sesje.json`). Nie wracają na stronę ani do komunikatów, a dziennik błędów je maskuje. „Usuń klucz z tego komputera” usuwa też klucze AI i webhook;
  - logi gry są tylko czytane. Do firmy wybranego modelu (Google albo Anthropic) idzie zapis jednej sesji, dla której ktoś kliknął „Napisz opis z AI” (albo włączył szkic po każdej sesji): imiona postaci zamiast nicków, bez prywatnych wiadomości i OOC;
  - tekst z czatu nie steruje programem: do AI idzie jako materiał, a nie polecenie, odpowiedź jest tylko tekstem w polu do poprawienia, strona wstawia wszystko jako tekst (bez HTML), a wiadomość na Discordzie nikogo nie oznacza;
  - webhook przyjmuje tylko adresy Discorda, a identyfikator sesji z adresu strony musi być datą, więc nie wskaże innego pliku;
  - regulamin Gemini API (sprawdzony 2026-12-23): dane osób z Europejskiego Obszaru Gospodarczego nie służą do ulepszania produktów także przy darmowym limicie, API jest od 18 lat, a program udostępniany innym w EOG wymaga płatnego planu;
  - zasady API Anthropic (sprawdzone 2026-12-23): teksty nie służą do uczenia modeli i są usuwane w ciągu 30 dni (oznaczone jako naruszenie zasad: do 2 lat). Claude Opus 5.6 działa tylko na kontach, które mają to przechowywanie przez 30 dni, czyli na wszystkich zwykłych.
- **Pisanie na czat:** tekst idzie tylko do programu na tym komputerze, po kawałku i w treści zapytania, więc nie ma go na dysku, w dzienniku błędów ani w historii przeglądarki. Korektor Windows i modele zdań działają bez internetu, a w plikach modeli są tylko liczby i pojedyncze słowa z publicznych tekstów. Na dysku zostają tylko słowa dodane do słownika (`data\slownik.txt`).
- **Zestawy pancerzy:** plik w `skins/.pancerze/` mógł dodać każdy z kluczem, więc program pobiera najwyżej 20 KB, sprawdza sumę git, przyjmuje tylko znane pola o ustalonym wyglądzie i wstawia je na stronę jako tekst. Uszkodzony plik po prostu nie pojawia się na liście.
- **Prywatność:** do publicznego repo trafiają tylko obraz, nazwa, nick, link źródłowy i nazwa pliku NPC, a z zestawów pancerzy nazwa, etykiety, nick i części. Nie trafiają tam adresy IP, e-maile ani nazwy kont systemowych.

---

## 15. Testy

- **Jednostkowe (pytest):**
  - slug z polskimi znakami (`Józef Łucznik` → `jozef-lucznik`);
  - walidacja folderów;
  - hash pikseli: ten sam obraz jako PNG i jako WebP daje to samo id;
  - metadane iTXt: zapis i odczyt, polskie znaki;
  - klasyfikacja wymiarów i detekcja modelu;
  - allowlista klienta GitHub: `DELETE`, `PUT` ze `sha` i `force: true` muszą rzucić wyjątek;
  - logika edytora w Node (`tests/js/`): układ tekstury, lustro, wypełnianie, cofanie, konwersja 64×32, zmiana rozdzielczości, pędzel HD, autozapis (kolejność zapisów, ponawianie, czekanie na program, porzucanie);
  - przebarwianie w Node: OKLCH tam i z powrotem bez strat, dopasowanie do ekranu bez zmiany jasności, kotwica dokładnie na nowy kolor, kolejność jasności zachowana, przezroczystość, szare, suwaki, ostrzeżenie o zlaniu w czerń i biel; grupy na sztucznym skinie z szumem (materiał w jednej grupie, twarz i pas osobno, te same grupy w HD 256, ponad 4000 kolorów), zasięg z wyborem obszaru, zestawami części i maską pędzla, zastosowanie z cofaniem, pasek zaznaczonych (kotwica i odznaczone zawsze widoczne); kolory frakcji: zapis, zmiana pod tą samą nazwą, usuwanie;
  - kolory frakcji w Pythonie: oczyszczanie nazw i kolorów, zapis i odczyt przez API, odrzucone zapytania (422, spoza strony 403), blokada bez klucza, uszkodzony plik, błąd zapisu na dysku bez pliku tymczasowego;
  - szkice na dysku: dokładne piksele (także kolory przezroczystych), odrzucanie starszej kopii, uszkodzone pliki, API z ochroną zapytań, przypomnienie w konsoli;
  - HD: limit 2 000 000 B (szum 1024×1024 odrzucony z wyjaśnieniem), wysyłka skina 512×512 (smukły), uśredniona miniatura;
  - nick i grupy: bez nicku nowy skin jest odrzucany (także partią w migracji), a znany przechodzi; osoba i grupa skina (puste pole → właściciel repo, świat → „(ze świata)”, bez metadanych → brak grupy); API z polami `uploader` i `group`; odmowa bez nicku, nick wpisany w innym oknie (strona i skrót); pytanie o nick przy starcie, po `:klucz` i przy linku wklejonym bez nicku;
  - konto: plik konta (zapis, odczyt, prawdziwe DPAPI w Windows, plik z innego komputera albo uszkodzony usuwany z wyjaśnieniem), miejsce poza Windows, przeniesienie klucza i nicku ze starego `.env`, zmienne środowiskowe przed plikiem, blokada API poza ekranem powitalnym i szkicami, błędy przy wpisywaniu (format, odrzucony klucz, brak internetu, pusty nick) bez zapisu, klucz odrzucony w trakcie wysyłki, zablokowana konsola, klucz wpisany w jednym oknie działający w drugim, skróty, start w tle z otwarciem galerii; klucz nigdy nie wraca w odpowiedzi API.
- **W przeglądarce** (Edge bez okna, sterowany przez DevTools; skrypt poza repo): autozapis na dysku i w IndexedDB, zamknięty i znów uruchomiony program, pytanie przy zamykaniu karty, przeniesienie szkicu z `localStorage`, HD 256 i 1024 aż do wysyłki; grupy osób: chipy i liczniki, „Kasia” i „kasia” w jednej grupie, adres `#/?osoba=` (także z `&` i `ë`), „Dodane przez”, zapamiętany filtr; konto: ekran powitalny (błędy, „Pokaż”, skróty), zaszyfrowany plik bez jawnego klucza i nicku, odpowiedzi bez klucza, panel „Konto” (zmiana nicku i klucza, „Anuluj”, usunięcie), klucz odrzucony przy wysyłce, podrzucony plik „z innego komputera”, ekran „Jeszcze tylko nick”, klucz wpisany w konsoli odblokowujący stronę.
- **Przebarwianie w Edge** (skrypt poza repo, kopia czerwonego skina z pamięci podręcznej, udawany GitHub): K, klik w kolor, przyciemnienie, nowy kolor dokładnie na klikniętym odcieniu, zapis zablokowany przy podglądzie, dymek przy zmianie narzędzia, Enter, Ctrl+Z i Ctrl+Y, pędzel (zmiana tylko w pomalowanym miejscu), najechanie i klik w grupę, „Zakres” (0/50/100: 65/13/10 grup), „Tułów i ręce” (nogi bez zmian), Esc, Shift+klik (odznaczanie), klik w zaznaczony (kotwica), klik i Shift+klik na pasku, Shift przy pędzlu (zmazywanie), pipeta pod Ctrl i Alt (ikonka obok kursora z kolorem spod kursora, malowanie pobranym kolorem, także w przebarwianiu), suwaki, „Wyzeruj”, „Koloryzuj”, ostrzeżenie przy czerni i bieli, kolory frakcji (zapis, ta sama nazwa, usunięcie z pytaniem, po odświeżeniu), zapis nowego skina i HD 256 (klik → podgląd ~0,2 s).
- **Zamykanie w Edge** (skrypt poza repo, udawany GitHub, proces z hakiem `App.quit`): przycisk w prawym górnym rogu paska, Anuluj i Esc, odmowa w trakcie migracji, kreska z edytora tuż przed zamknięciem zapisana w szkicu, napis „Program zamknięty” także po zmianie adresu, proces kończy się sam z kodem 0.
- **Poradnik w Edge** (skrypt poza repo, udawany GitHub): zakładka za Narzędziami i podświetlona, działy i tematy zwinięte na start i rozwijane kliknięciem, „Rozwiń/Zwiń wszystko”, bez surowych znaczników w tekście, `#/help/przebarwianie` otwiera i pokazuje temat, link do Narzędzi, nic nie wystaje przy 1400 i 420 px.
- **Raporty z sesji** (zmyślone logi: wymyślone nicki, postacie i słowa):
  - logi: kodowania cp1250 i UTF-8, polskie i angielskie miesiące, plik dopisywany i odkładany przez grę w trakcie czytania, ucięte archiwum, dwie gry naraz, trzy układy dziennika walki;
  - sesja: przerwy, awaria gry, północ, dwie sesje jednego wieczoru, podział i połączenie ręczne, gracz z kilkoma postaciami i drugi narrator, maski (także z widocznym nickiem), nieznany język, poprawki imion;
  - raport: nagrody, podział na wiadomości, raport bez logów, zmiana granic po napisaniu opisu, autozapis;
  - AI i Discord bez internetu (udawane serwery, a przy Claude prawdziwa biblioteka): odmowy, limity, ponawianie, przechodzenie między darmowymi modelami, zastępca Claude, zły klucz, model, którego już nie ma, dziwne odpowiedzi, przerwana wysyłka, ustawienia zapisane przez starszą wersję; klucz i webhook nie pojawiają się w odpowiedziach API ani w dzienniku;
  - w Edge (skrypt poza repo, zmyślone logi, udawane AI i Discord): raport od listy do skopiowania, edycja osób, granice i łączenie, ustawienia, klucze dwóch firm i wybór modelu, trwająca sesja, raport bez logów, Poradnik z włączoną i wyłączoną zakładką, kliknięcia i pisanie w chwili, gdy strona się odświeża, szerokości od 420 do 1920 px;
  - prawdziwe logi właściciela (bez wypisywania treści): 104 sesje, najdłuższy raport 42 ms, bez błędów; prawdziwe odmowy Google, Anthropic i Discorda przy zmyślonym kluczu i adresie; prawdziwe opisy od Gemini i wiadomości przez webhook (opis wersji 1.18 na początku planu).
- **Pisanie na czat:**
  - pisownia z udawanym korektorem: odmiana imion, kolejność podpowiedzi, słowa pisane razem, imiona doczytane później, nazwy, które padają często i rzadko, słownik (powtórzenia, plik poprawiony w Notatniku, błąd zapisu i odczytu niczego nie kasuje), trasy. Prawdziwy korektor Windows w osobnym procesie, z kilku wątków, aż do końca programu (pomijany, gdy w systemie nie ma polskiego);
  - podpowiedzi do zdań: słownik form (także dziwne słowa), znaki i gwiazdki, imiona, miejsce podpowiedzi, długi tekst bez znaków, kilka zapytań naraz, trasa. Na zmyślonych zdaniach w stylu RP test wymaga co najmniej 80% przecinków i ogonków przy najwyżej 4 pomyłkach na dobrym tekście. `uv run tools/train_grammar.py KATALOG porównaj` sprawdza, czy program liczy dokładnie to samo co skrypt uczący;
  - bloczki w Node: podział z komendą i czynnością, łączenie, Enter, wklejanie, puste bloczki, cofanie i 60 losowych ciągów pisania po 120 kroków, w których nic nie może zginąć, każdy bloczek musi mieścić się w wiadomości, a każde słowo zdania leżeć tam, gdzie pokaże je podkreślenie;
  - w Edge (skrypt poza repo, prawdziwe klawisze i schowek przeglądarki, zmyślone logi): polskie litery z prawym Altem, podkreślanie i poprawianie myszą i z klawiatury, słownik, imiona wczytane z opóźnieniem, strzałki między bloczkami, wklejanie i kopiowanie, zmiana zakładki, odświeżenie, wyłączony program, Windows bez korektora, szerokości od 420 do 1920 px, żółte podpowiedzi (przecinek, forma, zdanie przez dwa bloczki, brak migania, 30 wiadomości naraz); litera przy 10 bloczkach zajmuje ok. 1 ms, a przy 150 ok. 14 ms;
  - prawdziwe logi właściciela (bez wypisywania treści): z 45 tys. słów napisanych w grze podkreślone jest 2,7% (przed nazwami z logów 3,3%). Podpowiedzi do zdań: na każde 1000 słów 27 brakujących przecinków, 6 pomylonych ogonków i 2 inne formy, a 65% wiadomości nie ma żadnej.
- **Zestawy pancerzy:**
  - zapis na udawanym GitHubie, z osobnym folderem danych i połączeniem dla każdej „osoby”: plik bez liczb, następne wersje w nowych plikach, zmiana z drugiego komputera, cudzy zestaw, usunięcie, drzewo GitHuba spóźnione po zapisie, brak internetu, uszkodzone i za duże pliki, podmieniona treść, etykiety, starsze wersje;
  - liczenie w Node: pełna tabela przedmiotów, niezmienione identyfikatory, wybrane wartości z cennika, pełny zestaw przeliczony ręcznie (punkty, cena i waga), ułamki, pary i rzeczy liczone raz, obie strony naraz, jakość całego zestawu, Chodząca twierdza, szablony, zestaw sprzed cennika, nieznane części, zmienione wartości w tabeli, etykiety, szukanie;
  - strażnik: dobre nazwy zestawów nie są zgłaszane, złe są, a skasowany zestaw wraca;
  - w Edge (skrypt poza repo, udawany GitHub, prawdziwe kliknięcia i schowek): układanie, miejsca ustawione jak na zrzucie z gry, obie strony naraz, jakość całego zestawu, cena i waga, Chodząca twierdza, szablony, zestaw sprzed cennika, zapis, zmiana w trakcie zapisu, klonowanie, usuwanie, konflikt, porzucanie zmian, odświeżenie strony, kopiowanie przyciskiem i zaznaczeniem, cofanie przyciskiem i skrótami (także „Klonuj” i w trakcie zapisu), szukanie, etykiety, starsze wersje, klawiatura, szerokości od 360 do 1920 px.
- **Migracja:**
  - przygotowane pliki klonów w formacie NBT-tekst: próba na sucho niczego nie zmienia;
  - kopia powstaje przed zmianami;
  - zamiana nie rusza innych pól ani końców linii;
  - drugie uruchomienie niczego nie zmienia.
- **Migracja świata:**
  - NBT: plik wzorcowy `hello_world.nbt`, wszystkie typy, zmodyfikowane UTF-8 Javy, odrzucanie uszkodzonych danych;
  - regiony: chunk zostaje w miejscu albo idzie na koniec, pliki `.mcc`, uszkodzony układ pliku;
  - sztuczny świat: NPC w chunkach, w spawnerze, jadący na zombie, w Netherze, w ekwipunku gracza, w `.mcc` i w `linkednpcs`; zmieniają się tylko linki, kopia ma tylko zmienione pliki, uszkodzony chunk trafia do raportu;
  - świat otwarty w innym procesie: program odmawia, a w trakcie zmian drugi proces nie zajmie świata.
- **Migracja w galerii:**
  - całe migracje przez API: klony i świat (podsumowanie, zgoda, kopia, raport, lista zmienionych plików z `.mcc`, podpowiedzi), nietypowe wymiary tylko na żądanie, sam raport, gdy nie ma czego przenosić;
  - świat otwarty przed sprawdzeniem i między sprawdzeniem a zgodą: nic się nie zmienia, bez kopii;
  - jedna migracja naraz (409), przerwanie przy sprawdzaniu (bez pobierania reszty obrazków) i przy wysyłce (tylko kopia), etap zamiany bez przerywania, błędy i `errors.log`;
  - miejsca na komputerze (launcher, Prism, Modrinth, CurseForge, `NPC_FOLDER`, ostatnio sprawdzane), foldery serwera i gry, wklejone ścieżki, okno wyboru (podstawiony proces: polskie znaki, zamknięte bez wyboru, brak tkinter, drugie okno naraz), otwieranie tylko ścieżek migracji;
  - w Edge: lista miejsc, „Wybierz folder…” z wyborem w folderze serwera, pasek postępu, podsumowanie, zgoda, postęp po powrocie z galerii, wynik z kopią, raportem i zmienionymi plikami, podpowiedziane klony z nietypowym obrazkiem, odświeżona historia, przerwanie, stan po ponownym otwarciu strony.
- **Aktualizacja programu:**
  - wydanie z GitHuba: paczka, brak paczki, dziwna suma, brak wydań, limit zapytań, brak internetu, zła odpowiedź; ta sama albo starsza wersja to nie aktualizacja;
  - pobieranie: rozmiar, suma SHA-256, przerwane pobieranie, adres spoza wydań; po błędzie nie zostaje pół pliku;
  - paczka: groźne ścieżki (`..`, dyski, `\`, dowiązania, powtórzenia, `.env`, `data/`), limity, brak programu, wersja inna niż w tagu, uszkodzony ZIP;
  - podmiana: tylko zmienione pliki, dane użytkownika nietknięte, kopia starych plików, wycofanie po błędzie (i komunikat, gdy coś nie wróciło), ponowne próby przy pliku zajętym na chwilę (np. przez antywirusa);
  - całość: sprawdzenie, aktualizacja i ponowne uruchomienie (także nieudane), odmowy (409), aktualizacja i migracja nie naraz, blokada bez klucza; konsola uruchamia się ponownie dopiero po skończonym poleceniu, a obok programu w tle po aktualizacji zrobionej przez niego (tylko raz, także gdy dwa wątki naraz chcą ją uruchomić ponownie); `start.bat` przetrwa podmianę samego siebie; wersje w `pyproject.toml`, `uv.lock` i `__init__.py` są zgodne; w Windows nowy program czeka na koniec starego;
  - na prawdziwym programie (kopia w folderze tymczasowym, paczka 1.0.1 podstawiona zamiast GitHuba): w tle (nowa wersja odpowiada po ok. 5 s od kliknięcia, nowa ikonka przy zegarze, dane i `.env` bez zmian) w konsoli (to samo okno, `start.bat` podmieniony w trakcie działania) i w obu naraz (program w tle wraca jako 1.0.1, a konsola przy następnej linii też);
  - w Edge: panel z nową wersją, pasek postępu, czekanie na koniec polecenia w konsoli, samoczynne odświeżenie i „Zaktualizowano z wersji…”, a także najnowsza wersja, brak internetu, brak wydań, folder git i zła paczka.
- **Naprawa klonów:**
  - wycięcie obrysu bajt w bajt (końce linii CRLF i LF, polskie znaki), obrys na początku, w środku, na końcu i jako jedyne pole, zapis w jednej linii, jeźdźcy w `Passengers`, tablice z typem, BOM;
  - bez zmian: słowo `BoundingBox` w tekstach (także w `'…'` i ze znakami ucieczki), pole o innej treści, uszkodzone pliki, zbyt głębokie zagnieżdżenie, wynik różny od oryginału;
  - foldery: zakładki, pominięte kopie programu, folder gry, serwera, `customnpcs` i świata prowadzą do klonów; opcja `fix_mc-2025`;
  - naprawa: kopia przed zmianą, tylko pliki z obrysem, drugie uruchomienie bez kopii, klon zapisany od nowa w trakcie, błąd zapisu i brak miejsca na kopię (pliki bez zmian);
  - API: foldery na komputerze, sprawdzenie i naprawa, wynik po przerysowaniu Narzędzi, otwieranie tylko folderu i kopii, odmowy (409) w trakcie migracji, aktualizacji i drugiej naprawy, blokada bez klucza i spoza strony, okno wyboru;
  - na kopii prawdziwych klonów (182 pliki sprzed ręcznej naprawy z 2026-12-15): wynik bajt w bajt taki jak po tamtej naprawie; w Edge: lista z liczbą do naprawy, podsumowanie, naprawa, wynik po powrocie z galerii, „w porządku” po naprawie, wklejony folder gry.
- **Integracyjne** w `Norundria_skins`, na tymczasowych gałęziach `test-*` (bez osobnego repo testowego):
  - test tworzy gałąź od `main`, ustawia na nią `GITHUB_BRANCH`, a na końcu ją usuwa;
  - **nigdy nie pisze na `main`**: skrypt testowy odmawia działania, gdy gałąź to `main`;
  - galeria czyta tylko `main`, więc testowe skiny się w niej nie pojawiają;
  - obrazy testowe są sztuczne (np. losowe piksele), bo po usunięciu gałęzi commit może dalej być dostępny pod swoim SHA;
  - do testu force-push służy tymczasowy ruleset dla `test-*`, usuwany przed skasowaniem gałęzi.

  Scenariusze:
  - wysyłka trwa poniżej 3 s w 95% prób;
  - duplikat zwraca ten sam link;
  - jednoczesne wysyłki;
  - usunięcie pliku zostaje przywrócone przez strażnika w mniej niż 2 minuty, razem ze zgłoszeniem;
  - force-push jest odrzucany.
- **Ręczne** przed wydaniem: przejście PORADNIKA na czystym Windowsie oraz link wklejony w CustomNPC, który pokazuje skin w grze.

---

## 16. Etapy prac

| Faza | Zakres | Kryterium ukończenia | Stan |
|---|---|---|---|
| **0. Test w grze** (Ty, 5 minut) | wklejenie w CustomNPC linku przypiętego do `skin1.png` (109 znaków) i sprawdzenie, czy pole przyjmie link dwa razy dłuższy | wiemy, że linki z GitHuba działają w grze, i znamy limit długości pola | **czeka na Ciebie** |
| **1. Repo skinów** | szablon `skins_repo/`, `tools/setup_skins_repo.py`, ruleset | usunięcie jest cofane, force-push odrzucany | ✔ przywrócenie w 10 s |
| **2. Rdzeń** | `config`, `imaging`, `metadata`, `naming`, `github_store`, `catalog`, `uploader` | wysyłka poniżej 3 s | ✔ 1,0–1,5 s |
| **3. Konsola i `start.bat`** | pętla „wklej link”, polecenia, historia, instalacja `uv` | osoba nietechniczna przechodzi PORADNIK od ZIP-a do pierwszego linku | ✔ zbudowane; próba na czystym Windowsie przed wydaniem |
| **4. Migracja NPC** | `migrate.py` i polecenie `:migruj` | próba na sucho, kopia, zamiana i raport; drugie uruchomienie niczego nie psuje | ✔ na plikach próbnych |
| **5. Pomocnik w przeglądarce** | serwer, galeria, szczegóły z 3D, dodawanie, `galeria.bat` | wszystko z rozdziału 10 działa | ✔ |
| **6. Edytor** | klonowanie, edytor MVP, zapis jako nowy skin | zmieniony skin trafia do repo z polem `parent` | ✔ |
| **7. Integralność i porządek** | rejestr, przywracanie, kopia zapasowa, alerty, ukrywanie znacznikiem | usunięcie zostaje wykryte i odwrócone | ✔ sprawdzone na gałęzi testowej |
| **Dodatek: migracja świata** | `nbt.py`, `world.py`, `:migruj` z folderem świata | NPC postawione w świecie dostają linki z GitHuba, reszta plików bez zmian | ✔ kopia świata Test: 2 NPC zmienione, reszta bajt w bajt |
| **Dodatek: skrót klawiszowy** | `HOTKEY`, odczyt schowka, ikonka przy zegarze, tryb w tle, autostart | skopiowany adres obrazka + skrót = link w schowku, bez czarnego okna | ✔ prawdziwe naciśnięcie klawiszy: link po 1,8–2,0 s (gałąź testowa) |
| **Dodatek: HD i autozapis** | rozdzielczość i pędzel w edytorze, szkice na dysku i w przeglądarce, limit 2 000 000 B, miniatury HD | praca przetrwa zamknięcie karty i programu oraz wyłączenie komputera; skin HD trafia do repo | ✔ w Edge (1024×1024 płynnie); skin HD w grze na serwerze czeka na Ciebie |
| **Dodatek: grupy osób** | nick obowiązkowy, grupy w galerii, `source.type: "world"` | każdy może przeglądać tylko skiny jednej osoby; skiny ze świata osobno; dawne skiny pod `mikoslaf` | ✔ testy i Edge |
| **Dodatek: konto na komputerze** | ekran powitalny, plik konta (DPAPI), blokada bez klucza, galeria w tle bez czarnego okna, nowe skróty | bez klucza nic nie działa; folder wysłany komuś nie zdradza klucza; galeria otwiera się jednym dwuklikiem | ✔ testy i Edge; próba z prawdziwym kluczem czeka na Ciebie |
| **Dodatek: migracja w galerii** | panel „Migracja NPC”, `web/migration.py`, `js/migrate.js`, historia po stronach | migracja świata i klonów bez konsoli, z wyborem folderu i postępem | ✔ testy i Edge; prawdziwe okno wyboru folderu czeka na Ciebie |
| **Dodatek: aktualizacja z galerii** | panel „Aktualizacja programu”, `updates.py`, `selfupdate.py`, `js/update.js`, ponowne uruchomienie w `start.bat` i w tle | nowa wersja z GitHuba jednym kliknięciem, bez ręcznego pobierania i rozpakowywania | ✔ testy, kopia programu (w tle i w konsoli) i Edge; zadziała od pierwszego wydania, które ją zawiera |
| **Dodatek: naprawa klonów** | panel „Naprawa klonów”, `clones.py`, `web/repair.py`, `js/clones.js` | NPC postawiony z naprawionego klonu zostaje tam, gdzie go postawiono; nowe zepsute klony naprawia się jednym kliknięciem | ✔ testy, kopia Twoich klonów (wynik taki jak po naprawie z 2026-12-15) i Edge |
| **Dodatek: przebarwianie** | narzędzie „Przebarwianie” (K), `js/recolor.js`, `js/recolor-tool.js`, zestawy części w „Maluj tylko”, kolory frakcji (`factions.py`, `js/factions.js`, `/api/colours`) | czerwone ubranie zmienia się na niebieskie z cieniowaniem, twarz i reszta bez zmian; ten sam odcień frakcji u wielu NPC | ✔ testy i Edge (na kopii skina z pamięci podręcznej) |
| **Dodatek: zamykanie z galerii** | przycisk „Zamknij program” na pasku, `/api/quit`, `App.quit` w tle i w konsoli | cały program wyłącza się z galerii; trwająca wysyłka i szkic nie przepadają | ✔ testy i Edge |
| **Dodatek: poradnik w galerii** | zakładka „Poradnik”, `js/guide.js`, `js/guide-text.js` | krótka instrukcja strony i konsoli w samym programie, tematy rozwijane | ✔ testy i Edge |
| **Dodatek: raporty z sesji** | zakładka „Sesje”, `sessions/`, `games.py`, `web/session_routes.py`, `js/session*.js` | po sesji powiadomienie, gotowy szkic do poprawienia i raport skopiowany na Discorda | ✔ testy, Edge, prawdziwe logi, Gemini i webhook; opis od prawdziwego Claude czeka na Twój klucz |
| **Dodatek: pisanie na czat** | zakładka „Pisanie”, `spelling.py`, `web/writing_routes.py`, `js/writing.js`, `js/chat-text.js` | tekst bez literówek, podzielony na wiadomości, skopiowany do gry | ✔ testy, Edge i prawdziwe logi |
| **Dodatek: przecinki i formy słów** | `grammar/`, `tools/train_grammar.py`, `/api/writing/sentences`, żółte podpowiedzi w `js/writing.js` | „Wiem że” i „ruszą” zamiast „rusza” podkreślone, dobry tekst zostaje w spokoju | ✔ testy, Edge i prawdziwe logi |
| **Dodatek: zestawy pancerzy** | zakładka „Pancerze”, `armour.py`, `web/armour_routes.py`, `js/armour.js`, `js/armour-set.js`, `armour.json`, nowe nazwy w strażniku | liczby pancerza NPC skopiowane do gry; zestaw jednej osoby widzi i klonuje druga | ✔ testy, Edge na udawanym GitHubie i pierwszy prawdziwy zapis (2026-12-28); wgranie strażnika czeka na właściciela |
| **8. Opcje** | tryb pancerny, `.exe`, malowanie po modelu 3D, pędzel w 64×64 | według potrzeb | — |

- **MVP to Fazy 0–3.** Wersja 1.0 to Fazy 0–7.
- **PORADNIK.md jest jednocześnie specyfikacją zachowania programu.** Każda faza kończy się sprawdzeniem, czy opisane tam kroki działają dokładnie tak, jak napisano.

**Ukrywanie przez dopisanie znacznika** (Faza 7): dodanie pliku `skins/.hidden/<id>.json` domyślnie chowa skin w galerii. Plik skina i jego link zostają na zawsze. To rozwiązuje problem pomyłek bez łamania zasady „nic nie znika”.

---

## 17. Ryzyka

| Ryzyko | Skutek | Zabezpieczenie |
|---|---|---|
| Pole URL w CustomNPC ma limit długości | link się nie mieści | test w Fazie 0; krótsze slugi i foldery albo GitHub Pages (około 20 znaków krócej) |
| Osoba z kluczem celowo usunie plik poza programem | link `raw` nie działa przez około minutę | strażnik przywraca plik i zakłada zgłoszenie; styl `commit` jest odporny; osobne klucze pozwalają odebrać dostęp |
| Awaria GitHub Actions w chwili usunięcia | przywrócenie się opóźnia | historia jest nienaruszona, program ostrzega i przywraca z kopii lokalnej; strażnika można uruchomić ręcznie |
| Zaplanowany workflow wyłączony po 60 dniach bez aktywności | brak cotygodniowej kontroli reguł | wyzwalacz `push` działa dalej, a program sprawdza reguły przy każdym starcie |
| Limity GitHuba przy migracji wielu skinów | migracja trwa dłużej | tempo 60 blobów na minutę, jeden commit na partię |
| Źródła w stratnym WebP (imgbb) | lekko gorsza jakość skina | oznaczenie w raporcie migracji, możliwość wysłania oryginału |
| GitHub ogranicza raw przy dużym ruchu | skiny się nie ładują | każdy gracz pobiera skin raz; zapas: `LINK_STYLE=jsdelivr` |
| Klucz fine-grained działa tylko dla jednego właściciela zasobów | inni nie wystawią sobie klucza sami | klucze wystawiasz Ty (potwierdzone) |
| Właściciel wyłączy ruleset | ochrona słabnie | ostrzeżenie w programie, cotygodniowa kontrola, kopie zapasowe |
| Zmiana plików świata przy włączonym serwerze | serwer nadpisze zmiany albo uszkodzi plik | blokada `session.lock` (od 1.16), kopia zmienianych plików, kontrola bajt w bajt przed zapisem |
| Testy działają w tym samym repo co prawdziwe skiny | błąd w teście mógłby zostawić śmieci na `main` na zawsze | testy tylko na gałęziach `test-*`, blokada zapisu na `main` w skrypcie testowym |
| Zmiany w API GitHuba albo w skinview3d | coś przestaje działać | wersje przypięte w `uv.lock` i `vendor/`; testy integracyjne |
| Skin HD za duży dla CustomNPC | NPC w grze bez skina | wysyłka odrzuca plik ponad 2 000 000 B z wyjaśnieniem; edytor pozwala zmniejszyć rozdzielczość |
| Awaria prądu albo zamknięty program w trakcie edycji | utracona praca | autozapis do 0,5 s po zmianie, w dwóch kopiach: plik z `fsync` i podmianą atomową oraz IndexedDB z `durability: "strict"` |
| Ktoś wyśle komuś folder programu | obca osoba dodaje skiny cudzym kluczem | plik konta zaszyfrowany kontem Windows: tam się nie odczyta, a program go usunie; kopie wysłane przed wersją 1.8 (klucz w `.env`) trzeba unieważnić na GitHubie |
| Aktualizacja przerwana w połowie (antywirus, brak miejsca, wyłączony komputer) | program częściowo w nowej wersji | ponowne próby przy zajętym pliku, wycofanie wszystkiego po błędzie, kopia w `data/aktualizacja/poprzednia-<wersja>`, podmiana w wątku, na który Python czeka przy zamykaniu; w najgorszym razie ręczne rozpakowanie paczki (PORADNIK, rozdział 14) |
| Opcja `fix_mc-2025` w RandomPatches zostaje włączona | każdy nowy klon znowu znika po postawieniu | panel mówi o tym przy wyniku, a naprawę można bezpiecznie powtarzać; na stałe: `fix_mc-2025 = false` w grze i na serwerze (decyzja administratora, wraca wtedy drobny błąd gry MC-2025) |
| Wydanie z błędem (zła wersja, brak plików) | aktualizacja psuje program | workflow odrzuca tag niezgodny z `__version__`; program odrzuca paczkę bez programu albo z inną wersją, zanim cokolwiek zmieni |
| Serwer zmieni układ linii czatu albo walki | w raporcie brakuje osób, nagród albo walki | program czyta tylko wspólne części linii; brak widać od razu obok rozmowy, a każde pole da się wpisać ręcznie. Wzorce są w jednym miejscu, na początku `sessions/logs.py` |
| Google albo Anthropic zmieni modele, limity lub regulamin | opis się nie napisze | kilka darmowych modeli w zapasie, druga firma do wyboru, komunikat mówiący, co zrobić, i „Kopiuj polecenie”, które działa z każdym czatem. Lista modeli jest w jednym miejscu, na początku `sessions/ai.py` |
| AI coś zmyśli albo przekręci | nieprawda w raporcie | polecenie zabrania dopisywania, rozmowa stoi obok opisu, nagrody od AI wymagają kliknięcia, a raport wychodzi dopiero po kliknięciu |
| Windows bez polskiego korektora | zakładka „Pisanie” nie podkreśla błędów | podkreśla je wtedy przeglądarka, a strona mówi, gdzie szukać podpowiedzi i jak dodać słownik w Windows; podział na wiadomości działa bez zmian |
| Żółta podpowiedź jest zła | ktoś zepsuje dobre zdanie | progi ustawione na rzadkie pomyłki, podpis „Chyba…”, nic nie zmienia się bez kliknięcia, a Ctrl+Z cofa poprawkę |
| Zmienią się wartości, przedmioty albo zasady w systemie walki | stare zestawy pokazywałyby złe liczby | zestawy pamiętają tylko części i jakość, a punkty, ceny i wagi są w jednym pliku (`armour.json`). Zmiana wymaga wydania programu: kto go nie zaktualizuje, liczy po staremu |
| Nowy komputer, reinstalacja Windows albo inne konto | zapisany klucz się nie odczyta | program usuwa plik, wyjaśnia dlaczego i prosi o klucz; ten sam klucz od administratora można wpisać ponownie |

---

## 18. Decyzje i otwarte pytania

**Potwierdzone**

| Temat | Decyzja |
|---|---|
| Klucze | osobny klucz dla każdej osoby, wystawiany przez Ciebie |
| Formaty | wszystkie: 64×32, 64×64, HD; nietypowe wymiary po potwierdzeniu |
| Rozmiar pliku skina | najwyżej 2 000 000 B, bo więcej CustomNPC na serwerze nie pobierze |
| Szkice edytora | na dysku (`data/szkice`) i w przeglądarce (IndexedDB); wygrywa nowszy |
| `skin1.png` | usunięty |
| Migracja plików NPC | w zakresie |
| Narzędzie | `uv` zamiast Poetry |
| Zakres | dwie funkcje na komputerze: konsola + strona-pomocnik; bez telefonu, QR i PIN-u |
| Szybkość | ~2 s w konsoli; tryb szybki zamiast PR (zaakceptowany) |
| Repozytoria | kod w `Norundria_skins_system` (założone), skiny w `Norundria_skins`; `CustomNpcFixer` bez zmian |
| Testy | bez repo testowego, na gałęziach `test-*` |
| Migracja NPC w świecie | tak: pliki regionów i `.dat`, od wersji 1.5 (dawne pytanie Q3) |
| Nick | obowiązkowy i wpisywany raz; bez niego program nie działa (ekran powitalny albo pytanie w konsoli) |
| Funkcja główna | strona galerii; konsola zostaje, pod osobnym skrótem (wersja 1.8) |
| Klucz i nick | wpisywane na stronie, a w konsoli, gdy to ona ruszy pierwsza; zapisane razem w `data\konto.bin`, zaszyfrowanym DPAPI; plik z innego komputera albo konta program sam usuwa. Nie cookies ani `localStorage`: klucz jest potrzebny też konsoli i skrótowi klawiszowemu, a nie tylko przeglądarce (zamyka dawne pytanie Q2 o klucz w `.env`) |
| Bez klucza | program nie działa wcale (strona, konsola, skrót); nie ma trybu tylko do oglądania |
| Uruchamianie | „Norundria Skins” otwiera galerię bez czarnego okna (program w tle); „Norundria konsola” otwiera konsolę |
| Grupy w galerii | po nicku, bez rozróżniania wielkości liter; skiny ze świata w grupie „nick (ze świata)”; skiny z migracji klonów pod samym nickiem |
| Skiny sprzed nicku | należą do `mikoslaf` (właściciela repo); plików nie zmieniamy |
| Znikające klony | program usuwa obrys `BoundingBox` z plików klonów (panel „Naprawa klonów”, wersja 1.11); ustawień RandomPatches nie zmienia |
| Przebarwianie | narzędzie w edytorze (wersja 1.12): klik w kolor zaznacza grupę odcieni, nowy kolor dostaje dokładnie kliknięty odcień, reszta przesuwa się o tyle samo; pędzel i „Maluj tylko” ograniczają miejsce; do „Zastosuj” tylko podgląd |
| Kolory frakcji | na tym komputerze (`data/kolory_frakcji.json`), nie w repo skinów; wspólne dla wszystkich skinów w edytorze |
| Aktualizacja programu | przyciskiem w galerii, z najnowszego wydania na GitHubie (ta sama paczka co do ręcznego pobrania); podmiana tylko zmienionych plików, z kopią, i ponowne uruchomienie programu (wersja 1.10) |
| Skiny mobów | model rozpoznaje program albo wybiera osoba; tekstury 2:1 zapisane jako kwadrat; edytor bez osobnych narzędzi dla mobów (wersja 1.17) |
| Moby z innych modów | na razie płaski obrazek w galerii; model zapisany taki, jaki jest |
| Raporty z sesji | w tym programie, a nie w osobnym; na razie tylko dla właściciela i tylko z sesji, które prowadzi; jeden raport na raz (wersja 1.18) |
| Tytuł sesji | z opisu w „punkty dodaj…”, od AI albo wpisany ręcznie; w rozmowach OOC program go nie szuka |
| Wysyłanie raportu | kopiowanie na zwykły kanał; webhook opcjonalny, gdyby kiedyś powstał |
| Model AI do opisów | wybierany przez prowadzącego; od Google tylko darmowe, domyślnie Gemini Helium; Claude płatny, z własnym kluczem |
| Szkic pisany sam po sesji | domyślnie wyłączony, bo wysyła zapis sesji do AI bez kliknięcia, a z modelem Claude każdy taki szkic kosztuje |
| Pisanie na czat | osobna zakładka, dla każdego; tekst jest w niej tylko na chwilę i nigdzie się nie zapisuje (wersja 1.19) |
| Słowa znane przy pisaniu | własny słownik, imiona postaci i często padające nazwy z logów |
| Przecinki i formy słów | małe modele w programie, uczone tylko na publicznych tekstach; bez serwera, bez AI i bez Javy (wersja 1.20) |
| Komenda przy pisaniu | wpisywana w polu razem z tekstem; dalszy ciąg w następnym bloczku program zaczyna od niej sam |
| Zestawy pancerzy | wspólne, w repozytorium skinów, a nie lokalnie; w pliku tylko części i jakość (decyzje właściciela, 2026-12-28) |
| Cudzy zestaw pancerza | zmienia i usuwa tylko autor, inni go klonują (decyzja właściciela, 2026-12-28) |
| Zaokrąglanie punktów pancerza | w dół, dopiero suma strefy (decyzja właściciela, 2026-12-28) |
| Pancerze w programie | tylko z „Cennika 3.0”; przedmioty z „Systemu Walki” usunięte, a miejsca zgodne ze zrzutem ekranu z gry (decyzja właściciela, 2026-12-28) |
| Cena i waga zestawu | suma wszystkich części: cena w arjonach, waga w kilogramach (decyzje właściciela, 2026-12-28) |
| Chodząca twierdza | +15% punktów pancerza za każdy z 4 poziomów, tylko w wyniku, a nigdy w zapisanym zestawie (decyzja właściciela, 2026-12-28); poziomy się dodają, a nie mnożą |
| Szablony pancerzy | kilka gotowych zestawów, wszystkie w jakości standardowej (decyzja właściciela, 2026-12-28); w programie, nie w repozytorium skinów |
| Tekst po wklejeniu do gry | zostaje w bloczkach aż do „Wyczyść”, a Ctrl+Z go przywraca |

**Otwarte** (program jest zbudowany według rekomendacji; każdą można jeszcze zmienić)

| # | Pytanie | Przyjęte |
|---|---|---|
| Q6 | Zakładka „Sesje” dla innych prowadzących? Regulamin Google wymaga płatnego planu, gdy program udostępnia się innym w EOG | **później:** każdy może włączyć zakładkę w `.env`, a opis zrobić przez „Kopiuj polecenie”; pisanie z AI u innych po decyzji o płatnym planie |
| Q5 | Poprawianie modelu skinów, które już są w repo (np. zły wynik zgadywania)? Pliku zmienić nie wolno, ale mógłby to zrobić osobny znacznik, np. `skins/.model/<id>-<n>.json` | **później:** na razie strona skina pokazuje go na innym modelu („Pokaż na modelu”), a nowy skin z poprawionym modelem da się dodać z edytora |
| Q4 | Domyślny styl linku: `raw` (~103 znaki) czy niezniszczalny `commit` (~139)? | **rozstrzygnięte (2026-12-16):** `commit`, bo podmiana pliku w repo nie zmienia wtedy skinów NPC. Faza 0 sprawdzi jeszcze, czy pole w CustomNPC przyjmuje 139 znaków; jeśli nie, `LINK_STYLE=raw` |

---

## 19. Materiały

- GitHub: [dostępne reguły rulesetów](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)
- GitHub: [klucze fine-grained](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens)
- GitHub: [tworzenie i aktualizacja pliku (Contents API)](https://docs.github.com/en/rest/repos/contents#create-or-update-file-contents)
- GitHub: [Git Data API: drzewa](https://docs.github.com/en/rest/git/trees)
- [skinview3d](https://github.com/bs-community/skinview3d): podgląd 3D skinów (MIT)
- [uv](https://docs.astral.sh/uv/): instalacja Pythona i bibliotek
- [Morfologik](https://github.com/morfologik/morfologik-stemming): słownik form polskich słów (BSD); [Tatoeba](https://tatoeba.org/pl/downloads) (CC BY 2.0 FR) i [Wolne Lektury](https://wolnelektury.pl): teksty do nauki modeli
