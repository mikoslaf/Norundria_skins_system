// Ekran powitalny: bez klucza dostępu i nicku galeria się nie otworzy. Ten sam formularz służy w Narzędziach
// do zmiany klucza. Klucz idzie tylko do programu na tym komputerze; serwer nigdy go nie odsyła.
import { postJson } from "./api.js";
import { h, toast } from "./ui.js";

export const NICK_INFO = "Nick zapisuje się przy każdym dodanym skinie i jest widoczny publicznie. "
  + "W galerii skiny są pogrupowane po nickach. Wpisujesz go raz, więc sprawdź, czy jest dobrze napisany.";

const TITLES = {
  missing: "Witaj w Norundria Skins",
  foreign: "Wpisz swój klucz",
  rejected: "Potrzebny nowy klucz",
  nick: "Jeszcze tylko nick",
};

/**
 * Formularz konta. token: czy pytać o klucz; nick: czy pokazać pole nicku (inaczej wysyła obecny).
 * Po zapisie wywołuje onSaved(wynik). Pola z kluczem czyści zaraz po wysłaniu.
 */
export function accountForm({ token = true, nick = true, currentNick = "", shortcuts = false, submit, onSaved }) {
  const tokenInput = h("input", {
    class: "secret", name: "token", autocomplete: "off", autocapitalize: "off",
    placeholder: "github_pat_…", required: true, "aria-label": "Klucz dostępu",
  });
  tokenInput.spellcheck = false; // h() pomija wartości false
  const showButton = h("button", { type: "button", onclick: () => {
    const hidden = tokenInput.classList.toggle("secret");
    showButton.textContent = hidden ? "Pokaż" : "Ukryj";
  } }, "Pokaż");
  const nickInput = h("input", { name: "nick", maxLength: 40, required: true, value: currentNick, autocomplete: "nickname",
    placeholder: "np. ten z Minecrafta" });
  const shortcutBox = h("input", { type: "checkbox", checked: true });
  const problem = h("p", { class: "error", role: "alert" });
  const button = h("button", { type: "submit", class: "primary" }, submit);

  async function save(event) {
    event.preventDefault();
    problem.textContent = "";
    button.disabled = true;
    button.textContent = token ? "Sprawdzam klucz…" : "Zapisuję…";
    try {
      const result = await postJson("/api/account", {
        token: token ? tokenInput.value : "", nick: nick ? nickInput.value : currentNick,
        shortcuts: shortcuts && shortcutBox.checked,
      });
      tokenInput.value = "";
      result.warnings.forEach((warning) => toast(warning, true, 8));
      await onSaved(result);
    } catch (error) {
      problem.textContent = error.message;
      (error.data?.field === "nick" && nick ? nickInput : token ? tokenInput : nickInput).focus();
    } finally {
      button.disabled = false;
      button.textContent = submit;
    }
  }

  const form = h("form", { class: "account", onsubmit: save },
    token && h("label", { class: "field" },
      h("span", {}, "Klucz dostępu od administratora"),
      h("div", { class: "row" }, tokenInput, showButton)),
    nick && h("label", { class: "field" },
      h("span", {}, "Twój nick"), nickInput,
      h("small", { class: "muted" }, NICK_INFO)),
    shortcuts && h("label", { class: "check" }, shortcutBox,
      " Utwórz na pulpicie skróty „Norundria Skins” (galeria) i „Norundria konsola”"),
    problem,
    h("div", { class: "actions" }, button));
  form.focusFirst = () => (token ? tokenInput : nickInput).focus();
  return form;
}

/** Cały ekran zamiast galerii, dopóki nie ma działającego klucza i nicku. */
export function setupView(root, status, refreshStatus) {
  const reason = status.locked;
  const form = accountForm({
    token: reason !== "nick", nick: !status.nick, currentNick: status.nick || "",
    shortcuts: Boolean(status.offer_shortcuts),
    submit: "Zapisz i otwórz galerię",
    onSaved: async (result) => {
      if (result.locked) throw new Error("Program nadal nie działa. Spróbuj jeszcze raz albo zapytaj administratora.");
      toast(`Gotowe! Twój nick: ${result.nick}`);
      await refreshStatus(); // zdejmuje ekran powitalny i pokazuje galerię
    },
  });
  root.replaceChildren(
    h("section", { class: "setup panel" },
      h("img", { class: "logo", src: "/static/logo.png", alt: "Logo Norundrii", width: 128, height: 128 }),
      h("h1", {}, TITLES[reason] || TITLES.missing),
      h("p", { class: "lead" }, status.message || ""),
      reason === "missing" && h("p", { class: "muted" },
        "Klucz dostajesz od administratora serwera (np. na Discordzie). Pozwala dodawać skiny do wspólnego repozytorium."),
      status.nick && h("p", { class: "muted" }, `Twój nick: ${status.nick}`),
      form,
      h("p", { class: "muted small" }, status.storage || "")));
  form.focusFirst();
}
