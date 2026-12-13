const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "/api/v1";

export function getAccessToken(): string | null {
  return localStorage.getItem("careloop_access_token");
}

export function setTokens(access: string, refresh: string): void {
  localStorage.setItem("careloop_access_token", access);
  localStorage.setItem("careloop_refresh_token", refresh);
}

export function clearTokens(): void {
  localStorage.removeItem("careloop_access_token");
  localStorage.removeItem("careloop_refresh_token");
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getAccessToken();
  const headers = new Headers(init.headers ?? {});
  if (!(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${BASE_URL}${path}`, {
    ...init,
    headers,
  });

  if (res.status === 401 && localStorage.getItem("careloop_refresh_token")) {
    const refreshed = await tryRefreshToken();
    if (refreshed) {
      headers.set("Authorization", `Bearer ${getAccessToken()}`);
      const retry = await fetch(`${BASE_URL}${path}`, { ...init, headers });
      if (!retry.ok) {
        const body = await retry.json().catch(() => ({ detail: retry.statusText }));
        throw new ApiError(retry.status, body.detail ?? "Request failed");
      }
      return (await retry.json()) as T;
    }
    clearTokens();
  }

  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    throw new ApiError(res.status, body.detail ?? "Request failed");
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}

async function tryRefreshToken(): Promise<boolean> {
  const refresh = localStorage.getItem("careloop_refresh_token");
  if (!refresh) return false;
  try {
    const res = await fetch(`${BASE_URL}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refresh }),
    });
    if (!res.ok) return false;
    const data = await res.json();
    setTokens(data.access_token, data.refresh_token);
    return true;
  } catch {
    return false;
  }
}

export { BASE_URL };
