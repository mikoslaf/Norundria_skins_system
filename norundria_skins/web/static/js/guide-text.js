// Treść zakładki „Poradnik”: krótko i bez technikaliów, dla osoby, która pierwszy raz widzi program.
// Pełny opis jest w PORADNIK.md. Bez DOM, więc da się to sprawdzić w Node (tests/js/guide.test.mjs).
//
// Znaczniki w tekście: **pogrubienie**, [[Ctrl+V]] klawisz, `:g` polecenie, [Narzędzia](#/tools) link w programie.
// Bloki: napis (akapit), { steps } (kroki po kolei), { list }, { pairs: [[co, opis]] }, { note } (wskazówka).
// Dział z polem only: "sessions" widać tylko wtedy, gdy program ma włączoną tę zakładkę (status z serwera).

export const ESSENTIALS = [
  "Program daje skinom **stałe linki**, które wklejasz NPC w CustomNPC. Taki link nigdy nie wygasa.",
  "Najszybciej: skopiuj adres obrazka ze skinem, naciśnij [[Ctrl+Alt+V]] i wklej link w grze klawiszami [[Ctrl+V]].",
  "Dodanego skina **nie da się usunąć ani podmienić**, dlatego link zawsze działa. Pomyłkę możesz najwyżej ukryć w galerii.",
];

export const GUIDE = [
  {
    id: "galeria",
    title: "Galeria w przeglądarce",
    hint: "Główna część programu: ta strona. Działa w tle, bez czarnego okna.",
    topics: [
      {
        id: "uruchamianie",
        title: "Włączanie i zamykanie programu",
        body: [
          "Kliknij dwa razy skrót **Norundria Skins** na pulpicie. Po kilku sekundach otworzy się ta strona, a przy zegarze pojawi się ikonka programu (czasem schowana pod strzałką **^**).",
          "Strona działa tylko wtedy, gdy program jest włączony. Kartę przeglądarki możesz zamknąć, a program dalej działa w tle.",
          "Program wyłączysz przyciskiem **Zamknij program** w prawym górnym rogu strony albo w menu ikonki przy zegarze: **Zakończ**.",
          { note: "Chcesz, żeby program sam włączał się razem z komputerem? Kliknij ikonkę przy zegarze i zaznacz **Uruchamiaj w tle razem z Windows**." },
        ],
      },
      {
        id: "skrot",
        title: "Najszybciej: skrót Ctrl+Alt+V",
        body: [
          { steps: [
            "W przeglądarce albo na Discordzie kliknij obrazek ze skinem prawym przyciskiem myszy i wybierz **Kopiuj adres obrazu**.",
            "Naciśnij [[Ctrl+Alt+V]]. Nie musisz otwierać tej strony.",
            "Po około 2 sekundach zobaczysz powiadomienie „Skin wysłany”. Link jest już w schowku: wklej go w grze klawiszami [[Ctrl+V]].",
          ] },
          "Zamiast adresu obrazka możesz skopiować link do strony z obrazkiem albo plik PNG z folderu.",
          { note: "Skrót wysyła tylko to, co jest w schowku w chwili naciśnięcia. Ostatni link skopiujesz jeszcze raz z menu ikonki przy zegarze: **Skopiuj ostatni link**." },
        ],
      },
      {
        id: "szukanie",
        title: "Szukanie skina i kopiowanie linku",
        body: [
          { list: [
            "Wpisz nazwę albo nick w wyszukiwarkę u góry galerii. Klawisz [[/]] od razu przenosi do niej kursor.",
            "W wierszu **Osoba** kliknij nick, żeby zobaczyć skiny jednej osoby. **wszyscy** pokazuje znowu wszystkie.",
            "W wierszu **Folder** wybierzesz np. tylko skiny NPC.",
            "Pod skinem kliknij **Kopiuj link** i wklej go w grze.",
          ] },
          "Skin oznaczony **HD** ma drobniejsze szczegóły. W grze wklejasz go tak samo jak zwykły.",
        ],
      },
      {
        id: "dodawanie",
        title: "Dodawanie nowego skina",
        body: [
          { steps: [
            "Kliknij [Dodaj skin](#/add) albo po prostu wklej link klawiszami [[Ctrl+V]] lub przeciągnij plik PNG w dowolne miejsce strony.",
            "Sprawdź postać w podglądzie 3D.",
            "Wpisz nazwę, np. „Kowal Józek”, i wybierz folder: kliknij jeden z istniejących pod polem albo wpisz nowy.",
            "Kliknij **Wyślij**. Po około 2 sekundach dostaniesz link z przyciskiem **Kopiuj link**.",
          ] },
          { note: "Jeśli ktoś już dodał ten sam obrazek, dostaniesz jego istniejący link, a skin nie doda się drugi raz." },
        ],
      },
      {
        id: "moby",
        title: "Skiny mobów: świnie, pająki, konie…",
        body: [
          "Program sam rozpoznaje, czy obrazek to skin gracza, czy moba, np. świni albo pająka. W galerii skin moba ma pod nazwą znaczek z nazwą moba i pokazuje się w 3D na jego modelu.",
          { steps: [
            "Dodaj skin moba tak jak każdy inny: przez [Dodaj skin](#/add), skrótem [[Ctrl+Alt+V]] albo w konsoli.",
            "Na stronie [Dodaj skin](#/add) przed wysłaniem zobaczysz, co program rozpoznał. Pomylił się? Wybierz model z listy **Model**.",
            "W grze ustaw NPC ten sam model moba i wklej link przy skinie jak zwykle.",
          ] },
          { list: [
            "Tekstury mobów są często dwa razy szersze niż wyższe. Program zapisuje je jako kwadrat (każdy wiersz dwa razy), bo CustomNPC psuje prostokątne tekstury mobów. W grze wygląda to tak samo.",
            "Niektóre rzeczy gra dokłada sama: wełnę owcy, strój osadnika, świecące oczy pająka, zieloną galaretę szlamu. Podgląd mówi o tym pod spodem.",
            "Zombie, posucha i topielca program bierze za skin gracza, bo mają ten sam układ tekstury. Wybierz dla nich model z listy.",
            "Skiny dodane przed tą wersją program rozpoznaje sam przy wyświetlaniu. **Pokaż na modelu** pod podglądem pokaże skin na innym modelu, gdy program się pomylił.",
          ] },
          { note: "Moba z innego moda galeria pokazuje jako płaski obrazek, bo program nie zna jego modelu." },
        ],
      },
      {
        id: "podglad",
        title: "Podgląd skina w 3D",
        body: [
          "Kliknij skin w galerii. Postać obracasz, przeciągając myszą, a kółkiem myszy ją przybliżasz. Przyciski pod spodem:",
          { pairs: [
            ["Kopiuj link", "link do wklejenia w grze. Jest „stały”: działa nawet wtedy, gdy ktoś usunie albo podmieni skin na GitHubie"],
            ["Kopiuj link stały", "widać go tylko przy krótszych linkach (ustawienie `LINK_STYLE=raw`). Daje dłuższy link, który działa nawet wtedy, gdy ktoś usunie skin z GitHuba"],
            ["Pobierz PNG", "plik skina na Twój komputer"],
            ["Klonuj i edytuj", "kopia skina w edytorze; oryginał się nie zmieni"],
            ["Ukryj w galerii", "chowa pomyłkę z galerii, a jej link dalej działa"],
          ] },
        ],
      },
      {
        id: "edytor",
        title: "Edycja skina",
        body: [
          "Edytor robi kopię skina. Zapisujesz ją jako nowy skin z nowym linkiem, a oryginał zostaje bez zmian.",
          { steps: [
            "Otwórz skin w galerii i kliknij **Klonuj i edytuj**.",
            "Wybierz kolor po prawej i maluj po teksturze. Kolor ze skina pobierzesz, klikając go z przytrzymanym [[Ctrl]].",
            "Chcesz malować np. tylko rękę? Wybierz ją obok napisu **Maluj tylko**, a program nie pozwoli wyjść poza nią.",
            "Gotowe? Kliknij **Zapisz…** albo naciśnij [[Ctrl+S]], wpisz nazwę i kliknij **Zapisz jako nowy skin**.",
          ] },
          { pairs: [
            ["Ołówek [[B]]", "maluje piksele"],
            ["Gumka [[E]]", "usuwa piksele z warstwy zewnętrznej (kaptur, kurtka)"],
            ["Wiadro [[G]]", "wypełnia obszar jednym kolorem"],
            ["Pipeta [[I]]", "pobiera kolor ze skina"],
            ["Przebarwianie [[K]]", "zmienia kolor całej części stroju (niżej)"],
            ["Lustro [[M]]", "maluje od razu po obu stronach postaci"],
            ["[[Ctrl+Z]] / [[Ctrl+Y]]", "cofa albo powtarza zmianę"],
          ] },
          "Kółko myszy przybliża teksturę, a spacja z przeciąganiem myszy ją przesuwa.",
          "Skin moba edytujesz tak samo, tylko bez **Maluj tylko** i **Lustra**, bo te są dla części ciała gracza.",
          { note: "Praca zapisuje się sama co chwilę. Gdy zamkniesz kartę albo program, nic nie przepadnie: w galerii zobaczysz ramkę **Niedokończone szkice** z przyciskiem **Dokończ**." },
        ],
      },
      {
        id: "przebarwianie",
        title: "Przebarwianie: inny kolor stroju",
        body: [
          "Przebarwianie zmienia kolor całej części stroju naraz, np. czerwony płaszcz na niebieski. Cieniowanie zostaje.",
          { steps: [
            "W edytorze kliknij **Przebarwianie** albo naciśnij [[K]]. Po lewej pojawi się panel.",
            "Kliknij kolor na skinie, np. na płaszczu. Program zaznaczy go razem z jaśniejszymi i ciemniejszymi odcieniami.",
            "Wybierz **Nowy kolor**. Skin od razu pokazuje, jak będzie wyglądał.",
            "Kliknij **Zastosuj**. [[Ctrl+Z]] cofa całe przebarwienie naraz.",
          ] },
          { list: [
            "Zaznaczyło się za mało albo za dużo? Przesuń suwak **Zakres**.",
            "Jeden kolor ma zostać bez zmian? Kliknij go z przytrzymanym [[Shift]].",
            "Tylko jeden rękaw? Kliknij **Pędzel** w panelu, pomaluj to miejsce i wróć do **Wybieraj kolory**.",
            "**Kolory frakcji** to kolory zapisane pod nazwą, np. „Granat straży”. Dzięki nim cała frakcja ma ten sam odcień. Zapiszesz je przyciskiem **+ Zapisz obecny kolor**.",
          ] },
        ],
      },
      {
        id: "narzedzia",
        title: "Narzędzia: konto, aktualizacja, kopia",
        body: [
          "W zakładce [Narzędzia](#/tools) znajdziesz:",
          { pairs: [
            ["Konto na tym komputerze", "Twój nick i zmiana klucza. Zanim oddasz komputer komuś innemu, kliknij **Usuń klucz z tego komputera**"],
            ["Aktualizacja programu", "gdy wyjdzie nowa wersja, u góry strony pojawi się pasek z przyciskiem **Zaktualizuj**. Program sam się podmieni i uruchomi ponownie"],
            ["Kopia zapasowa", "wszystkie skiny w jednym pliku ZIP. Warto ją zrobić raz na jakiś czas"],
            ["Historia wysyłek", "wszystkie skiny wysłane z tego komputera, razem z linkami"],
          ] },
        ],
      },
      {
        id: "npc",
        title: "Narzędzia: stare linki u NPC i znikające klony",
        body: [
          "**Migracja NPC** zamienia stare linki do skinów (np. z imgur) na stałe linki. Działa u NPC postawionych w świecie i w klonach z Mob Clonera.",
          { steps: [
            "Wyjdź ze świata do menu gry albo zatrzymaj serwer.",
            "W [Narzędziach](#/tools), w panelu **Migracja NPC**, kliknij świat albo klony z listy (albo **Wybierz folder…**).",
            "Program najpierw tylko sprawdza i pokazuje, co zmieni.",
            "Kliknij **Zrób kopię i zamień linki**. Kopia powstaje przed zmianami, więc zawsze da się wrócić.",
          ] },
          "**Naprawa klonów** pomaga, gdy NPC postawiony z Mob Clonera po chwili znika albo wraca na stare miejsce. Wybierz klony w panelu, kliknij **Zrób kopię folderu i napraw** i postaw NPC jeszcze raz.",
          { note: "Świat z serwera na hostingu najpierw pobierz na komputer. Po zamianie wgraj z powrotem pliki z listy **Pokaż zmienione pliki**." },
        ],
      },
    ],
  },
  {
    id: "konsola",
    title: "Konsola (czarne okno)",
    hint: "Dla chętnych: to samo co galeria, tylko wpisujesz linki i polecenia.",
    topics: [
      {
        id: "konsola-start",
        title: "Kiedy i jak jej używać",
        body: [
          "Konsola to czarne okno, w którym wklejasz linki i wpisujesz polecenia. Nie musisz z niej korzystać, bo galeria robi to samo. Przydaje się, gdy wolisz pisać niż klikać.",
          "Uruchomisz ją skrótem **Norundria konsola** na pulpicie. Zamkniesz ją poleceniem `:koniec` albo krzyżykiem okna.",
          { note: "Kliknięcie w czarne okno może zacząć zaznaczanie tekstu i wstrzymać program (w tytule okna pojawi się słowo **Zaznacz**). Naciśnij wtedy [[Esc]]." },
        ],
      },
      {
        id: "konsola-wysylanie",
        title: "Wysyłanie skina",
        body: [
          { steps: [
            "Skopiuj adres obrazka: prawy przycisk myszy na obrazku i **Kopiuj adres obrazu**.",
            "Kliknij w czarne okno, wklej link klawiszami [[Ctrl+V]] albo prawym przyciskiem myszy i naciśnij [[Enter]].",
            "Zielone `√` znaczy, że się udało. Link jest już w schowku: wklej go w grze.",
          ] },
          "Po spacji możesz od razu dopisać nazwę skina, np. `https://i.imgur.com/abc.png Kowal Józek`. Zamiast linku możesz też przeciągnąć do okna plik PNG i nacisnąć [[Enter]].",
        ],
      },
      {
        id: "konsola-polecenia",
        title: "Najprzydatniejsze polecenia",
        body: [
          "Wpisz polecenie w oknie i naciśnij [[Enter]]:",
          { pairs: [
            ["`:g`", "otwiera galerię w przeglądarce"],
            ["`:folder gracze`", "kolejne skiny trafią do folderu „gracze”"],
            ["`:historia`", "ostatnio wysłane skiny i ich linki"],
            ["`:migruj`", "zamienia stare linki u NPC; najpierw pokaże, co zmieni, i zapyta"],
            ["`:klucz`", "zmienia klucz"],
            ["`:kopia`", "kopia zapasowa wszystkich skinów"],
            ["`:pomoc`", "lista wszystkich poleceń"],
            ["`:koniec`", "zamyka konsolę"],
          ] },
          { note: "Gdy program pyta i na końcu pytania jest `[t/N]`, wpisz `t` i naciśnij [[Enter]], żeby się zgodzić. Sam [[Enter]] znaczy „nie”." },
        ],
      },
    ],
  },
  {
    id: "sesje",
    only: "sessions",
    title: "Sesje: raport po sesji RP",
    hint: "Program czyta logi gry i sam układa raport z sesji, którą prowadzisz.",
    topics: [
      {
        id: "sesje-raport",
        title: "Raport krok po kroku",
        body: [
          { steps: [
            "Po sesji otwórz zakładkę [Sesje](#/sessions) i przy najnowszej kliknij **Zrób raport**.",
            "Uczestnicy, NPC i nagrody są już wpisane z logów. Kliknij imię, żeby je poprawić albo przenieść, a **×** usuwa osobę z raportu.",
            "Kliknij **Napisz opis z AI** albo napisz opis samodzielnie. Obok masz całą rozmowę, więc łatwo sprawdzisz, czy wszystko się zgadza.",
            "Kliknij **Kopiuj raport** i wklej go na Discordzie klawiszami [[Ctrl+V]]. Pogrubienia pojawią się same.",
          ] },
          "Nie musisz pamiętać o tej stronie: gdy program działa w tle, kilka minut po zamknięciu gry pokaże powiadomienie, a jego kliknięcie otwiera raport. Jeśli gra zostaje włączona, powiadomienie przyjdzie 45 minut po ostatniej wypowiedzi.",
          "Tytuł wpisuje się sam z opisu w `/punkty dodaj`, jeśli serwer pokazuje go na czacie. Bez tego proponuje go AI.",
          "Zmiany zapisują się same. Długi raport program dzieli na części, które mieszczą się w wiadomości na Discordzie: kopiuj je po kolei.",
          { note: "Raport powstaje zawsze z jednej sesji, tej, którą otworzysz. Nic nie trafia na Discorda bez Twojego kliknięcia." },
        ],
      },
      {
        id: "sesje-ai",
        title: "Opis pisany przez AI",
        body: [
          "Opis pisze Gemini od Google (za darmo) albo Claude od Anthropic (płatny). Przy pierwszym kliknięciu **Napisz opis z AI** program pokaże, skąd wziąć klucz. Wklejasz go tylko raz.",
          { list: [
            "W polu **Uwagi dla AI** wpisz, co podkreślić albo pominąć, i kliknij **Napisz jeszcze raz**. Poprzedni opis wróci przyciskiem **Przywróć poprzedni opis**.",
            "Pod nagrodami AI może podpowiedzieć przedmioty i straty, o których była mowa w rozmowie. Do raportu trafią dopiero po kliknięciu **Dodaj**.",
            "**Zmień model** obok przycisków pozwala wybrać, który model pisze. Gdy darmowy jest przeciążony albo skończył mu się dzienny limit, program sam prosi inny darmowy. Płatnego nie włączy bez Ciebie.",
            "Bez klucza też się da: **Kopiuj polecenie**, wklej je w dowolnym czacie z AI, a odpowiedź wklej z powrotem w raporcie.",
          ] },
          "Wypowiedzi w języku, którego Twoja postać nie zna, AI dostaje z dopiskiem, że nikt ich nie zrozumiał, więc nie zgaduje, co znaczyły.",
          { note: "AI czasem coś pomyli. Zanim wyślesz raport, przeczytaj opis i popraw go w tym samym polu." },
        ],
      },
      {
        id: "sesje-granice",
        title: "Sesja jest rozbita albo ma za dużo",
        body: [
          "Rozłączenie z serwera, ponowne włączenie gry i granie po północy niczego nie psują: program sam składa jedną sesję z kilku logów. Czasem jednak musisz mu pomóc:",
          { pairs: [
            ["Sesja miała długą przerwę albo dokończyliście ją innego dnia", "**Połącz z inną sesją** u góry raportu i **Połącz** przy właściwej"],
            ["Na początku albo na końcu jest coś, co nie należy do sesji", "kliknij linię w rozmowie i wybierz **Zacznij raport od tej linii** albo **Zakończ raport na tej linii**"],
            ["W jednym raporcie są dwie różne sesje", "przy przerwie w rozmowie kliknij **Rozdziel tutaj na dwie sesje**"],
            ["To nie była sesja, tylko zwykła rozmowa", "**To nie sesja** ukrywa ją na liście"],
          ] },
          "Niczego nie tracisz: odcięta część staje się osobną sesją i możesz ją z powrotem połączyć, a ukryta wraca po zaznaczeniu **Pokaż też sesje, których nie prowadzę, i ukryte**.",
        ],
      },
      {
        id: "sesje-ustawienia",
        title: "Discord, powiadomienia i inne ustawienia",
        body: [
          "Przycisk **Ustawienia** jest u góry zakładki [Sesje](#/sessions):",
          { pairs: [
            ["Model AI", "który model pisze opisy. Pod listą dodasz albo usuniesz klucze obu firm"],
            ["Po każdej sesji sam napisz szkic", "AI pisze opis od razu po sesji, więc z powiadomienia otwierasz gotowy szkic. Na Discorda nic nie trafia samo"],
            ["Jak ma pisać?", "stałe uwagi dla AI, np. „krótkimi zdaniami”"],
            ["Powiadomienia", "czy program ma dać znać, że sesja się skończyła"],
            ["Webhook Discorda", "gdy kanał ma webhook, przy raporcie pojawi się przycisk **Wyślij na Discorda**"],
            ["Nicki narratora", "inne konta Minecrafta, z których prowadzisz sesje"],
          ] },
          { note: "Klucze AI i adres webhooka są zaszyfrowane na tym komputerze. Adresu webhooka nikomu nie podawaj: kto go zna, może pisać na kanale." },
        ],
      },
    ],
  },
  {
    id: "pisanie",
    title: "Pisanie: tekst na czat bez błędów",
    hint: "Miejsce na kwestie i narrację, zanim wkleisz je do gry.",
    body: [
      { steps: [
        "Otwórz zakładkę [Pisanie](#/write) i pisz. Błędy podkreślają się same, gdy skończysz słowo albo zdanie i gdy zrobisz krótką przerwę.",
        "Kliknij podkreślone słowo i wybierz poprawkę. Z klawiatury: [[Ctrl+Spacja]], a potem [[Enter]].",
        "Zaznacz bloczek klawiszami [[Ctrl+A]], skopiuj [[Ctrl+C]] i wklej na czacie w grze [[Ctrl+V]]. Do następnego bloczka przechodzi [[Tab]].",
        "**Wyczyść** opróżnia wszystkie bloczki naraz. Jeśli to pomyłka, [[Ctrl+Z]] przywraca tekst.",
      ] },
      { pairs: [
        ["Czerwone podkreślenie", "nie ma takiego słowa"],
        ["Żółte podkreślenie", "za tym słowem chyba brakuje przecinka albo pasuje tu inna forma, np. „rusza” zamiast „ruszą”"],
        ["Długi tekst", "jeden bloczek to jedna wiadomość, do 256 znaków razem z komendą. Gdy brakuje miejsca, tekst sam przechodzi do następnego, a przerwana czynność dostaje gwiazdkę na końcu i na początku dalszego ciągu"],
        ["Komenda, np. `/nar 25`", "wpisz ją na początku. Dalszy ciąg w następnym bloczku zaczyna się od tej samej komendy"],
        ["[[Enter]]", "zaczyna nową wiadomość"],
        ["Imiona i nazwy", "program zna z logów gry imiona postaci i nazwy, które często w nich padają, także w odmianie. Pisz je wielką literą"],
        ["Dobre słowo jest podkreślone na czerwono", "kliknij je i wybierz **Dodaj … do słownika**. Twój słownik jest pod bloczkami: kliknięcie słowa usuwa je z niego"],
      ] },
      "Tekst nigdzie się nie zapisuje i nie wychodzi z tego komputera. Znika, gdy odświeżysz albo zamkniesz stronę.",
      { note: "Żółte podpowiedzi to domysł: program znajduje większość brakujących przecinków, ale nie wszystkie, i czasem się myli. Zbędnych przecinków nie szuka." },
    ],
  },
  {
    id: "pancerze",
    title: "Pancerze: zestawy dla NPC",
    hint: "Liczby pancerza do gry, cena i waga, policzone z tego, co NPC ma na sobie.",
    body: [
      { steps: [
        "Otwórz zakładkę [Pancerze](#/armour) i kliknij miejsce na postaci, np. **G. głowa**. Po prawej zobaczysz, co można tam założyć.",
        "Przy przedmiocie kliknij jakość: na przyciskach są punkty i cena. **Zdejmij** opróżnia miejsce.",
        "Rzeczy na ręce i nogi zakładają się od razu po obu stronach. Mają się różnić? Odznacz **Obie strony naraz** nad listą.",
        "Liczby na dole zmieniają się od razu. **Kopiuj** daje całą linijkę do gry: głowa, tułów, lewa ręka, prawa ręka, lewa noga, prawa noga.",
        "Chcesz wrócić do zestawu później? Wpisz nazwę (i etykiety, np. Straż, Brama) i kliknij **Zapisz**.",
      ] },
      { pairs: [
        ["P. i L.", "prawa i lewa strona postaci. Prawa jest po lewej stronie ekranu, bo postać stoi przodem do Ciebie"],
        ["G., Ś. i D.", "górna, środkowa i dolna warstwa. Górna jest na wierzchu, dolna przy ciele"],
        ["Trzy liczby", "ochrona przed obrażeniami ciętymi, kolnymi i obuchowymi. Gra przyjmuje całe liczby, więc suma jest zaokrąglona w dół. Dokładną widać pod spodem"],
        ["Jakość zestawu", "**▲ Wyższa** i **▼ Niższa** zmieniają jakość wszystkich części naraz o jeden stopień. Część, która ma już skrajną jakość, przy niej zostaje"],
        ["Cena i waga", "sumy z całego zestawu, według „Cennika 3.0”. Ceny są w arjonach (₳). Naręczaki, rękawice, bigwanty i trzewiki liczą się na sztuki, a spodnie są jedne na obie nogi. Nie kopiują się razem z linijką do gry"],
        ["Chodząca twierdza", "poziom tej specjalizacji wybierasz obok liczb na dole. Każdy dodaje 15% do punktów pancerza, także przy kopiowaniu. Nie zapisuje się w zestawie: następny otwarty zestaw zaczyna od 0"],
        ["Szablony", "osiem gotowych zestawów na liście po lewej, od bandyty po rycerza, wszystkie w jakości standardowej. Kliknij szablon i skopiuj liczby albo przerób go na własny zestaw: **Klonuj**, nazwa, **Zapisz**"],
        ["Pomyłka", "cofa ją **↶ Cofnij** albo [[Ctrl+Z]]. [[Ctrl+Y]] przywraca to, co się cofnęło"],
        ["Dużo zestawów", "**Szukaj zestawu** sprawdza nazwy, nicki i etykiety. Kliknięta etykieta zostawia na liście tylko zestawy, które ją mają"],
        ["Starsze wersje", "daty poprzednich zapisów pod nazwą zestawu. Kliknij datę, żeby zobaczyć tamtą wersję, a potem **Zapisz**, jeśli chcesz do niej wrócić"],
        ["Cudzy zestaw", "możesz go otworzyć i skopiować liczby. Żeby go zmienić, kliknij **Klonuj**: powstanie Twoja kopia"],
      ] },
      "Zestawy są wspólne: po zapisaniu widzą je wszyscy. Zmienić albo usunąć zestaw może tylko jego autor.",
      { note: "Zestaw pamięta części i ich jakość, a nie liczby. Gdy zmienią się punkty albo ceny w cenniku, po aktualizacji programu stare zestawy same pokażą nowe." },
    ],
  },
  {
    id: "w-grze",
    title: "W grze: wklejanie linku u NPC",
    hint: "Co zrobić z linkiem w CustomNPC.",
    body: [
      { steps: [
        "Weź **NPC Wand** i kliknij NPC prawym przyciskiem myszy.",
        "Przejdź do zakładki wyglądu (**Display**).",
        "Przy skinie klikaj przycisk obok pola skina, aż pokaże się **URL**. Jeśli są dwie opcje, dla skinów 64×64 wybierz **Url 64x64**.",
        "Kliknij w pole i wklej link klawiszami [[Ctrl+V]].",
        "Zamknij okno. Skin może pojawić się po kilku sekundach.",
      ] },
      "Skiny HD wklejasz tak samo. Postać w grze ma ten sam rozmiar, tylko więcej szczegółów.",
      "Skin moba (np. świni) też wklejasz tak samo, ale NPC musi mieć w wyglądzie ten sam model moba. Jaki, widać na znaczku pod nazwą skina w galerii.",
      "Link kończy się na `.png`. Jeśli pole w grze ucina jego końcówkę, poproś administratora o ustawienie krótszych linków (`LINK_STYLE=raw`).",
    ],
  },
  {
    id: "problemy",
    title: "Gdy coś nie działa",
    hint: "Najczęstsze kłopoty i co z nimi zrobić.",
    body: [
      { pairs: [
        ["Skin nie pojawia się w grze", "wklej link w pasek adresu przeglądarki. Jeśli widać obrazek, link jest dobry: sprawdź w grze tryb **Url** albo **Url 64x64** i czy na końcu linku nie ma spacji"],
        ["[[Ctrl+Alt+V]] nic nie robi", "sprawdź, czy przy zegarze jest ikonka programu (także pod strzałką **^**). Jeśli jej nie ma, uruchom skrót **Norundria Skins**"],
        ["„Program nie odpowiada” albo strona się nie otwiera", "program jest wyłączony. Uruchom skrót **Norundria Skins** i odśwież stronę"],
        ["„Ten link nie prowadzi do obrazka”", "skopiował się adres strony zamiast obrazka. Kliknij sam obrazek prawym przyciskiem myszy i wybierz **Kopiuj adres obrazu**"],
        ["Klucz nie działa albo wygasł", "poproś administratora o nowy klucz i wpisz go w [Narzędziach](#/tools): **Zmień klucz**"],
        ["Ostrzeżenie, że klucz pozwala na więcej, niż trzeba", "program działa, ale poproś administratora o nowy klucz tylko do repozytorium skinów i wpisz go w [Narzędziach](#/tools): **Zmień klucz**"],
        ["Wysłany skin ma błąd", "skina nie da się usunąć. Popraw go w edytorze i zapisz jako nowy, a pomyłkę schowaj przyciskiem **Ukryj w galerii**"],
        ["Skiny są pod złym nickiem", "zostaną w tej grupie: dodanych skinów nie da się zmienić"],
        ["NPC postawiony z klonu znika", "użyj **Naprawy klonów** w [Narzędziach](#/tools) i postaw NPC jeszcze raz"],
        ["Skin moba w grze wygląda na „rozsypany”", "sprawdź, czy NPC ma ten sam model moba co znaczek pod skinem w galerii. Skin bez znaczka dodaj jeszcze raz z modelem moba wybranym z listy **Model**"],
        ["Nie widać powiadomień", "Windows wycisza je np. w grze na pełnym ekranie. Link i tak jest w schowku"],
      ] },
      { note: "Nie wiesz, co dalej? Zrób zrzut komunikatu i pokaż go administratorowi. Nigdy nie pokazuj nikomu swojego klucza." },
    ],
  },
];

/** Działy, które widać: te z polem only tylko wtedy, gdy ta część programu jest włączona. */
export const visibleGroups = (status = {}) => GUIDE.filter((group) => !group.only || status[group.only]);

const INLINE = /\*\*(.+?)\*\*|\[\[(.+?)\]\]|`([^`]+)`|\[([^\]]+)\]\((#[^)]*)\)/g;

/** Dzieli tekst na kawałki: text, strong, key, code i link (z href). */
export function inlineParts(text) {
  const parts = [];
  let last = 0;
  for (const match of text.matchAll(INLINE)) {
    if (match.index > last) parts.push({ type: "text", text: text.slice(last, match.index) });
    const [, strong, key, code, label, href] = match;
    if (strong !== undefined) parts.push({ type: "strong", text: strong });
    else if (key !== undefined) parts.push({ type: "key", text: key });
    else if (code !== undefined) parts.push({ type: "code", text: code });
    else parts.push({ type: "link", text: label, href });
    last = match.index + match[0].length;
  }
  if (last < text.length) parts.push({ type: "text", text: text.slice(last) });
  return parts;
}

/** Wszystkie napisy z bloków (do sprawdzania i do testów). */
export function blockTexts(block) {
  if (typeof block === "string") return [block];
  if (block.steps) return block.steps;
  if (block.list) return block.list;
  if (block.pairs) return block.pairs.flat();
  return [block.note];
}
