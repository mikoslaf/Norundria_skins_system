// Okienko ustawień zakładki „Sesje”: klucze i model AI, powiadomienia, styl opisu, webhook Discorda i inne nicki.
// Klucze i adres webhooka idą tylko do programu na tym komputerze. Serwer sprawdza je i nigdy nie odsyła.
import { get, postJson } from "./api.js";
import { modelLabel } from "./session-text.js";
import { h, toast } from "./ui.js";

const external = (href, text) => h("a", { href, target: "_blank", rel: "noopener noreferrer" }, text);

// Firmy, których modele piszą opisy. Same modele z cenami zna serwer (norundria_skins/sessions/ai.py).
const FIRMS = {
  google: {
    name: "Google",
    title: "Gemini od Google (za darmo)",
    models: "Gemini (za darmo)",
    placeholder: "AIza… albo AQ.…",
    steps: () => [
      ["Wejdź na ", external("https://aistudio.google.com/apikey", "aistudio.google.com/apikey"), " i zaloguj się na konto Google."],
      ["Kliknij ", h("strong", {}, "Create API key"), " (Utwórz klucz API) i skopiuj klucz."],
    ],
    choice: "Gdy ten model jest przeciążony albo skończy mu się darmowy limit na dziś, program sam spróbuje innego "
      + "darmowego modelu Google.",
    auto: "",
    privacy: "Według regulaminu Google teksty osób z Unii Europejskiej nie służą do ulepszania jego produktów. Klucz jest "
      + "dla osób, które mają co najmniej 18 lat.",
  },
  anthropic: {
    name: "Anthropic",
    title: "Claude od Anthropic (płatny)",
    models: "Claude (płatne)",
    placeholder: "sk-ant-…",
    intro: "Jeden opis kosztuje od ok. 0,01 $ do 0,20 $, zależnie od modelu i długości sesji. Darmowego limitu nie ma: "
      + "konto trzeba doładować, najmniej za 5 $.",
    steps: () => [
      ["Załóż konto na ", external("https://platform.claude.com/spending/billing", "platform.claude.com/spending/billing"),
        " i doładuj je przyciskiem ", h("strong", {}, "Buy credits"), "."],
      ["Na ", external("https://platform.claude.com/keys/api-keys", "platform.claude.com/keys/api-keys"), " kliknij ",
        h("strong", {}, "Create key"), " i od razu skopiuj klucz, bo strona pokaże go tylko raz."],
    ],
    choice: "Każdy opis płacisz ze swojego konta w Anthropic. Podana kwota to szacunek: im dłuższa sesja, tym więcej.",
    auto: "Każdy taki szkic kosztuje. ",
    privacy: "Według zasad Anthropic teksty wysłane z kluczem API nie służą do uczenia modeli i znikają w ciągu 30 dni, "
      + "a dłużej zostają tylko te, które naruszają zasady.",
  },
};

/** Pole na sekret z przyciskiem „Sprawdź i zapisz”. Po zapisaniu wołający rysuje sekcję od nowa. */
function secretForm({ label, placeholder, save }) {
  const input = h("input", {
    class: "secret", autocomplete: "off", autocapitalize: "off", placeholder, required: true, "aria-label": label,
  });
  input.spellcheck = false; // h() pomija wartości false
  const problem = h("p", { class: "error", role: "alert" });
  const button = h("button", { type: "submit", class: "primary" }, "Sprawdź i zapisz");
  return h("form", { onsubmit: async (event) => {
    event.preventDefault();
    problem.textContent = "";
    button.disabled = true;
    button.textContent = "Sprawdzam…";
    try {
      await save(input.value);
    } catch (error) {
      problem.textContent = error.message;
      input.focus();
    } finally {
      button.disabled = false;
      button.textContent = "Sprawdź i zapisz";
    }
  } }, h("div", { class: "row" }, input, button), problem);
}

/**
 * Otwiera okienko. only: "ai" pokazuje tylko pisanie z AI. Jeśli nie było jeszcze żadnego klucza, po zapisaniu pierwszego
 * okienko zamyka się samo i woła onSaved(). onChange(ustawienia) po każdej zmianie.
 */
export async function openSessionSettings({ only = "", accounts = [], onChange = () => {}, onSaved = () => {} } = {}) {
  let settings;
  try {
    settings = await get("/api/sessions/settings");
  } catch (error) {
    toast(error.message, true);
    return;
  }

  const turningOn = Boolean(only) && !settings.ai;
  const state = h("span", { class: "small", role: "status" }); // dymek na dole strony byłby pod okienkiem
  const typed = new Map(); // nazwa ustawienia → pole tekstowe
  let queue = Promise.resolve();

  function tell(text, isError = false) {
    state.textContent = text;
    state.className = isError ? "small error" : "small ok";
  }

  /** Zmiany idą po kolei: szybkie przeglądanie modeli strzałkami kończy się na tym, który widać. */
  function change(changes, message = "Zapisane ✓") {
    const result = queue.then(async () => {
      tell("");
      settings = await postJson("/api/sessions/settings", changes);
      onChange(settings);
      tell(message);
    });
    queue = result.catch(() => {});
    return result;
  }

  const attempt = (action) => action().catch((error) => tell(error.message, true));

  /** Część okienka, która rysuje się od nowa sama, bez ruszania pól w pozostałych. */
  function section(draw) {
    const box = h("section", {});
    const redraw = () => box.replaceChildren(...[draw(redraw)].flat(Infinity).filter(Boolean));
    redraw();
    return box;
  }

  function check(name, label, note) {
    const box = h("input", { type: "checkbox", checked: settings[name], onchange: async () => {
      await attempt(() => change({ [name]: box.checked }));
      box.checked = settings[name]; // po błędzie wraca to, co jest naprawdę
    } });
    return h("div", {}, h("label", { class: "check" }, box, label), h("p", { class: "muted small under" }, note));
  }

  /** Pole zapisuje się po wyjściu z niego. Reszta okienka zostaje na miejscu: ktoś może już pisać w następnym. */
  function field(name, label, note, control) {
    control.value = settings[name];
    typed.set(name, control);
    control.addEventListener("change", () => attempt(async () => {
      await change({ [name]: control.value });
      if (document.activeElement !== control) control.value = settings[name];
    }));
    return h("label", { class: "field" }, h("span", {}, label), control, h("small", { class: "muted" }, note));
  }

  /** Okienko zamknięte klawiszem Esc w trakcie pisania: wpisany tekst też się zapisuje. */
  function saveTyped() {
    const changes = Object.fromEntries([...typed].filter(([name, control]) => control.value.trim() !== settings[name])
      .map(([name, control]) => [name, control.value]));
    if (Object.keys(changes).length) change(changes).catch((error) => toast(error.message, true));
  }

  // ------------------------------------------------------------ pisanie z AI

  const privacy = (firm) => `Do ${FIRMS[firm].name} trafia zapis tylko tej sesji, z której robisz opis: z imionami postaci `
    + `zamiast nicków i bez rozmów poza fabułą. ${FIRMS[firm].privacy}`;

  /** Skąd wziąć klucz i pole na niego. */
  function keySteps(firm, redraw) {
    const { name, intro, steps, placeholder } = FIRMS[firm];
    return [
      intro && h("p", {}, intro),
      h("ol", {}, steps().map((step) => h("li", {}, step)), h("li", {}, "Wklej go tutaj:")),
      secretForm({ label: `Klucz ${name}`, placeholder, save: async (key) => {
        await change({ keys: { [firm]: key } }, "Klucz działa ✓");
        if (turningOn) {
          dialog.close();
          toast("Pisanie z AI jest włączone");
          onSaved();
        } else {
          redraw();
        }
      } }),
      h("p", { class: "muted small" }, privacy(firm)),
    ];
  }

  /** Jeszcze bez klucza: do wyboru obie firmy, a na początku otwarta darmowa. */
  const turnOn = (redraw) => [
    !only && h("h3", {}, "Pisanie z AI"),
    h("p", {}, "Opis akcji może napisać AI. Potrzebny jest do tego klucz jednej z dwóch firm:"),
    Object.keys(FIRMS).map((firm, index) => h("details", { class: "firm", name: "firm", open: !index },
      h("summary", {}, FIRMS[firm].title), h("div", {}, keySteps(firm, redraw)))),
    h("p", { class: "muted small" }, "Klucz zostaje na tym komputerze, zaszyfrowany. Bez klucza też się da: przycisk "
      + "„Kopiuj polecenie” przygotuje tekst do wklejenia w dowolnym czacie z AI."),
  ];

  function modelField() {
    const select = h("select", { onchange: () => attempt(() => change({ model: select.value })).then(describe) });
    for (const firm of Object.keys(FIRMS)) {
      const ready = settings.keys.includes(firm);
      select.append(h("optgroup", { label: ready ? FIRMS[firm].models : `${FIRMS[firm].models}: najpierw dodaj klucz`,
        disabled: !ready }, settings.models.filter(({ provider }) => provider === firm)
        .map((model) => h("option", { value: model.id }, modelLabel(model)))));
    }
    const hint = h("small", { class: "muted" });
    const auto = check("auto", "Po każdej sesji sam napisz szkic", "");
    const rules = h("p", { class: "muted small" });

    /** Teksty zależą od firmy wybranego modelu. Zmieniają się w miejscu, bo obok ktoś może właśnie pisać. */
    function describe() {
      select.value = settings.model;
      const firm = settings.models.find(({ id }) => id === settings.model).provider;
      hint.textContent = FIRMS[firm].choice;
      auto.querySelector("p").textContent = `Bez pytania wyśle zapis skończonej sesji do ${FIRMS[firm].name} i powiadomi, `
        + `gdy szkic będzie gotowy. ${FIRMS[firm].auto}Na Discorda nic nie trafia samo.`;
      rules.textContent = privacy(firm);
    }

    describe();
    return { model: h("label", { class: "field" }, h("span", {}, "Model AI"), select, hint), auto, rules };
  }

  function turnedOn(redraw) {
    const { model, auto, rules } = modelField();
    const keyRow = (firm) => (settings.keys.includes(firm)
      ? h("p", { class: "key" }, h("span", { class: "ok" }, `Klucz ${FIRMS[firm].name} ✓`), " ",
        h("button", { type: "button", class: "link", "aria-label": `Usuń klucz ${FIRMS[firm].name}`, onclick: () =>
          attempt(() => change({ keys: { [firm]: "" } }, "Klucz usunięty")).then(redraw) }, "Usuń klucz"))
      : h("details", { class: "firm" }, h("summary", {}, `Dodaj klucz: ${FIRMS[firm].title}`),
        h("div", {}, keySteps(firm, redraw))));
    return [
      !only && h("h3", {}, "Pisanie z AI"),
      model, Object.keys(FIRMS).map(keyRow), auto,
      field("style", "Jak ma pisać? (nieobowiązkowe)", "Te uwagi AI dostaje przy każdej sesji.",
        h("textarea", { rows: 2, maxLength: 1000, placeholder: "np. krótkimi zdaniami, bez ozdobników" })),
      rules,
    ];
  }

  const aiSection = (redraw) => {
    typed.delete("style"); // pole z poprzedniego rysowania
    return settings.ai ? turnedOn(redraw) : turnOn(redraw);
  };

  // ------------------------------------------------------------ reszta ustawień

  const noticeSection = () => [h("h3", {}, "Powiadomienia"),
    check("notify", "Powiadom, gdy sesja się skończy", "Kliknięcie w powiadomienie otwiera gotowy szkic raportu. Działa, gdy "
      + "program jest włączony w tle.")];

  const discordSection = (redraw) => (settings.webhook ? [
    h("h3", {}, "Wysyłanie na Discorda"),
    h("p", {}, h("span", { class: "ok" }, `Włączone ✓ „${settings.webhook_name}” `), h("button", { type: "button", class: "link",
      onclick: () => attempt(() => change({ webhook: "" }, "Webhook usunięty")).then(redraw) }, "Usuń webhook")),
    h("p", { class: "muted small" }, "Przy raporcie jest przycisk „Wyślij na Discorda”. Samo nic się nie wysyła."),
  ] : [
    h("h3", {}, "Wysyłanie na Discorda (nieobowiązkowe)"),
    h("p", {}, "Raport zawsze możesz skopiować i wkleić na kanale. Jeśli kanał ma webhook, program wyśle raport "
      + "jednym kliknięciem."),
    h("details", {}, h("summary", {}, "Skąd wziąć webhook?"),
      h("p", { class: "small" }, "Na Discordzie, z uprawnieniem do zarządzania webhookami: ", h("strong", {}, "Edytuj kanał"), " → ",
        h("strong", {}, "Integracje"), " → ", h("strong", {}, "Webhooki"), ", utwórz nowy i skopiuj jego adres URL. "
        + "Kto zna ten adres, może pisać na kanale, więc nikomu go nie podawaj.")),
    secretForm({ label: "Adres webhooka", placeholder: "https://discord.com/api/webhooks/…", save: async (webhook) => {
      await change({ webhook }, "Webhook działa ✓");
      redraw();
    } }),
  ]);

  const nickSection = () => [h("h3", {}, "Nicki narratora"),
    field("nicks", "Inne konta, z których prowadzisz sesje", accounts.length
      ? `Z logów program zna: ${accounts.join(", ")}. Kolejne nicki oddziel przecinkiem.` : "Kolejne nicki oddziel przecinkiem.",
    h("input", { maxLength: 400, autocomplete: "off" }))];

  const title = turningOn ? "Włącz pisanie z AI" : only ? "Pisanie z AI" : "Ustawienia sesji";
  const dialog = h("dialog", { class: "panel session-settings", "aria-label": title },
    h("div", { class: "row between" }, h("h2", {}, title), state,
      h("button", { type: "button", class: "link close", "aria-label": "Zamknij", onclick: () => dialog.close() }, "×")),
    h("div", { class: "sections" },
      (only ? [aiSection] : [aiSection, noticeSection, discordSection, nickSection]).map(section)));
  dialog.addEventListener("close", () => {
    saveTyped();
    dialog.remove();
  });
  document.body.append(dialog);
  dialog.showModal();
}
