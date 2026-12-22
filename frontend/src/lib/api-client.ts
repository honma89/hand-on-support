import axios, { type InternalAxiosRequestConfig } from "axios";
import { hasSession, isSessionStale, refreshSession } from "@/lib/session";

declare module "axios" {
  interface AxiosRequestConfig {
    /** Set on the single retry made after renewing the session. */
    isSessionRetry?: boolean;
  }
}

/**
 * Shared HTTP client for all requests to the FastAPI backend.
 *
 * baseURL is "/api" (not the FastAPI origin directly) so the browser
 * always calls same-origin. In Docker Compose, Nginx forwards /api/*
 * to the backend container; in local dev, next.config.ts rewrites do
 * the same. This is what keeps the auth cookie flow (Module 1) simple
 * -- no cross-origin cookie gymnastics.
 *
 * withCredentials: true ensures HttpOnly auth cookies are sent/received.
 */
export const apiClient = axios.create({
  baseURL: "/api/v1",
  withCredentials: true,
  headers: {
    "Content-Type": "application/json",
  },
});

// These manage the session themselves, so they must never trigger a refresh.
const SESSION_ENDPOINTS = ["/auth/login", "/auth/register", "/auth/logout"];

function managesSession(config: InternalAxiosRequestConfig): boolean {
  return SESSION_ENDPOINTS.includes(config.url ?? "");
}

// Renew before sending rather than relying on a 401 alone: endpoints with
// optional auth (e.g. GET /events) answer an expired session with the
// anonymous view, which would silently hide an organizer's own drafts.
apiClient.interceptors.request.use(async (config) => {
  if (!managesSession(config) && isSessionStale()) await refreshSession();
  return config;
});

// Fallback for a session that ended earlier than expected: renew, retry once.
apiClient.interceptors.response.use(undefined, async (error: unknown) => {
  if (axios.isAxiosError(error) && error.response?.status === 401 && error.config) {
    const { config } = error;
    if (!managesSession(config) && !config.isSessionRetry && hasSession()) {
      if (await refreshSession()) {
        return apiClient.request({ ...config, isSessionRetry: true });
      }
    }
  }
  return Promise.reject(error);
});
