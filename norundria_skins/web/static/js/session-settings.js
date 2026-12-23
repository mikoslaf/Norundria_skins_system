// Okienko ustawień zakładki „Sesje”: klucz AI, powiadomienia, styl opisu, webhook Discorda i inne nicki.
// Klucz i adres webhooka idą tylko do programu na tym komputerze. Serwer sprawdza je i nigdy nie odsyła.
import { get, postJson } from "./api.js";
import { h, toast } from "./ui.js";

const external = (href, text) => h("a", { href, target: "_blank", rel: "noopener noreferrer" }, text);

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
 * Otwiera okienko. only: "ai" pokazuje tylko włączanie pisania z AI i po zapisaniu klucza zamyka się samo,
 * a wtedy woła onSaved(ustawienia). onChange(ustawienia) po każdej zmianie.
 */
export async function openSessionSettings({ only = "", accounts = [], onChange = () => {}, onSaved = () => {} } = {}) {
  let settings;
  try {
    settings = await get("/api/sessions/settings");
  } catch (error) {
    toast(error.message, true);
    return;
  }

  const state = h("span", { class: "small", role: "status" }); // dymek na dole strony byłby pod okienkiem
  const typed = new Map(); // nazwa ustawienia → pole tekstowe

  function tell(text, isError = false) {
    state.textContent = text;
    state.className = isError ? "small error" : "small ok";
  }

  async function change(changes, message = "Zapisane ✓") {
    tell("");
    settings = await postJson("/api/sessions/settings", changes);
    onChange(settings);
    tell(message);
  }

  const attempt = (action) => action().catch((error) => tell(error.message, true));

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

  function aiSection() {
    const privacy = h("p", { class: "muted small" },
      "Do Google trafia zapis tylko tej sesji, z której robisz opis: z imionami postaci zamiast nicków i bez rozmów "
      + "poza fabułą. Według regulaminu Google teksty osób z Unii Europejskiej nie służą do ulepszania jego produktów. "
      + "Klucz jest dla osób, które mają co najmniej 18 lat.");
    if (settings.ai) {
      return h("section", {}, h("h3", {}, "Pisanie z AI"),
        h("p", {}, h("span", { class: "ok" }, "Włączone ✓ "), h("button", { type: "button", class: "link", onclick: () =>
          attempt(() => change({ key: "" }, "Klucz usunięty")).then(show) }, "Usuń klucz")),
        check("auto", "Po każdej sesji sam napisz szkic", "Bez pytania wyśle zapis skończonej sesji do Google i powiadomi, "
          + "gdy szkic będzie gotowy. Na Discorda nic nie trafia samo."),
        field("style", "Jak ma pisać? (nieobowiązkowe)", "Te uwagi AI dostaje przy każdej sesji.",
          h("textarea", { rows: 2, maxLength: 1000, placeholder: "np. krótkimi zdaniami, bez ozdobników" })),
        privacy);
    }
    return h("section", {}, only ? "" : h("h3", {}, "Pisanie z AI"),
      h("p", {}, "Opis akcji może napisać Gemini, czyli AI od Google. Potrzebny jest darmowy klucz:"),
      h("ol", {},
        h("li", {}, "Wejdź na ", external("https://aistudio.google.com/apikey", "aistudio.google.com/apikey"),
          " i zaloguj się na konto Google."),
        h("li", {}, "Kliknij ", h("strong", {}, "Create API key"), " (Utwórz klucz API) i skopiuj klucz."),
        h("li", {}, "Wklej go tutaj:")),
      secretForm({ label: "Klucz AI", placeholder: "AIza…", save: async (key) => {
        await change({ key }, "Pisanie z AI włączone ✓");
        if (only) {
          dialog.close();
          toast("Pisanie z AI jest włączone");
          onSaved(settings);
        } else {
          show();
        }
      } }),
      h("p", { class: "muted small" }, "Klucz zostaje na tym komputerze, zaszyfrowany. Bez klucza też się da: przycisk "
        + "„Kopiuj polecenie” przygotuje tekst do wklejenia w dowolnym czacie z AI."),
      privacy);
  }

  const noticeSection = () => h("section", {}, h("h3", {}, "Powiadomienia"),
    check("notify", "Powiadom, gdy sesja się skończy", "Kliknięcie w powiadomienie otwiera gotowy szkic raportu. Działa, gdy "
      + "program jest włączony w tle."));

  function discordSection() {
    if (settings.webhook) {
      return h("section", {}, h("h3", {}, "Wysyłanie na Discorda"),
        h("p", {}, h("span", { class: "ok" }, `Włączone ✓ „${settings.webhook_name}” `), h("button", { type: "button", class: "link",
          onclick: () => attempt(() => change({ webhook: "" }, "Webhook usunięty")).then(show) }, "Usuń webhook")),
        h("p", { class: "muted small" }, "Przy raporcie jest przycisk „Wyślij na Discorda”. Samo nic się nie wysyła."));
    }
    return h("section", {}, h("h3", {}, "Wysyłanie na Discorda (nieobowiązkowe)"),
      h("p", {}, "Raport zawsze możesz skopiować i wkleić na kanale. Jeśli kanał ma webhook, program wyśle raport "
        + "jednym kliknięciem."),
      h("details", {}, h("summary", {}, "Skąd wziąć webhook?"),
        h("p", { class: "small" }, "Na Discordzie, z uprawnieniem do zarządzania webhookami: ", h("strong", {}, "Edytuj kanał"), " → ",
          h("strong", {}, "Integracje"), " → ", h("strong", {}, "Webhooki"), ", utwórz nowy i skopiuj jego adres URL. "
          + "Kto zna ten adres, może pisać na kanale, więc nikomu go nie podawaj.")),
      secretForm({ label: "Adres webhooka", placeholder: "https://discord.com/api/webhooks/…", save: async (webhook) => {
        await change({ webhook }, "Webhook działa ✓");
        show();
      } }));
  }

  const nickSection = () => h("section", {}, h("h3", {}, "Nicki narratora"),
    field("nicks", "Inne konta, z których prowadzisz sesje", accounts.length
      ? `Z logów program zna: ${accounts.join(", ")}. Kolejne nicki oddziel przecinkiem.` : "Kolejne nicki oddziel przecinkiem.",
    h("input", { maxLength: 400, autocomplete: "off" })));

  const body = h("div", { class: "sections" });
  const show = () => body.replaceChildren(
    ...(only ? [aiSection()] : [aiSection(), noticeSection(), discordSection(), nickSection()]));
  const title = only ? "Włącz pisanie z AI" : "Ustawienia sesji";
  const dialog = h("dialog", { class: "panel session-settings", "aria-label": title },
    h("div", { class: "row between" }, h("h2", {}, title), state,
      h("button", { type: "button", class: "link close", "aria-label": "Zamknij", onclick: () => dialog.close() }, "×")),
    body);
  dialog.addEventListener("close", () => {
    saveTyped();
    dialog.remove();
  });
  show();
  document.body.append(dialog);
  dialog.showModal();
}
