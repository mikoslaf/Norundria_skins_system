// Aktualizacja programu w Narzędziach: wersja, sprawdzenie na GitHubie i aktualizacja jednym przyciskiem.
// Pracuje program (updates.py): pobiera paczkę z wydania, sprawdza ją, podmienia swoje pliki i uruchamia się
// ponownie. Strona czeka, aż program znów odpowie w nowej wersji, i wtedy sama się odświeża.
import { get, postJson } from "./api.js";
import { formatDate, h, toast } from "./ui.js";

const POLL_MS = 600;
const RESTART_WAIT_MS = 180000; // nowe składniki programu (uv) mogą się instalować do minuty, z zapasem
const STAGES = {
  download: (job) => (job.total ? `Pobieram nową wersję: ${size(job.done)} z ${size(job.total)}` : "Pobieram nową wersję…"),
  verify: () => "Sprawdzam pobraną paczkę…",
  install: () => "Podmieniam pliki programu…",
  restart: (job) => job.note || "Uruchamiam program ponownie…",
};
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function size(bytes) {
  return bytes >= 1048576 ? `${(bytes / 1048576).toFixed(1).replace(".", ",")} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

const day = (iso) => {
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? "" : date.toLocaleDateString("pl-PL", { dateStyle: "long" });
};

/** refreshStatus odświeża pasek u góry strony („Jest nowa wersja programu”), gdy zmieni się stan aktualizacji. */
export async function updatePanel(refreshStatus = () => {}) {
  const panel = h("div", { class: "panel" });
  const section = h("section", { class: "update", id: "aktualizacja" }, h("h2", {}, "Aktualizacja programu"), panel);
  let state;
  try {
    state = await get("/api/update");
  } catch (error) {
    panel.replaceChildren(h("p", { class: "error" }, error.message));
    return section;
  }
  let checking = false;
  let waiting = null; // { version, note, failed }: program uruchamia się ponownie, strona czeka na nową wersję
  let progress = null;
  let timer = null;
  let attached = false; // panel już był na stronie (Narzędzia mogą się jeszcze wczytywać)
  let waits = 0;
  let shown = "";

  const shownKey = () => (waiting ? `wait:${waiting.failed}` : state.job ? `${state.job.stage}` : `info:${checking}`);

  function render() {
    shown = shownKey();
    progress = null;
    const job = state.job;
    let nodes;
    if (waiting) nodes = waitingView();
    else if (job?.running) nodes = runningView(job);
    else if (job?.stage === "failed") nodes = failedView(job);
    else if (job?.stage === "installed") nodes = installedView(job);
    else nodes = infoView();
    panel.replaceChildren(...nodes.flat(Infinity).filter((node) => node !== "" && node !== null && node !== undefined && node !== false));
    schedule();
  }

  function schedule() {
    clearTimeout(timer);
    if (!waiting && state.job?.running) timer = setTimeout(poll, POLL_MS);
  }

  async function poll() {
    if (!panel.isConnected) { // inna zakładka albo przerysowane Narzędzia: nowy panel zapyta sam
      if (!attached && waits++ < 100) timer = setTimeout(poll, POLL_MS);
      return;
    }
    attached = true;
    const before = state.job;
    try {
      state = await get("/api/update");
    } catch {
      if (!panel.isConnected) return;
      if (["install", "restart"].includes(before?.stage)) return waitForRestart(before.version);
      timer = setTimeout(poll, POLL_MS * 3); // program chwilowo nie odpowiada
      return;
    }
    if (!panel.isConnected) return;
    if (state.job?.stage === "restart") return waitForRestart(state.job.version, state.job.note);
    if (!state.job?.running) refreshStatus(); // koniec bez ponownego uruchomienia: pasek u góry też się zmienia
    if (state.job?.running && shownKey() === shown) {
      updateProgress(state.job);
      schedule();
    } else {
      render();
    }
  }

  /** Stary program się zamyka, a nowy startuje: pytamy, aż odpowie nowa wersja, i odświeżamy stronę. */
  async function waitForRestart(version, note = "") {
    waiting = { version, note, failed: false };
    render();
    const deadline = Date.now() + RESTART_WAIT_MS;
    while (Date.now() < deadline) {
      await sleep(1000);
      if (!section.isConnected) return;
      let ping;
      try {
        ping = await get("/api/ping");
      } catch {
        continue; // program jest zamknięty: nowa wersja jeszcze startuje
      }
      if (ping.version === version) {
        location.reload(); // nowe pliki strony i stan nowej wersji
        return;
      }
      try { // nadal odpowiada stary program: może czeka na koniec polecenia w konsoli albo coś nie wyszło
        const current = await get("/api/update");
        if (current.job?.stage !== "restart") {
          state = current;
          waiting = null;
          render();
          return;
        }
        if (current.job.note !== waiting.note) {
          waiting.note = current.job.note;
          render();
        }
      } catch {
        // za chwilę spróbujemy znowu
      }
    }
    waiting.failed = true;
    render();
  }

  async function check(button) {
    if (button) button.disabled = true;
    checking = true;
    render();
    try {
      state = await postJson("/api/update/check");
      refreshStatus();
    } catch (error) {
      toast(error.message, true);
    } finally {
      checking = false;
      if (section.isConnected) render();
    }
  }

  async function install(event) {
    event.currentTarget.disabled = true;
    try {
      state = await postJson("/api/update/install", { version: state.update.version });
    } catch (error) {
      toast(error.message, true);
      try {
        state = await get("/api/update");
      } catch {
        // zostaje poprzedni stan
      }
    }
    render();
  }

  async function dismiss() {
    try {
      state = await postJson("/api/update/dismiss");
    } catch (error) {
      toast(error.message, true);
    }
    render();
  }

  // ------------------------------------------------------------ widoki

  function versions() {
    const update = state.update;
    return h("dl", {},
      h("dt", {}, "Twoja wersja"), h("dd", {}, state.current),
      update ? [h("dt", {}, "Nowa wersja"), h("dd", {}, update.version,
        update.published ? h("span", { class: "muted small" }, ` · wydana ${day(update.published)}`) : "")] : "");
  }

  const releaseLink = (label, button = false) => h("a", {
    href: state.update.url, target: "_blank", rel: "noopener noreferrer", class: button ? "button" : "",
  }, label);

  function infoView() {
    const update = state.update;
    const checkButton = h("button", { type: "button", onclick: (event) => check(event.currentTarget), disabled: checking },
      state.checked_at || state.error ? "Sprawdź ponownie" : "Sprawdź teraz");
    let body;
    if (checking) {
      body = h("p", { class: "muted" }, "Sprawdzam na GitHubie, czy jest nowa wersja…");
    } else if (update && state.can_install) {
      body = [
        h("p", {}, h("strong", {}, `Jest nowa wersja: ${update.version}.`), " ", releaseLink("Co nowego (GitHub)")),
        h("div", { class: "actions" },
          h("button", { type: "button", class: "primary", onclick: install }, `Zaktualizuj do wersji ${update.version}`),
          checkButton),
        h("p", { class: "muted small" }, `Program pobierze nową wersję${update.size ? ` (${size(update.size)})` : ""}, `
          + "podmieni swoje pliki i sam uruchomi się ponownie. Strona odświeży się sama. Klucz, nick, ustawienia, "
          + "historia, kopie i szkice edytora zostają bez zmian."),
      ];
    } else if (update) {
      body = [
        h("p", {}, h("strong", {}, `Jest nowa wersja: ${update.version}.`)),
        h("p", { class: "warn" }, state.blocker || "To wydanie nie ma paczki do pobrania przez program."),
        h("div", { class: "actions" }, releaseLink("Pobierz ze strony wydania", true), checkButton),
      ];
    } else if (state.error) {
      body = [h("p", { class: "warn" }, state.error), h("div", { class: "actions" }, checkButton)];
    } else if (state.checked_at) {
      body = [
        h("p", {}, state.latest ? "√ Masz najnowszą wersję." : "Na GitHubie nie ma jeszcze żadnego wydania programu.",
          h("span", { class: "muted small" }, ` Sprawdzono: ${formatDate(state.checked_at)}.`)),
        h("div", { class: "actions" }, checkButton),
      ];
    } else {
      body = [
        h("p", { class: "muted" }, state.auto ? "Jeszcze nie sprawdzono, czy jest nowa wersja."
          : "Sprawdzanie przy starcie jest wyłączone (CHECK_UPDATES=false w pliku .env)."),
        h("div", { class: "actions" }, checkButton),
      ];
    }
    return [
      state.last ? h("p", { class: "ok" }, `√ Zaktualizowano z wersji ${state.last.from} do ${state.last.to}`
        + `${state.last.at ? ` (${formatDate(state.last.at)})` : ""}.`) : "",
      versions(),
      body,
    ];
  }

  function runningView(job) {
    const bar = h("progress", { class: "bar", "aria-label": "Postęp aktualizacji" });
    const text = h("p", { class: "stage" });
    progress = { bar, text };
    updateProgress(job);
    return [
      h("p", {}, h("strong", {}, `Aktualizacja do wersji ${job.version}`)),
      bar, text,
      h("p", { class: "muted small" }, "Nie zamykaj programu, dopóki nie skończy. To potrwa kilka sekund."),
    ];
  }

  function updateProgress(job) {
    if (!progress) return;
    if (job.stage === "download" && job.total) {
      progress.bar.max = job.total;
      progress.bar.value = job.done;
    } else {
      progress.bar.removeAttribute("value"); // bez liczby: pasek „w ruchu”
    }
    progress.text.textContent = STAGES[job.stage]?.(job) || "";
  }

  function waitingView() {
    if (waiting.failed) {
      return [
        h("p", { class: "error" }, `Program nie uruchomił się ponownie w wersji ${waiting.version}.`),
        h("p", {}, "Uruchom go skrótem „Norundria Skins” na pulpicie (jeśli otwarte jest czarne okno konsoli, "
          + "zamknij je najpierw), a potem odśwież tę stronę."),
        h("div", { class: "actions" }, h("button", { type: "button", onclick: () => location.reload() }, "Odśwież stronę")),
      ];
    }
    return [
      h("p", {}, h("strong", {}, `Aktualizacja do wersji ${waiting.version}`)),
      h("progress", { class: "bar", "aria-label": "Program uruchamia się ponownie" }),
      h("p", { class: "stage" }, waiting.note || "Pliki są podmienione. Uruchamiam program ponownie…"),
      h("p", { class: "muted small" }, "Strona odświeży się sama, gdy program znów zadziała. Zwykle trwa to kilka sekund, "
        + "a gdy nowa wersja potrzebuje nowych składników, do minuty."),
    ];
  }

  function failedView(job) {
    return [
      h("p", { class: "error" }, job.error),
      job.restored ? "" : h("p", {}, "Instrukcja ręcznej aktualizacji jest w PORADNIKU, w rozdziale 14."),
      h("div", { class: "actions" },
        state.update && state.can_install
          ? h("button", { type: "button", class: "primary", onclick: install }, "Spróbuj ponownie") : "",
        state.update ? releaseLink("Pobierz ze strony wydania", true) : "",
        h("button", { type: "button", onclick: dismiss }, "Zamknij")),
    ];
  }

  function installedView(job) {
    return [
      h("p", { class: "ok" }, `√ Program jest zaktualizowany do wersji ${job.version}.`),
      h("p", {}, job.error || "Zamknij program (ikonka przy zegarze → Zakończ albo krzyżyk czarnego okna) "
        + "i uruchom go ponownie, żeby zacząć korzystać z nowej wersji."),
    ];
  }

  render();
  if (!state.job?.running && state.auto && state.stale) check(); // ostatnie sprawdzenie jest stare albo go nie było
  return section;
}
