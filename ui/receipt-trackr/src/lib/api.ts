import { clearAuth, getToken, setAuth, StoredUser, updateStoredUser } from "./auth";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

type HttpMethod = "GET" | "POST" | "PUT" | "DELETE";

interface RequestOptions extends RequestInit {
  method?: HttpMethod;
  body?: BodyInit | null;
  auth?: boolean;
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { auth = true, headers, method = "GET", body, ...rest } = options;
  const finalHeaders: HeadersInit = {
    Accept: "application/json",
    ...headers,
  };

  if (body && !(body instanceof FormData)) {
    finalHeaders["Content-Type"] = "application/json";
  }

  if (auth) {
    const token = getToken();
    if (token) {
      finalHeaders["Authorization"] = `Bearer ${token}`;
    }
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method,
    body,
    headers: finalHeaders,
    ...rest,
  });

  if (response.status === 401) {
    clearAuth();
    throw new Error("Unauthorized. Please sign in again.");
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const text = await response.text();
  const data = text ? (JSON.parse(text) as T) : (undefined as T);

  if (!response.ok) {
    const errorMessage = (data as { detail?: string } | undefined)?.detail ?? response.statusText;
    throw new Error(errorMessage || "Request failed");
  }

  return data;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: StoredUser;
}

export async function login(email: string, password: string): Promise<AuthResponse> {
  const data = await request<AuthResponse>("/api/v1/auth/login", {
    method: "POST",
    auth: false,
    body: JSON.stringify({ email, password }),
  });
  setAuth(data.access_token, data.user);
  return data;
}

export interface RegisterPayload {
  email: string;
  password: string;
  full_name?: string;
}

export async function register(payload: RegisterPayload): Promise<AuthResponse> {
  const data = await request<AuthResponse>("/api/v1/auth/register", {
    method: "POST",
    auth: false,
    body: JSON.stringify(payload),
  });
  setAuth(data.access_token, data.user);
  return data;
}

export async function requestPasswordReset(email: string): Promise<void> {
  await request("/api/v1/auth/password/reset", {
    method: "POST",
    auth: false,
    body: JSON.stringify({ email }),
  });
}

export async function confirmPasswordReset(token: string, newPassword: string): Promise<void> {
  await request("/api/v1/auth/password/reset/confirm", {
    method: "POST",
    auth: false,
    body: JSON.stringify({ token, new_password: newPassword }),
  });
}

export interface AnalyticsSummary {
  active_subscriptions: number;
  monthly_recurring: { amount: number; currency: string };
  monthly_trend?: { label: string; percentage_change: number } | null;
  estimated_yearly: { amount: number; currency: string };
  highest_subscription: {
    vendor: string;
    amount: { amount: number; currency: string };
    interval: string;
  };
}

export interface SubscriptionSummary {
  id: string;
  vendor: string;
  amount: { amount: number; currency: string };
  subscription_type: string;
  billing_interval: string;
  next_bill_date: string;
  logo_url?: string | null;
}

export async function fetchAnalytics(): Promise<AnalyticsSummary> {
  return request<AnalyticsSummary>("/api/v1/dashboard/analytics");
}

export async function fetchSubscriptions(): Promise<SubscriptionSummary[]> {
  return request<SubscriptionSummary[]>("/api/v1/dashboard/subscriptions");
}

export interface SyncResponse {
  status: string;
  synced_count: number;
  skipped_count?: number;
  history_id?: string | null;
  start_date?: string | null;
  end_date?: string | null;
}

export interface SyncRequestPayload {
  history_id?: string | null;
  months?: number;
  start_date?: string;
  end_date?: string;
  max_emails?: number;
}

export async function triggerSync(payload?: SyncRequestPayload): Promise<SyncResponse> {
  const body = payload && Object.keys(payload).length > 0 ? payload : {};
  return request<SyncResponse>("/api/v1/gmail/sync", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function disconnectGmail(): Promise<{ status: string }> {
  return request<{ status: string }>("/api/v1/gmail/oauth/disconnect", {
    method: "DELETE",
  });
}

export async function fetchGmailAuthorizeUrl(): Promise<{ authorization_url: string; state: string }> {
  return request<{ authorization_url: string; state: string }>("/api/v1/gmail/oauth/authorize");
}

export interface UserProfile {
  id: string;
  email: string;
  full_name?: string | null;
  timezone?: string | null;
  gmail_history_id?: string | null;
}

export async function fetchProfile(): Promise<UserProfile> {
  const profile = await request<UserProfile>("/api/v1/users/me");
  updateStoredUser(profile);
  return profile;
}

export async function updateProfile(payload: { full_name?: string | null; timezone?: string | null }): Promise<UserProfile> {
  const profile = await request<UserProfile>("/api/v1/users/me", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
  updateStoredUser(profile);
  return profile;
}

export async function changePassword(currentPassword: string, newPassword: string): Promise<void> {
  await request<{ status: string }>("/api/v1/users/me/password", {
    method: "POST",
    body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
  });
}

export function logout(): void {
  clearAuth();
}
