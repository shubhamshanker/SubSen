export type StoredUser = {
  id: string;
  email: string;
  full_name?: string | null;
  timezone?: string | null;
  gmail_history_id?: string | null;
};

const TOKEN_KEY = "receiptTrackr.token";
const USER_KEY = "receiptTrackr.user";

export function setAuth(token: string, user: StoredUser): void {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser(): StoredUser | null {
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as StoredUser;
  } catch (error) {
    console.warn("Failed to parse stored user", error);
    return null;
  }
}

export function clearAuth(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export function updateStoredUser(user: Partial<StoredUser>): void {
  const current = getStoredUser();
  if (!current) return;
  const updated = { ...current, ...user } as StoredUser;
  localStorage.setItem(USER_KEY, JSON.stringify(updated));
}
