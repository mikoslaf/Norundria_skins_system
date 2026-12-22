// Treść zakładki „Poradnik”: krótko i bez technikaliów, dla osoby, która pierwszy raz widzi program.
// Pełny opis jest w PORADNIK.md. Bez DOM, więc da się to sprawdzić w Node (tests/js/guide.test.mjs).
//
// Znaczniki w tekście: **pogrubienie**, [[Ctrl+V]] klawisz, `:g` polecenie, [Narzędzia](#/tools) link w programie.
// Bloki: napis (akapit), { steps } (kroki po kolei), { list }, { pairs: [[co, opis]] }, { note } (wskazówka).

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
