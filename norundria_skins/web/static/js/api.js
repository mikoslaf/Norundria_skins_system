// Rozmowa z serwerem programu (ten sam komputer).

/** Serwer odmówił, bo brakuje klucza albo nicku (403 z polem „locked”): app.js pokazuje ekran powitalny. */
export const LOCKED_EVENT = "norundria-locked";

export class ApiError extends Error {
  constructor(message, status, data) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

async function request(path, options) {
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new ApiError("Program nie odpowiada. Czy jest uruchomiony (ikonka przy zegarze albo czarne okno)?", 0, {});
  }
  const data = await response.json().catch(() => ({}));
  if (response.status === 403 && data.locked) window.dispatchEvent(new CustomEvent(LOCKED_EVENT, { detail: data.locked }));
  if (!response.ok) throw new ApiError(data.error || `Błąd ${response.status}`, response.status, data);
  return data;
}

const CLIENT = { "X-Requested-With": "norundria" };

export const get = (path) => request(path);

/** keepalive: zapytanie przeżyje zamknięcie karty (tylko do 64 KB). */
export const postJson = (path, body = {}, { keepalive = false } = {}) => request(path, {
  method: "POST", headers: { ...CLIENT, "Content-Type": "application/json" }, body: JSON.stringify(body), keepalive,
});

export const postForm = (path, form) => request(path, { method: "POST", headers: CLIENT, body: form });

/** Surowe bajty (np. piksele szkicu). keepalive: zapytanie przeżyje zamknięcie karty (tylko do 64 KB). */
export const postBytes = (path, bytes, { keepalive = false } = {}) => request(path, {
  method: "POST", headers: { ...CLIENT, "Content-Type": "application/octet-stream" }, body: bytes, keepalive,
});

/** Wysyła; gdy serwer zgłosi nietypowe wymiary, pyta i ponawia z allow_unusual. */
export async function sendWithConfirm(send) {
  try {
    return await send(false);
  } catch (error) {
    if (error.status === 409 && error.data.unusual && window.confirm(`${error.message} Wysłać mimo to?`)) return send(true);
    throw error;
  }
}
