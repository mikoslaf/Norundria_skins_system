// Rozmowa z serwerem programu (ten sam komputer).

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
    throw new ApiError("Program nie odpowiada. Czy czarne okno jest nadal otwarte?", 0, {});
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new ApiError(data.error || `Błąd ${response.status}`, response.status, data);
  return data;
}

const CLIENT = { "X-Requested-With": "norundria" };

export const get = (path) => request(path);

export const postJson = (path, body = {}) =>
  request(path, { method: "POST", headers: { ...CLIENT, "Content-Type": "application/json" }, body: JSON.stringify(body) });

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
