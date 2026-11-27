const BASE = import.meta.env.VITE_API_BASE || "";

export class ApiError extends Error {
  constructor(message, status, body) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.body = body;
  }
}

async function request(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (options.body && !(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }
  let response;
  try {
    response = await fetch(`${BASE}${path}`, { ...options, headers });
  } catch (error) {
    throw new ApiError(
      "Stelly cannot reach the back end. Is the backend running?",
      0,
      { cause: String(error) },
    );
  }
  let payload = null;
  const text = await response.text();
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = { detail: text };
    }
  }
  if (!response.ok) {
    const detail =
      payload?.detail ||
      payload?.error ||
      `Request failed with HTTP ${response.status}`;
    throw new ApiError(String(detail), response.status, payload);
  }
  return payload;
}

export const api = {
  get: (path) => request(path),
  post: (path, body) => request(path, { method: "POST", body: JSON.stringify(body) }),
  put: (path, body) => request(path, { method: "PUT", body: JSON.stringify(body) }),
  patch: (path, body) => request(path, { method: "PATCH", body: JSON.stringify(body) }),
  del: (path) => request(path, { method: "DELETE" }),
};

export function interact(payload) {
  return api.post("/api/interact", payload);
}

export function confirmAction(pendingId, answer, language) {
  return api.post("/api/confirm", {
    pending_id: pendingId,
    answer,
    language,
  });
}

export async function blobToDataUrl(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(reader.error || new Error("Could not read audio"));
    reader.readAsDataURL(blob);
  });
}

export async function fetchAsDataUrl(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`Could not load sample (${response.status})`);
  const blob = await response.blob();
  return blobToDataUrl(blob);
}
