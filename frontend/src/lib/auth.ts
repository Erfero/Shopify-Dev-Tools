import { API_BASE } from "@/lib/config";

const TOKEN_KEY = "sdt_auth_token";
const USER_KEY = "sdt_auth_user";
export const REMEMBER_KEY = "sdt_remember_pref";

export interface AuthUser {
  email: string;
  is_admin: boolean;
  display_name?: string;
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  // Always localStorage — session storage caused users to be logged out on every browser close
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string, remember = true): void {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(REMEMBER_KEY, String(remember));
}

export function getUser(): AuthUser | null {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as AuthUser;
  } catch {
    return null;
  }
}

export function setUser(user: AuthUser): void {
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearAuth(): void {
  sessionCheck = null;
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
  // Also clear sessionStorage for users who were logged in before this fix
  sessionStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem(USER_KEY);
}

/** Expiry date written inside the token, in ms (0 when it cannot be read). */
function tokenExpiry(token: string): number {
  try {
    const payload = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    return (JSON.parse(atob(payload)).exp ?? 0) * 1000;
  } catch {
    return 0;
  }
}

export function isAuthenticated(): boolean {
  const token = getToken();
  return !!token && tokenExpiry(token) > Date.now();
}

export interface AuthResponse {
  access_token: string;
  email: string;
  is_admin: boolean;
  display_name?: string;
}

/** Store the session returned by login, register, Google login or refresh. */
export function saveSession(data: AuthResponse, remember: boolean): void {
  setToken(data.access_token, remember);
  setUser({ email: data.email, is_admin: data.is_admin, display_name: data.display_name ?? "" });
}

let sessionCheck: Promise<boolean> | null = null;

/**
 * Validate the stored token with the server and replace it with a fresh one, once per page load.
 * Resolves to false only when the server refuses the session — a server that is asleep or
 * unreachable must not log the user out.
 */
export function refreshSession(): Promise<boolean> {
  sessionCheck ??= (async () => {
    const token = getToken();
    try {
      const resp = await fetch(`${API_BASE}/api/auth/refresh`, { method: "POST", headers: getAuthHeaders() });
      if (resp.status === 401 || resp.status === 403) return false;
      // Skip if the user logged out (or in again) while the request was running
      if (resp.ok && getToken() === token) saveSession(await resp.json(), isRemembered());
      return true;
    } catch {
      sessionCheck = null;
      return true;
    }
  })();
  return sessionCheck;
}

/** Page to open after login: only a path of this site, never an external address. */
export function nextPath(): string {
  const next = new URLSearchParams(window.location.search).get("next") ?? "/";
  return /^\/(?![/\\])/.test(next) ? next : "/";
}

/** The session is over: go to the login page, then come back to the current page. */
export function redirectToLogin(): void {
  clearAuth();
  if (window.location.pathname === "/login") return;
  window.location.href = `/login?next=${encodeURIComponent(window.location.pathname)}`;
}

export function getAuthHeaders(): Record<string, string> {
  const token = getToken();
  if (!token) return {};
  return { Authorization: `Bearer ${token}` };
}

export function isRemembered(): boolean {
  if (typeof window === "undefined") return false;
  // Read from the preference key, not the token key
  return localStorage.getItem(REMEMBER_KEY) !== "false";
}

export function logout(): void {
  clearAuth();
  window.location.href = "/login";
}

// ── Session inactivity timeout (4 hours, only when "Se souvenir de moi" is unchecked) ──

const ACTIVITY_KEY = "sdt_last_activity";
export const SESSION_TIMEOUT_MS = 4 * 60 * 60 * 1000; // 4 hours

export function updateActivity(): void {
  if (typeof window === "undefined") return;
  localStorage.setItem(ACTIVITY_KEY, String(Date.now()));
}

export function isSessionExpired(): boolean {
  if (typeof window === "undefined") return false;
  if (!isAuthenticated()) return false;
  const raw = localStorage.getItem(ACTIVITY_KEY);
  if (!raw) {
    updateActivity();
    return false;
  }
  return Date.now() - parseInt(raw, 10) > SESSION_TIMEOUT_MS;
}
