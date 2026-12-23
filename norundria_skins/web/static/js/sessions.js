// Zakładka „Sesje”: sesje znalezione w logach gry. Lista służy tylko do wybrania jednej z nich,
// bo raport powstaje zawsze dla jednej (session-report.js).
import { get } from "./api.js";
import { openSessionSettings } from "./session-settings.js";
import { STATES, dayLabel, hours, lasted, namesLabel } from "./session-text.js";
import { afterClick, h, plural } from "./ui.js";

const POLL_MS = 400;
const MORE = 20;
const listed = { limit: 10, everything: false }; // po powrocie z raportu lista wygląda tak samo

/** Pierwsze czytanie logów trwa kilka sekund. Pokazuje postęp i zwraca odpowiedź albo null, gdy strona zniknęła. */
export async function whenRead(root, load) {
  let bar = null;
  let label = null;
  for (;;) {
    const answer = await load();
    if (!root.isConnected) return null;
    if (!answer.reading) return answer;
    if (!bar) {
      bar = h("progress", { class: "bar", "aria-label": "Czytanie logów gry" });
      label = h("p", { class: "muted" });
      root.replaceChildren(h("h1", {}, "Sesje"), h("div", { class: "panel reading" }, label, bar));
    }
    const { done, total } = answer.reading;
    bar.max = total || 1;
    bar.value = done;
    label.textContent = `Czytam logi gry: ${done} z ${total}. Potem będą się już tylko dopisywać nowe linie.`;
    await new Promise((resolve) => setTimeout(resolve, POLL_MS));
    if (!root.isConnected) return null;
  }
}

const sessionsPath = () => `/api/sessions?everything=${listed.everything}&limit=${listed.limit}`;

function sessionRow(row, next) {
  return h("li", {}, h("a", { class: row.hidden ? "panel session hidden-session" : "panel session", href: `#/sessions/${row.id}` },
    h("div", { class: "what" },
      h("div", { class: "when" },
        h("strong", {}, dayLabel(row.start)),
        h("span", { class: "muted" }, [hours(row.start, row.end), lasted(row.start, row.end)].filter(Boolean).join(" · ")),
        row.live && h("span", { class: "badge live" }, "trwa"),
        row.state !== "new" && h("span", { class: `badge ${row.state}` }, STATES[row.state]),
        !row.mine && h("span", { class: "badge" }, "jako gracz"),
        row.hidden && h("span", { class: "badge" }, "ukryta")),
      row.title && h("div", { class: "title" }, row.title),
      h("div", { class: "muted small" }, namesLabel(row.players) || "Nikt nie odezwał się jako postać")),
    h("span", { class: next ? "button primary" : "button" }, row.state === "new" ? "Zrób raport" : "Otwórz raport")));
}

function nothing(data) {
  if (!data.found) {
    return h("div", { class: "panel" },
      h("p", {}, "Na tym komputerze nie ma jeszcze logów z rozmowami postaci."),
      h("p", { class: "muted" }, "Program czyta logi, które gra sama zapisuje: ze zwykłego launchera (.minecraft), CurseForge, "
        + "Modrinth i Prism Launchera. Sesja pojawi się tutaj zaraz po tym, jak ktoś odezwie się na czacie jako postać."));
  }
  return h("div", { class: "panel" },
    h("p", {}, "Nie ma tu jeszcze żadnej sesji, którą prowadzisz."),
    h("p", { class: "muted" }, `Twój nick w logach: ${data.accounts.join(", ") || "nieznany"}. Prowadzisz też z innego konta? `
      + "Dopisz je w ustawieniach. Zaznacz pole wyżej, żeby zobaczyć wszystkie sesje."));
}

export async function sessionsView(root) {
  const first = await whenRead(root, () => get(sessionsPath()));
  if (!first) return null;
  let data = first;
  let settings = await get("/api/sessions/settings");
  let asked = 0;

  const problem = h("p", { class: "error", hidden: true });
  const output = h("div", {});
  const hint = h("p", { class: "muted" });
  const everything = h("input", { type: "checkbox", checked: listed.everything, onchange: () => {
    listed.everything = everything.checked;
    refresh();
  } });

  async function refresh() {
    const current = ++asked;
    try {
      const fresh = await get(sessionsPath());
      await afterClick();
      if (current !== asked || fresh.reading) return;
      data = fresh;
      problem.hidden = true;
    } catch (error) {
      problem.textContent = error.message;
      problem.hidden = false;
    }
    show();
  }

  const settingsWindow = (options = {}) => openSessionSettings({
    ...options, accounts: data.accounts, onChange: (fresh) => { settings = fresh; refresh(); },
  });

  function show() {
    hint.replaceChildren("Program czyta logi gry i sam układa z nich raport: uczestników, NPC, nagrody i zapis rozmowy. ",
      ...(settings.ai ? ["Opis akcji napisze AI."] : ["Opis akcji może napisać AI: ",
        h("button", { type: "button", class: "link inline", onclick: () => settingsWindow({ only: "ai" }) }, "włącz pisanie z AI"),
        " (wystarczy darmowy klucz Google)."]));
    // Najnowsza sesja bez raportu to najpewniej ta, po którą ktoś tu przyszedł.
    const next = data.sessions.find((row) => row.state === "new" && row.mine && !row.hidden)?.id;
    const older = data.total - data.sessions.length;
    output.replaceChildren(
      data.sessions.length ? h("ul", { class: "sessions" }, data.sessions.map((row) => sessionRow(row, row.id === next)))
        : nothing(data),
      older > 0 ? h("button", { type: "button", class: "older", onclick: () => { listed.limit += MORE; refresh(); } },
        `Pokaż starsze (${plural(older, "sesja", "sesje", "sesji")})`) : "",
      ...(data.lost.length ? [h("h2", {}, "Raporty z sesji, których logów już nie ma"),
        h("ul", { class: "sessions" }, data.lost.map((row) => sessionRow(row, false)))] : []));
  }

  root.replaceChildren(
    h("div", { class: "sessions-head" },
      h("h1", {}, "Sesje"),
      h("button", { type: "button", onclick: () => settingsWindow() }, "Ustawienia")),
    hint,
    h("label", { class: "check" }, everything, "Pokaż też sesje, których nie prowadzę, i ukryte"),
    problem, output);
  show();

  window.addEventListener("focus", refresh); // np. powrót z gry: sesja jest już dłuższa
  return () => window.removeEventListener("focus", refresh);
}
