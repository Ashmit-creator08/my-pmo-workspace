const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "") ||
  "http://localhost:8000";

export type ApiErrorBody = {
  code?: string;
  message?: string;
  details?: unknown;
};

export class ApiError extends Error {
  status: number;
  code: string;
  details?: unknown;

  constructor(status: number, body: ApiErrorBody) {
    super(body.message || `Request failed with status ${status}`);
    this.name = "ApiError";
    this.status = status;
    this.code = body.code || "request_failed";
    this.details = body.details;
  }
}

export type Profile = {
  id: string;
  email: string | null;
  display_name: string | null;
  created_at?: string | null;
  updated_at?: string | null;
};

export type UserSettings = {
  user_id: string;
  timezone: string;
  currency: string;
  date_format: string;
  created_at?: string | null;
  updated_at?: string | null;
};

export type MeResponse = {
  user: Profile;
  settings: UserSettings;
  database: {
    configured: boolean;
    reachable: boolean;
    message: string;
  };
};

export type HealthResponse = {
  status: string;
  service: string;
  environment: string;
  supabase: {
    configured: boolean;
    jwt_configured: boolean;
    database: {
      configured: boolean;
      reachable: boolean;
      message: string;
    };
  };
};

async function parseError(response: Response): Promise<ApiError> {
  let body: ApiErrorBody = {};
  try {
    body = (await response.json()) as ApiErrorBody;
  } catch {
    body = { message: response.statusText };
  }
  return new ApiError(response.status, body);
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit & { token?: string | null } = {},
): Promise<T> {
  const { token, headers, ...rest } = options;
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...rest,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...headers,
    },
  });

  if (!response.ok) {
    throw await parseError(response);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export function getHealth(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>("/api/health");
}

export function getMe(token: string): Promise<MeResponse> {
  return apiFetch<MeResponse>("/api/me", { token });
}

export function updateMySettings(
  token: string,
  payload: {
    display_name?: string;
    timezone?: string;
    currency?: string;
    date_format?: string;
  },
): Promise<MeResponse> {
  return apiFetch<MeResponse>("/api/me/settings", {
    method: "PATCH",
    token,
    body: JSON.stringify(payload),
  });
}
