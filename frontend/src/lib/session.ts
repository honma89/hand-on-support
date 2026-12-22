import axios from "axios";

/**
 * Keeps a user logged in after the short-lived access token expires.
 *
 * Both auth cookies are HttpOnly, so JavaScript can't see when the access
 * token runs out. We keep only its expiry time (never the token itself) in
 * localStorage. No stored expiry means "not logged in", so anonymous
 * visitors never trigger pointless refresh calls.
 */
const EXPIRY_KEY = "hos_access_expires_at";
const RESTORE_KEY = "hos_last_restore_at";
// Refresh slightly early so a request can't expire in flight.
const EARLY_MS = 30_000;
const RESTORE_COOLDOWN_MS = 10_000;

function getExpiry(): number | null {
  if (typeof window === "undefined") return null;
  const value = Number(window.localStorage.getItem(EXPIRY_KEY));
  return value > 0 ? value : null;
}

/** Call after login, registration or refresh with the returned access token. */
export function startSession(accessToken: string): void {
  const segment = accessToken.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
  const { iat, exp } = JSON.parse(window.atob(segment)) as { iat: number; exp: number };
  // Use the token's lifetime, not its absolute expiry, so a wrong device
  // clock doesn't break the calculation.
  window.localStorage.setItem(EXPIRY_KEY, String(Date.now() + (exp - iat) * 1000));
}

export function endSession(): void {
  window.localStorage.removeItem(EXPIRY_KEY);
}

export function hasSession(): boolean {
  return getExpiry() !== null;
}

export function isSessionStale(): boolean {
  const expiry = getExpiry();
  return expiry !== null && Date.now() >= expiry - EARLY_MS;
}

let inFlight: Promise<boolean> | null = null;

/** Renews the session. Simultaneous callers share a single request. */
export function refreshSession(): Promise<boolean> {
  inFlight ??= axios
    .post<{ access_token: string }>("/api/v1/auth/refresh", null, { withCredentials: true })
    .then(({ data }) => {
      startSession(data.access_token);
      return true;
    })
    .catch((error: unknown) => {
      // Only a 401 means the session is over; a network blip or server
      // error should not log the user out.
      if (axios.isAxiosError(error) && error.response?.status === 401) endSession();
      return false;
    })
    .finally(() => {
      inFlight = null;
    });
  return inFlight;
}

let isLeaving = false;

/**
 * Renews the session for an API call. If it turns out to be over (logged out
 * elsewhere, say), the access cookie can outlive it by a few minutes, during
 * which middleware would keep showing pages that can't load anything. So clear
 * the cookies and reload: middleware then asks for a login where one is needed.
 */
export async function renewSession(): Promise<boolean> {
  if (await refreshSession()) return true;
  if (!hasSession() && !isLeaving) {
    isLeaving = true;
    await axios.post("/api/v1/auth/logout", null, { withCredentials: true }).catch(() => {});
    window.location.reload();
  }
  return false;
}

/** Waits for any refresh already running, so it can't undo a logout. */
export async function waitForRefresh(): Promise<void> {
  await inFlight;
}

/**
 * Whether the login page should try to restore the session. The cooldown
 * prevents an endless redirect loop if middleware keeps rejecting a freshly
 * issued token (e.g. JWT_SECRET_KEY differs between frontend and backend).
 */
export function claimRestoreAttempt(): boolean {
  if (!hasSession()) return false;
  const last = Number(window.sessionStorage.getItem(RESTORE_KEY));
  if (Date.now() - last < RESTORE_COOLDOWN_MS) return false;
  window.sessionStorage.setItem(RESTORE_KEY, String(Date.now()));
  return true;
}
