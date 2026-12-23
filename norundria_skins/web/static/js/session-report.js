// Raport z jednej sesji (#/sessions/<id>). Po lewej szkic złożony z logów: wszystko można w nim poprawić, a zmiany
// zapisują się same. Po prawej rozmowa, z której szkic powstał, i podgląd raportu. Opis akcji pisze AI albo
// narrator. Raport wychodzi stąd dopiero po kliknięciu „Kopiuj raport” albo „Wyślij na Discorda”.
import { get, postJson } from "./api.js";
import { conversation } from "./session-log.js";
import { openSessionSettings } from "./session-settings.js";
import {
  STATES, authorLabel, dayLabel, hours, lasted, lengthLabel, namesLabel, nearest, previewParts, talkLabel, withRow,
} from "./session-text.js";
import { whenRead } from "./sessions.js";
import { afterClick, copyText, formatDate, h, toast } from "./ui.js";

const SAVE_MS = 600;
const RETRY_MS = 5000;
const JOB_MS = 1000;
const SIDES = { player: "Uczestnicy", npc: "Zaangażowane NPC" };
const GROWS = globalThis.CSS?.supports?.("field-sizing", "content"); // przeglądarka sama dopasuje wysokość pola

function grow(field) {
  if (GROWS || field.tagName !== "TEXTAREA") return;
  field.style.height = "auto";
  field.style.height = `${field.scrollHeight + 2}px`;
}

export async function reportView(root, id) {
  let view = await whenRead(root, () => get(`/api/sessions/${id}`));
  if (!view) return null;
  let [settings, { job }] = await Promise.all([get("/api/sessions/settings"), get("/api/sessions/job")]);
  let closed = false; // strona już zniknęła: spóźnione odpowiedzi niczego nie zmieniają

  const path = (step = "") => `/api/sessions/${view.id}${step}`;
  const run = (action) => action().catch((error) => { if (!closed) toast(error.message, true); });

  // ------------------------------------------------------------ pola, które zapisują się same

  const fields = {
    title: h("input", { maxLength: 200, autocomplete: "off", placeholder: "np. Napad na bramę" }),
    rewards: h("textarea", { class: "grow", rows: 2, maxLength: 10000, placeholder: "Każda nagroda w osobnym wierszu" }),
    summary: h("textarea", { class: "grow summary", rows: 9, maxLength: 20000, "aria-label": "Opis akcji" }),
    notes: h("textarea", { class: "grow", rows: 1, maxLength: 2000,
      placeholder: "np. krócej, podkreśl rozmowę z kapitanem" }),
  };
  const saveState = h("span", { class: "muted small save-state" });
  const dirty = new Set(); // co zmieniło się od ostatniego zapisu: nazwy pól albo "suggested"
  let timer = null;
  let queue = Promise.resolve();

  const stored = (name) => (name === "rewards" ? view.rewards.join("\n") : view[name]);
  const typed = (names) => Object.fromEntries(names.map((name) => [name, fields[name]?.value ?? view[name]]));

  function tell(text, isError = false) {
    saveState.textContent = text;
    saveState.className = isError ? "error small save-state" : "muted small save-state";
  }

  async function save() {
    clearTimeout(timer);
    if (!dirty.size) return;
    const names = [...dirty];
    dirty.clear();
    tell("Zapisuję…");
    let fresh;
    try {
      fresh = await postJson(path(), typed(names));
    } catch (error) {
      names.forEach((name) => dirty.add(name));
      tell(`Nie zapisano: ${error.message}`, true);
      if (!closed && (!error.status || error.status >= 500)) timer = setTimeout(autosave, RETRY_MS);
      throw error;
    }
    await afterClick();
    tell("Zapisane");
    show(fresh);
  }

  /** Zapytania idą po kolei, a każde dopiero po zapisaniu tego, co zostało wpisane w pola. */
  function act(step) {
    const result = queue.then(async () => {
      await save();
      const answer = await step();
      await afterClick(); // po odpowiedzi strona się przerysuje
      return answer;
    });
    queue = result.catch(() => {});
    return result;
  }

  const autosave = () => act(() => {}).catch(() => {}); // błąd widać obok przycisków

  function changed(name) {
    dirty.add(name);
    if (fields[name]) grow(fields[name]);
    clearTimeout(timer);
    timer = setTimeout(autosave, SAVE_MS);
  }

  for (const [name, field] of Object.entries(fields)) {
    field.addEventListener("input", () => changed(name));
    field.addEventListener("blur", () => autosave().then(fill)); // np. znikają puste wiersze między nagrodami
  }

  function put(name, value) {
    fields[name].value = value;
    changed(name);
  }

  /** Wartości z programu do pól. Pola, w którym ktoś właśnie pisze, nie rusza: dostanie je po wyjściu z niego. */
  function fill() {
    for (const [name, field] of Object.entries(fields)) {
      if (dirty.has(name) || (document.activeElement === field && !field.disabled)) continue;
      if (field.value !== stored(name)) field.value = stored(name);
      grow(field);
    }
  }

  // ------------------------------------------------------------ osoby

  const people = { player: h("div", { class: "people" }), npc: h("div", { class: "people" }) };
  const others = h("div", { class: "others" });
  let editing = null; // { side, person }; bez person: dopisywanie nowej
  let peopleShown = "";

  const changePerson = (changes) => run(async () => {
    const fresh = await act(() => postJson(path("/person"), changes));
    editing = null;
    show(fresh);
    showPeople(true);
  });

  const addPerson = (name, side) => run(async () => {
    const fresh = await act(() => postJson(path("/person/add"), { name, side }));
    editing = null;
    show(fresh);
    showPeople(true);
  });

  function edit(target) {
    editing = target;
    showPeople(true);
    const input = target && people[target.side].querySelector("form input");
    input?.focus();
    input?.select();
  }

  function editor({ side, person }) {
    const input = h("input", { value: person?.name ?? "", maxLength: 100, autocomplete: "off", placeholder: "Imię postaci",
      "aria-label": "Imię postaci" });
    const renamed = () => (input.value.trim() !== person.name ? { name: input.value } : {});
    const other = side === "player" ? "npc" : "player";
    const facts = person && [
      person.nick && `Gracz: ${person.nick}.`,
      person.lines > 0 && `Odezwania i akcje: ${person.lines}.`,
      person.masked && "Postać w masce: jeśli wiesz, kto to był, wpisz imię.",
      side === "player" && !person.masked && !person.key.startsWith("+")
        ? "Nowe imię program zapamięta też dla innych sesji." : "Nowe imię dotyczy tylko tej sesji.",
    ].filter(Boolean).join(" ");
    return h("form", { class: "person-editor", onsubmit: (event) => {
      event.preventDefault();
      if (person) changePerson({ key: person.key, ...renamed() });
      else addPerson(input.value, side);
    }, onkeydown: (event) => { if (event.key === "Escape") edit(null); } },
    h("div", { class: "row" }, input, h("button", { type: "submit", class: "primary" }, person ? "Zapisz" : "Dodaj"),
      h("button", { type: "button", onclick: () => edit(null) }, "Anuluj")),
    person && h("div", { class: "row" },
      h("button", { type: "button", onclick: () => changePerson({ key: person.key, side: other, ...renamed() }) },
        other === "npc" ? "Przenieś do NPC" : "Przenieś do uczestników"),
      h("button", { type: "button", onclick: () => changePerson({ key: person.key, hidden: true }) }, "Usuń z raportu")),
    facts && h("p", { class: "muted small" }, facts));
  }

  function chip(person, side) {
    if (view.lost) return h("span", { class: "person" }, h("span", { class: "name" }, person.name));
    const open = editing?.person?.key === person.key;
    return h("span", { class: `person${person.masked ? " masked" : ""}${open ? " open" : ""}` },
      h("button", { type: "button", class: "name", title: person.masked ? "Postać w masce. Kliknij, żeby wpisać, kto to był"
        : "Kliknij, żeby zmienić imię albo przenieść", onclick: () => edit(open ? null : { side, person }) }, person.name),
      h("button", { type: "button", class: "remove", title: "Usuń z raportu", "aria-label": `Usuń z raportu: ${person.name}`,
        onclick: () => changePerson({ key: person.key, hidden: true }) }, "×"));
  }

  /** Rysuje osoby tylko wtedy, gdy się zmieniły: autozapis nie może zamknąć komuś otwartej edycji. */
  function showPeople(force = false) {
    const now = JSON.stringify([view.players, view.npcs, view.removed, view.unknown, view.lost]);
    if (!force && (editing || now === peopleShown)) return;
    peopleShown = now;
    for (const [side, listed] of [["player", view.players], ["npc", view.npcs]]) {
      people[side].replaceChildren(
        h("div", { class: "chips" }, listed.map((person) => chip(person, side)),
          view.lost ? !listed.length && h("span", { class: "muted" }, "brak")
            : h("button", { type: "button", class: "add", onclick: () => edit({ side }) }, "+ Dodaj")),
        editing?.side === side ? editor(editing) : "");
    }
    others.replaceChildren(
      view.removed.length ? h("p", { class: "muted small" }, "Usunięte z raportu: ", view.removed.map((person, index) => [
        index ? ", " : "", `${person.name} `, h("button", { type: "button", class: "link inline", onclick: () =>
          changePerson({ key: person.key, hidden: false }) }, "przywróć")])) : "",
      view.unknown.length ? h("p", { class: "muted small" }, view.unknown.length > 1
        ? "Punkty dostali też gracze, których postaci nie ma w rozmowie: " : "Punkty dostał też gracz, którego postaci nie ma w rozmowie: ",
      `${view.unknown.map(({ nick }) => nick).join(", ")}. Może to ktoś w masce? Dodaj do uczestników: `,
      view.unknown.map(({ nick, name }, index) => [index ? ", " : "", h("button", { type: "button", class: "link inline",
        title: `Gracz: ${nick}`, onclick: () => addPerson(name, "player") }, name)])) : "");
  }

  // ------------------------------------------------------------ nagrody i tytuł

  const titleIdeas = h("div", { class: "ideas" });
  const rewardsReset = h("button", { type: "button", class: "link", onclick: () => run(async () => {
    dirty.delete("rewards");
    show(await act(() => postJson(path(), { automatic_rewards: true })));
  }) }, "Przywróć automatyczne");
  const rewardsNote = h("p", { class: "muted small", hidden: true }, "W logu cudzej sesji nie widać przyznanych punktów ani "
    + "przedmiotów innych graczy.");
  const suggestions = h("div", { class: "suggestions" });

  const dropSuggestion = (row) => {
    view = { ...view, suggested: view.suggested.filter((other) => other !== row) };
    changed("suggested");
    showIdeas();
  };

  function showIdeas() {
    titleIdeas.replaceChildren(
      view.title_told ? h("p", { class: "muted small" }, "Tytuł podany w grze.") : "",
      ...view.title_ideas.map(({ from, title }) => h("p", { class: "small" },
        `${from === "game" ? "Tytuł podany w grze" : "AI proponuje tytuł"}: „${title}” `,
        h("button", { type: "button", class: "link inline", onclick: () => put("title", title) }, "użyj"))));
    rewardsReset.hidden = !view.rewards_edited;
    rewardsNote.hidden = view.mine || view.lost;
    suggestions.replaceChildren(...(view.suggested.length ? [
      h("p", { class: "small" }, "AI znalazło w rozmowie jeszcze to. Sprawdź, czy się zgadza:"),
      h("ul", {}, view.suggested.map((row) => h("li", {}, h("span", {}, row),
        h("button", { type: "button", onclick: () => { put("rewards", withRow(fields.rewards.value, row)); dropSuggestion(row); } },
          "Dodaj"),
        h("button", { type: "button", class: "link", onclick: () => dropSuggestion(row) }, "Pomiń"))))] : []));
  }

  // ------------------------------------------------------------ opis akcji

  const writeButton = h("button", { type: "button", onclick: write });
  const promptButton = h("button", { type: "button", onclick: copyPrompt,
    title: "Tekst do wklejenia w dowolnym czacie z AI, np. gdy nie masz klucza" }, "Kopiuj polecenie");
  const authorText = h("span", {});
  const modelButton = h("button", { type: "button", class: "link inline", onclick: () => aiWindow() }, "Zmień model");
  const author = h("span", { class: "muted small" }, authorText, " ", modelButton);
  const restoreButton = h("button", { type: "button", class: "link", onclick: () => run(async () => {
    show(await act(() => postJson(path("/restore"))));
    toast("Zamienione na poprzedni opis");
  }) }, "Przywróć poprzedni opis");
  const writeState = h("p", { class: "small", role: "status", hidden: true });
  const pasted = h("textarea", { rows: 3, maxLength: 50000, "aria-label": "Odpowiedź AI", placeholder: "Wklej tutaj odpowiedź AI",
    onpaste: () => setTimeout(insertAnswer) });
  const pasteBox = h("div", { class: "paste-box", hidden: true },
    h("p", { class: "small" }, "Polecenie jest w schowku. Wklej je np. w Gemini albo ChatGPT, skopiuj odpowiedź i wklej ją tutaj:"),
    pasted,
    h("div", { class: "row" }, h("button", { type: "button", onclick: insertAnswer }, "Wstaw do raportu"),
      h("button", { type: "button", class: "link", onclick: () => { pasteBox.hidden = true; } }, "Zamknij")));
  let watcher = null;
  let prompt = "";

  const working = () => job?.session === view.id && job.state === "working";

  function showWriting() {
    const busy = working();
    const failed = job?.session === view.id && job.state === "failed";
    writeButton.disabled = busy;
    writeButton.className = view.summary || busy ? "" : "primary";
    writeButton.textContent = busy ? `AI pisze opis… ${job.seconds} s` : view.summary ? "Napisz jeszcze raz" : "Napisz opis z AI";
    promptButton.disabled = busy;
    author.hidden = !settings.ai;
    authorText.textContent = authorLabel({ writing: busy && job.author, author: view.summary && view.author,
      next: settings.models.find(({ id: model }) => model === settings.model)?.name });
    modelButton.hidden = busy;
    restoreButton.hidden = busy || !view.can_restore;
    fields.summary.disabled = busy;
    fields.summary.placeholder = busy ? "AI czyta zapis sesji. W tym czasie możesz poprawiać resztę raportu."
      : "Kliknij „Napisz opis z AI” albo napisz opis samodzielnie";
    writeState.hidden = !failed && !view.fresh_lines;
    writeState.className = failed ? "error small" : "small warn";
    writeState.textContent = failed ? job.error
      : `Sesja trwała dalej: od napisania opisu doszło linii rozmowy: ${view.fresh_lines}. „Napisz jeszcze raz” je uwzględni.`;
  }

  const aiWindow = (onSaved) => openSessionSettings({ only: "ai", onSaved, onChange: (fresh) => {
    settings = fresh;
    if (!closed) showWriting();
  } });

  function write() {
    if (!settings.ai) {
      aiWindow(() => { if (!closed) write(); });
      return;
    }
    run(async () => {
      job = (await act(() => postJson(path("/write")))).job;
      watch();
    });
  }

  function watch() {
    clearTimeout(watcher);
    if (closed) return;
    showWriting();
    if (!working()) return;
    watcher = setTimeout(async () => {
      try {
        job = (await get("/api/sessions/job")).job;
      } catch {
        // program chwilowo nie odpowiada: pytamy dalej
      }
      if (!closed && job?.session === view.id && job.state === "done") {
        await run(async () => {
          show(await act(() => get(path())));
          toast("Opis gotowy. Przeczytaj go i popraw, co trzeba.");
        });
      }
      watch();
    }, JOB_MS);
  }

  function copyPrompt() {
    run(async () => {
      prompt = (await act(() => get(path("/prompt")))).text;
      if (!(await copyText(prompt))) throw new Error("Przeglądarka nie pozwoliła skopiować polecenia. Kliknij jeszcze raz.");
      pasteBox.hidden = false;
      pasted.value = "";
      pasted.focus();
      toast("Polecenie skopiowane. Wklej je w czacie z AI.");
    });
  }

  function insertAnswer() {
    const text = pasted.value.trim();
    if (prompt && text.startsWith(prompt.slice(0, 60))) {
      pasted.value = "";
      toast("To jest polecenie, a nie odpowiedź. Wklej je najpierw w czacie z AI.", true);
      return;
    }
    run(async () => {
      const fresh = await act(() => postJson(path("/answer"), { text }));
      pasted.value = "";
      pasteBox.hidden = true;
      show(fresh);
      toast("Opis wstawiony do raportu");
    });
  }

  // ------------------------------------------------------------ rozmowa i podgląd

  const log = conversation({
    onStart: (at) => cut(at, "after", "Wcześniejsze linie są teraz osobną sesją."),
    onEnd: (at) => cut(at, "before", "Dalsze linie są teraz osobną sesją."),
    onSplit: (at) => cut(at, "before", "To, co było po przerwie, jest teraz osobną sesją."),
  });
  const preview = h("div", { class: "preview", tabIndex: 0, role: "region", "aria-label": "Podgląd raportu" });
  const logHint = h("p", { class: "muted small" }, "Coś tu nie należy do sesji? Kliknij linię, od której sesja naprawdę się "
    + "zaczyna albo na której się kończy, i odetnij resztę.");
  const tabs = h("div", { class: "segmented", role: "group", "aria-label": "Co pokazać obok raportu" });
  let tab = view.lost ? "preview" : "talk";

  function showTab() {
    tabs.replaceChildren(...[["talk", "Rozmowa"], ["preview", "Podgląd raportu"]].map(([name, label]) =>
      h("button", { type: "button", class: tab === name ? "active" : "", "aria-pressed": String(tab === name),
        onclick: () => { tab = name; showTab(); } }, label)));
    tabs.hidden = view.lost;
    log.element.hidden = logHint.hidden = tab !== "talk";
    preview.hidden = tab !== "preview";
  }

  function showPreview() {
    preview.replaceChildren(...view.parts.flatMap((part, index) => [
      view.parts.length > 1 ? h("p", { class: "muted small" }, `Wiadomość ${index + 1} z ${view.parts.length}`) : "",
      h("div", { class: "message" }, previewParts(part).map(({ text, strong }) => (strong ? h("strong", {}, text) : text)))]));
  }

  // ------------------------------------------------------------ granice sesji

  function moveTo(target, message) {
    toast(message, false, 6);
    if (closed) return undefined;
    if (target !== view.id) {
      location.replace(`#/sessions/${target}`);
      return undefined;
    }
    joining = false;
    return get(path()).then(show);
  }

  const cut = (at, keep, message) => run(async () => {
    const { id: kept } = await act(() => postJson(path("/cut"), { at, keep }));
    await moveTo(kept, `${message} Z powrotem dołączysz je przyciskiem „Połącz z inną sesją”.`);
  });

  const join = (other) => run(async () => {
    const { id: whole } = await act(() => postJson(path("/join"), { other }));
    await moveTo(whole, "Sesje połączone w jedną");
  });

  let joining = false;
  const joinButton = h("button", { type: "button", onclick: () => { joining = !joining; showNeighbours(); } }, "Połącz z inną sesją");
  const neighbours = h("section", { class: "panel neighbours", hidden: true });
  const hideButton = h("button", { type: "button", onclick: () => run(async () => {
    const { hidden } = await act(() => postJson(path("/hide"), { hidden: !view.hidden }));
    if (!hidden) return show({ hidden });
    toast("Sesja ukryta. Znajdziesz ją na liście po zaznaczeniu „Pokaż też…”.", false, 5);
    if (!closed) location.hash = "#/sessions";
    return undefined;
  }) });

  function showNeighbours() {
    joinButton.hidden = !view.neighbours.length;
    joinButton.className = joining ? "active" : "";
    neighbours.hidden = !joining || !view.neighbours.length;
    if (neighbours.hidden) return;
    const row = (item) => h("li", {},
      h("div", {}, h("strong", {}, `${item.before ? "Wcześniej" : "Później"}: ${dayLabel(item.start)}, ${hours(item.start, item.end)}`),
        h("div", { class: "muted small" }, [talkLabel(item.lines), namesLabel(item.players)].filter(Boolean).join(" · "))),
      h("button", { type: "button", onclick: () => join(item.id) }, "Połącz"));
    neighbours.replaceChildren(
      h("p", {}, "Sesja rozbiła się na dwie, bo była przerwa albo graliście dalej innego dnia? Połącz je w jeden raport:"),
      h("ul", {}, nearest(view.neighbours, view.start, view.end).map(row)));
  }

  // ------------------------------------------------------------ gotowy raport

  const buttons = h("div", { class: "row" });
  const doneState = h("span", { class: "small" });
  const size = h("span", { class: "muted small" });
  const copied = new Set(); // które części tego samego tekstu są już skopiowane
  let copiedText = "";
  let sending = false;
  let finishShown = "";

  const copy = (index) => run(async () => {
    await act(() => {});
    if (index >= view.parts.length) return; // raport właśnie się skrócił i tej części już nie ma
    if (!(await copyText(view.parts[index]))) {
      tab = "preview";
      showTab();
      throw new Error("Przeglądarka nie pozwoliła skopiować raportu. Zaznacz tekst w podglądzie i naciśnij Ctrl+C.");
    }
    copied.add(index);
    const whole = copied.size >= view.parts.length;
    toast(whole ? "Raport skopiowany. Wklej go na Discordzie." : `Część ${index + 1} skopiowana. Wklej ją i wróć po następną.`);
    if (whole) show(await act(() => postJson(path("/copied"))));
    else showFinish();
  });

  const send = () => run(async () => {
    if (view.done?.how === "discord" && !window.confirm("Ten raport jest już na Discordzie. Wysłać go jeszcze raz?")) return;
    sending = true;
    showFinish();
    try {
      show(await act(() => postJson(path("/send"))));
      toast("Raport jest na Discordzie");
    } finally {
      sending = false;
      showFinish();
    }
  });

  function showFinish() {
    const text = view.parts.join("\n");
    if (text !== copiedText) copied.clear();
    copiedText = text;
    size.textContent = lengthLabel(view.length, view.parts.length);
    const { done } = view;
    const what = done?.how === "discord" ? ["Wysłany na Discorda", "wysłania"] : ["Skopiowany", "skopiowania"];
    doneState.className = done?.changed ? "small warn" : "small ok";
    doneState.textContent = !done ? "" : done.changed ? `Raport zmienił się od ${what[1]}` : `${what[0]} ✓ ${formatDate(done.at)}`;

    const many = view.parts.length;
    const ready = Boolean(view.summary);
    const next = view.parts.findIndex((_, index) => !copied.has(index));
    const now = JSON.stringify([many, ready, next, [...copied], settings.webhook, sending]);
    if (now === finishShown) return; // te same przyciski: kliknięty nie traci zaznaczenia
    finishShown = now;
    buttons.replaceChildren(
      settings.webhook ? h("button", { type: "button", class: ready ? "primary" : "", disabled: !ready || sending, onclick: send,
        title: ready ? `Wyśle raport przez webhook „${settings.webhook_name}”` : "Najpierw dodaj opis akcji" },
      sending ? "Wysyłam…" : "Wyślij na Discorda") : "",
      ...view.parts.map((_, index) => h("button", { type: "button", onclick: () => copy(index),
        class: ready && !settings.webhook && index === Math.max(next, 0) ? "primary" : "" },
      many > 1 ? `${copied.has(index) ? "✓ " : ""}Kopiuj część ${index + 1} z ${many}` : "Kopiuj raport")));
  }

  // ------------------------------------------------------------ całość

  const when = h("div", { class: "when" });
  const notice = h("div", { class: "alert info", hidden: true });

  function showHead() {
    when.replaceChildren(
      h("h1", {}, dayLabel(view.start)),
      h("span", { class: "muted" }, [hours(view.start, view.end), lasted(view.start, view.end)].filter(Boolean).join(" · ")),
      ...(view.live ? [h("span", { class: "badge live" }, "trwa")] : []),
      h("span", { class: `badge ${view.state}` }, STATES[view.state]));
    hideButton.hidden = view.lost;
    hideButton.textContent = view.hidden ? "Przywróć na listę" : "To nie sesja";
    hideButton.title = view.hidden ? "" : "Ukrywa tę rozmowę na liście. Zawsze możesz ją przywrócić";
    notice.hidden = !view.lost && !view.live;
    notice.textContent = view.lost
      ? "Logów tej sesji nie ma już na tym komputerze. Raport został: możesz poprawić tytuł i opis albo go skopiować."
      : "Ta sesja jeszcze trwa. Nowe linie dojdą same, a raport najlepiej dokończyć po sesji.";
  }

  function show(changes) {
    if (closed) return;
    view = { ...view, ...changes, ...(dirty.has("suggested") ? { suggested: view.suggested } : {}) };
    showHead();
    fill();
    showPeople();
    showIdeas();
    showWriting();
    showPreview();
    showFinish();
    if (changes.story) log.show(view.story, !view.lost);
    if (changes.neighbours) showNeighbours();
  }

  const label = (text, ...rest) => h("div", { class: "label-row" }, h("span", {}, text), ...rest);
  const fromLogs = [
    h("div", { class: "block" }, label(SIDES.player), people.player),
    h("div", { class: "block" }, label(SIDES.npc), people.npc, others),
    h("div", { class: "block" }, label("Nagrody i straty", rewardsReset), fields.rewards, rewardsNote, suggestions),
  ];
  fields.rewards.setAttribute("aria-label", "Nagrody i straty");
  fields.rewards.readOnly = view.lost;
  if (view.lost) fields.rewards.placeholder = "brak";

  root.replaceChildren(h("div", { class: "report" },
    h("div", { class: "report-head" },
      h("a", { class: "back", href: "#/sessions" }, "← Wszystkie sesje"),
      h("div", { class: "row between" }, when, h("div", { class: "row" }, joinButton, hideButton)),
      notice, neighbours),
    h("div", { class: "report-form" },
      h("section", { class: "panel" },
        h("div", { class: "block" }, h("label", {}, label("Tytuł"), fields.title), titleIdeas),
        fromLogs,
        h("div", { class: "block" }, label("Opis akcji", restoreButton),
          !view.lost && [
            h("div", { class: "row write" }, writeButton, promptButton, author),
            pasteBox,
            h("label", { class: "notes" }, h("span", { class: "muted small" }, "Uwagi dla AI (nieobowiązkowe)"), fields.notes),
            writeState],
          fields.summary)),
      h("div", { class: "panel finish" }, buttons, h("div", { class: "facts" }, doneState, size, saveState))),
    h("section", { class: "panel report-side" }, tabs, logHint, log.element, preview)));

  showTab();
  show(view);
  if (job?.state === "failed" && view.summary) job = null; // stary błąd: opis już jest
  watch();

  // Powrót do karty, np. z gry: rozmowa mogła się wydłużyć, a program mógł w tym czasie sam zacząć pisać szkic.
  const comeBack = () => act(() => Promise.all([get(path()), get("/api/sessions/job")])).then(([fresh, now]) => {
    if (now.job?.session === view.id && now.job.state === "working") job = now.job;
    show(fresh);
    watch();
  }).catch(() => {}); // kłopot z zapisem widać obok przycisków
  const lastSave = () => {
    if (!dirty.size) return;
    postJson(path(), typed([...dirty]), { keepalive: true }).catch(() => {});
    dirty.clear();
  };
  window.addEventListener("focus", comeBack);
  window.addEventListener("pagehide", lastSave);
  return () => {
    lastSave();
    closed = true;
    clearTimeout(timer);
    clearTimeout(watcher);
    window.removeEventListener("focus", comeBack);
    window.removeEventListener("pagehide", lastSave);
  };
}
