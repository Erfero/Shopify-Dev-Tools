import { getToken, redirectToLogin } from "@/lib/auth";
import { API_BASE } from "@/lib/config";

/** Statuses sent by the host while the server is starting (not by our own code). */
const STARTING_STATUSES = [502, 503, 504];

/** A cold start takes about one minute on Render's free plan. */
const WAKE_TIMEOUT_MS = 120_000;
const RETRY_DELAY_MS = 3_000;

const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/** Wake the server up. Never throws: the next request will report the problem if there is one. */
export function wakeServer(): void {
  fetch(`${API_BASE}/health`).catch(() => undefined);
}

/**
 * Fetch that waits for the server to wake up instead of failing on the first attempt.
 * Only for requests that are safe to send twice (login, refresh, reads).
 */
export async function fetchWhenAwake(url: string, options: RequestInit = {}): Promise<Response> {
  const deadline = Date.now() + WAKE_TIMEOUT_MS;
  for (;;) {
    const canRetry = Date.now() + RETRY_DELAY_MS < deadline;
    try {
      const resp = await fetch(url, options);
      if (!STARTING_STATUSES.includes(resp.status) || !canRetry) return resp;
    } catch (err) {
      const aborted = err instanceof Error && err.name === "AbortError";
      if (aborted || !canRetry) throw err;
    }
    await wait(RETRY_DELAY_MS);
  }
}

/** POST JSON to an auth endpoint and return its body, or throw an Error with a readable message. */
export async function postAuth<T>(path: string, body: unknown): Promise<T> {
  let resp: Response;
  try {
    resp = await fetchWhenAwake(`${API_BASE}/api/auth/${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new Error("Impossible de contacter le serveur. Vérifiez votre connexion internet, puis réessayez.");
  }
  const data = await resp.json().catch(() => null);
  if (!resp.ok || !data) {
    const detail = typeof data?.detail === "string" ? data.detail : null;
    throw new Error(detail ?? "Le serveur ne répond pas correctement. Réessayez dans quelques secondes.");
  }
  return data as T;
}

/**
 * Authenticated fetch wrapper.
 *
 * - Automatically injects the Bearer token.
 * - On 401: sends the user to the login page (and back here afterwards), and throws.
 */
export async function apiFetch(url: string, options: RequestInit = {}): Promise<Response> {
  const token = getToken();
  const headers = new Headers(options.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const resp = await fetch(url, { ...options, headers });
  if (resp.status === 401) {
    redirectToLogin();
    throw new Error("Session expirée. Redirection vers la connexion…");
  }
  return resp;
}
