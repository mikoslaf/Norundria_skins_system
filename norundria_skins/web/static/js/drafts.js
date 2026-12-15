// Szkice edytora. Każda zmiana trafia w dwa miejsca: na dysk (program zapisuje plik w data\szkice)
// i do przeglądarki (IndexedDB, na wypadek gdyby program był zamknięty). Praca przetrwa więc
// zamknięcie karty, zamknięcie programu i nagłe wyłączenie komputera. Przy otwieraniu wygrywa nowsza kopia.
import { get, postBytes, postJson } from "./api.js";
import { fromBase64 } from "./paint.js";

const DATABASE = "norundria";
const STORE = "szkice";
const LEGACY = "norundria:szkic:"; // tak zapisywała szkice poprzednia wersja (localStorage, bez HD 1024)
const KEEPALIVE_LIMIT = 60000; // przeglądarka wysyła przy zamykaniu karty najwyżej 64 KB

// ---------------------------------------------------------------- przeglądarka (IndexedDB)

let opened = null;
function database() {
  opened ??= new Promise((resolve, reject) => {
    const request = indexedDB.open(DATABASE, 1);
    request.onupgradeneeded = () => request.result.createObjectStore(STORE, { keyPath: "id" });
    request.onsuccess = () => {
      const db = request.result;
      db.onversionchange = () => { db.close(); opened = null; };
      resolve(db);
    };
    request.onerror = () => reject(request.error);
  }).catch((error) => {
    opened = null;
    throw error;
  });
  return opened;
}

async function inBrowser(mode, action) {
  const db = await database();
  return new Promise((resolve, reject) => {
    // „strict”: przeglądarka potwierdza zapis dopiero, gdy jest na dysku (ważne przy braku prądu)
    const transaction = db.transaction(STORE, mode, { durability: mode === "readwrite" ? "strict" : "default" });
    const request = action(transaction.objectStore(STORE));
    transaction.oncomplete = () => resolve(request.result);
    transaction.onerror = () => reject(transaction.error);
    transaction.onabort = () => reject(transaction.error || new Error("Przerwany zapis w przeglądarce."));
  });
}

const browser = {
  get: (id) => inBrowser("readonly", (store) => store.get(id)),
  all: () => inBrowser("readonly", (store) => store.getAll()),
  // Tak jak na dysku: nowszej kopii (np. z drugiej karty) nie zastąpi starsza.
  put: (record) => inBrowser("readwrite", (store) => {
    const current = store.get(record.id);
    current.onsuccess = () => { if (!(current.result?.at > record.at)) store.put(record); };
    return current;
  }),
  remove: (id) => inBrowser("readwrite", (store) => store.delete(id)),
};

// ---------------------------------------------------------------- dysk (przez program)

const disk = {
  async get(id) {
    try {
      const draft = await get(`/api/drafts/${id}`);
      return { ...draft, data: fromBase64(draft.data) };
    } catch (error) {
      if (error.status === 404) return null;
      throw error;
    }
  },
  list: async () => (await get("/api/drafts")).drafts,
  put({ id, data, ...meta }, keepalive = false) {
    const query = new URLSearchParams(Object.entries(meta).map(([key, value]) => [key, String(value)]));
    return postBytes(`/api/drafts/${id}?${query}`, data, { keepalive: keepalive && data.length <= KEEPALIVE_LIMIT });
  },
  remove: (id) => postJson(`/api/drafts/${id}/delete`),
};

// ---------------------------------------------------------------- stara wersja (localStorage)

function legacy(id) {
  try {
    const saved = JSON.parse(localStorage.getItem(LEGACY + id));
    if (!saved?.data) return null;
    const { width, height, model, name = "", folder = "" } = saved;
    return { id, width, height, model, name, folder, at: Date.parse(saved.at) || 0, data: fromBase64(saved.data) };
  } catch {
    return null;
  }
}

function legacyIds() {
  try {
    return Array.from({ length: localStorage.length }, (_, index) => localStorage.key(index))
      .filter((key) => key?.startsWith(LEGACY)).map((key) => key.slice(LEGACY.length));
  } catch {
    return [];
  }
}

function forgetLegacy(id) {
  try {
    localStorage.removeItem(LEGACY + id);
  } catch { /* brak dostępu do localStorage: nie ma też czego usuwać */ }
}

// ---------------------------------------------------------------- dostęp dla stron

const complete = (draft) => Boolean(draft?.data) && draft.width > 0 && draft.height > 0
  && draft.data.length === draft.width * draft.height * 4;

/** Najnowsza z pełnych kopii albo null (przy równym czasie pierwsza z listy). */
export const newest = (drafts) => drafts.filter(complete).reduce((best, draft) => (!best || draft.at > best.at ? draft : best), null);

/** Szkic do przywrócenia: {id, width, height, model, name, folder, at, data, where} albo null. */
export async function loadDraft(id) {
  const [onDisk, local] = await Promise.all([disk.get(id).catch(() => null), browser.get(id).catch(() => null)]);
  return newest([
    onDisk && { ...onDisk, where: "disk" },
    local && { ...local, where: "browser" },
    { ...legacy(id), where: "browser" },
  ]);
}

/** Zapisuje kopię na dysku i w przeglądarce. Zwraca, gdzie się udało: {disk, browser}. */
export async function saveDraft(record, keepalive = false) {
  const [onDisk, local] = await Promise.allSettled([disk.put(record, keepalive), browser.put(record)]);
  if (onDisk.status === "fulfilled" || local.status === "fulfilled") forgetLegacy(record.id);
  return { disk: onDisk.status === "fulfilled", browser: local.status === "fulfilled" };
}

/** Usuwa szkic z obu miejsc. Zwraca, gdzie się udało: {disk, browser}. */
export async function removeDraft(id) {
  forgetLegacy(id);
  const [onDisk, local] = await Promise.allSettled([disk.remove(id), browser.remove(id)]);
  return { disk: onDisk.status === "fulfilled", browser: local.status === "fulfilled" };
}

const programAlive = () => get("/api/ping").then(() => true, () => false);

/** Wszystkie niezapisane szkice (bez pikseli), najnowszy pierwszy. */
export async function listDrafts() {
  const [onDisk, local] = await Promise.all([disk.list().catch(() => []), browser.all().catch(() => [])]);
  const found = new Map();
  for (const { data, ...draft } of [...onDisk, ...local, ...legacyIds().map(legacy).filter(Boolean)]) {
    if (!(found.get(draft.id)?.at >= draft.at)) found.set(draft.id, draft);
  }
  return [...found.values()].sort((a, b) => b.at - a.at);
}

/** Autozapis: najpóźniej chwilę po zmianie (także w trakcie długiej pracy), nigdy dwa zapisy naraz.
 *  snapshot(at) daje rekord do zapisu (at: czas ostatniej zmiany) albo null, gdy obraz jest taki
 *  jak oryginał (szkic zbędny). report({disk, browser, removed, at}) mówi, co się udało.
 *  Gdy program nie działa, szkic czeka w przeglądarce, a po powrocie programu sam trafia na dysk. */
export class DraftSaver {
  /** changedAt: czas przywróconego szkicu; kolejne zmiany dostaną późniejszy, nawet gdy zegar się cofnie.
   *  retry: co ile ms ponawiać nieudany zapis i sprawdzać, czy program znów działa. */
  constructor({ id, snapshot, report = () => {}, delay = 500, retry = 5000, changedAt = 0,
    storage = { save: saveDraft, remove: removeDraft, alive: programAlive } }) {
    Object.assign(this, { id, snapshot, report, delay, retry, changedAt, storage });
    this.timer = null;
    this.busy = null;
    this.dirty = false;
    this.waiting = null; // czekanie na program, gdy ostatni zapis nie trafił na dysk
    this.closed = false;
  }

  /** Czy są zmiany, których jeszcze nigdzie nie zapisano. */
  get pending() {
    return this.dirty || this.busy !== null;
  }

  /** Po każdej zmianie. at podaje się tylko dla przywróconego szkicu, żeby zachował swój czas. */
  touch(at) {
    this.dirty = true;
    this.changedAt = at ?? Math.max(Date.now(), this.changedAt + 1);
    if (!this.timer && !this.busy) this.timer = setTimeout(() => this.flush(), this.delay);
  }

  /** Zapisuje od razu (np. przy zamykaniu karty). Zwraca obietnicę końca bieżącego zapisu. */
  flush({ keepalive = false } = {}) {
    clearTimeout(this.timer);
    this.timer = null;
    if (this.busy || !this.dirty) return this.busy || Promise.resolve();
    this.dirty = false;
    this.stopWaiting();
    const record = this.snapshot(this.changedAt);
    let failed = false;
    const done = record ? this.storage.save(record, keepalive)
      : this.storage.remove(this.id).then((outcome) => ({ ...outcome, removed: true }));
    this.busy = done
      .catch(() => ({}))
      .then((outcome) => {
        failed = !outcome.disk && !outcome.browser;
        if (failed) this.dirty = true; // nic się nie zapisało: spróbujemy jeszcze raz
        else if (!outcome.disk) this.waitForProgram(); // jest tylko w przeglądarce
        this.report({ ...outcome, at: record?.at ?? Date.now() });
      })
      .finally(() => {
        this.busy = null;
        if (this.dirty) this.timer = setTimeout(() => this.flush(), failed ? this.retry : this.delay);
      });
    return this.busy;
  }

  /** Co chwilę sprawdza, czy program znów działa, i wtedy powtarza zapis, żeby szkic był też na dysku. */
  waitForProgram() {
    if (this.waiting || this.closed) return;
    const token = {};
    const check = async () => {
      const alive = await this.storage.alive().catch(() => false);
      if (this.waiting !== token) return; // w międzyczasie był zapis, porzucenie albo koniec pracy
      if (!alive) {
        token.timer = setTimeout(check, this.retry);
        return;
      }
      this.waiting = null;
      this.dirty = true;
      this.flush();
    };
    this.waiting = token;
    token.timer = setTimeout(check, this.retry);
  }

  stopWaiting() {
    clearTimeout(this.waiting?.timer);
    this.waiting = null;
  }

  /** Porzuca szkic (np. po zapisaniu skina w repo). Czeka na trwający zapis, żeby go potem nie wskrzesił. */
  async discard() {
    const forget = () => {
      clearTimeout(this.timer);
      this.timer = null;
      this.dirty = false;
      this.stopWaiting();
    };
    forget();
    await this.busy;
    forget(); // trwający zapis mógł zaplanować ponowienie albo czekanie na program
    await this.storage.remove(this.id).catch(() => {});
  }

  /** Koniec pracy edytora: bez czekania na program, żeby nie wskrzesić szkicu porzuconego w galerii.
   *  Szkic z przeglądarki trafi na dysk przy następnym otwarciu edytora. Zapis, który nie udał się
   *  nigdzie, dalej się ponawia, bo tej pracy nie ma jeszcze w żadnej kopii. */
  close() {
    this.closed = true;
    this.stopWaiting();
  }
}
