export interface ApiErrorShape {
  error?: {
    code: string;
    message: string;
    details?: Record<string, unknown>;
    correlation_id?: string;
  };
  detail?: string;
}

export class ApiClientError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

const API_BASE = "/api/v1";

let accessTokenMemory: string | null = null;

export function setAccessToken(token: string | null): void {
  accessTokenMemory = token;
}

export function getAccessToken(): string | null {
  return accessTokenMemory;
}

async function refreshAccessToken(): Promise<string | null> {
  const resp = await fetch(`${API_BASE}/auth/refresh`, {
    method: "POST",
    credentials: "include",
  });
  if (!resp.ok) {
    setAccessToken(null);
    return null;
  }
  const data = (await resp.json()) as { access_token: string };
  setAccessToken(data.access_token);
  return data.access_token;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  retryOnUnauthorized = true
): Promise<T> {
  const headers = new Headers(options.headers || {});
  if (!headers.has("Content-Type") && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  if (accessTokenMemory) {
    headers.set("Authorization", `Bearer ${accessTokenMemory}`);
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    credentials: "include",
  });

  if (response.status === 401 && retryOnUnauthorized && !path.startsWith("/auth/")) {
    const renewed = await refreshAccessToken();
    if (renewed) {
      return apiRequest<T>(path, options, false);
    }
  }

  if (!response.ok) {
    let parsed: ApiErrorShape = {};
    try {
      parsed = (await response.json()) as ApiErrorShape;
    } catch {
      // Non-JSON error body
    }
    const code = parsed.error?.code ?? "HTTP_ERROR";
    const message =
      parsed.error?.message ?? parsed.detail ?? `Request failed with status ${response.status}`;
    throw new ApiClientError(response.status, code, message);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}
