import { User, AnalysisResult } from '../types';
import { promptGoogleAuth } from './googleAuth';
import { getApiUrl, parseJsonSafely } from './apiConfig';
import { Preferences } from '@capacitor/preferences';

export interface AuthResponse {
  success: boolean;
  user?: User;
  token?: string;
  error?: string;
}

const AUTH_TOKEN_KEY = 'skinsense_auth_token';

async function persistToken(token: string) {
  try {
    localStorage.setItem(AUTH_TOKEN_KEY, token);
    await Preferences.set({ key: AUTH_TOKEN_KEY, value: token });
  } catch {
    // ignore
  }
}

async function removePersistedToken() {
  try {
    localStorage.removeItem(AUTH_TOKEN_KEY);
    await Preferences.remove({ key: AUTH_TOKEN_KEY });
  } catch {
    // ignore
  }
}

async function getStoredToken(): Promise<string | null> {
  try {
    const local = localStorage.getItem(AUTH_TOKEN_KEY);
    if (local) return local;
    const pref = await Preferences.get({ key: AUTH_TOKEN_KEY });
    if (pref.value) {
      localStorage.setItem(AUTH_TOKEN_KEY, pref.value);
      return pref.value;
    }
  } catch {
    // ignore
  }
  return null;
}

export async function loginUser(
  email: string,
  password: string,
  rememberMe = false
): Promise<AuthResponse> {
  try {
    const res = await fetch(getApiUrl('/api/auth/login'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password, rememberMe }),
    });
    const data = await parseJsonSafely<Record<string, any>>(res);
    if (!res.ok || !data) {
      return {
        success: false,
        error: data?.error || data?.detail || data?.message || `Server returned an empty or invalid response (HTTP ${res.status}).`,
      };
    }
    if (data.token) {
      await persistToken(data.token);
    }
    return { success: true, user: data.user, token: data.token };
  } catch (err: unknown) {
    return { success: false, error: (err as Error).message || 'Network error during sign in.' };
  }
}

export async function registerUser(
  name: string,
  email: string,
  password: string
): Promise<AuthResponse> {
  try {
    const res = await fetch(getApiUrl('/api/auth/register'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, email, password }),
    });
    const data = await parseJsonSafely<Record<string, any>>(res);
    if (!res.ok || !data) {
      return {
        success: false,
        error: data?.error || data?.detail || data?.message || `Server returned an empty or invalid response (HTTP ${res.status}).`,
      };
    }
    if (data.token) {
      await persistToken(data.token);
    }
    return { success: true, user: data.user, token: data.token };
  } catch (err: unknown) {
    return { success: false, error: (err as Error).message || 'Network error during registration.' };
  }
}

export async function loginWithGoogle(): Promise<AuthResponse> {
  try {
    // 1. Trigger official Google account chooser & authentication flow
    const authResult = await promptGoogleAuth();

    // If already verified via native deep link / backend exchange
    if (authResult.token && authResult.user) {
      await persistToken(authResult.token);
      return { success: true, user: authResult.user, token: authResult.token };
    }

    // If access token returned via GIS
    if (authResult.accessToken) {
      const res = await fetch(getApiUrl('/api/auth/google'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ accessToken: authResult.accessToken }),
      });
      const data = await parseJsonSafely<Record<string, any>>(res);
      if (!res.ok || !data) {
        return {
          success: false,
          error: data?.error || data?.detail || `Google authentication failed on server (HTTP ${res.status}).`,
        };
      }
      if (data.token) {
        await persistToken(data.token);
      }
      return { success: true, user: data.user, token: data.token };
    }

    return { success: false, error: 'Google sign-in was cancelled.' };
  } catch (err: unknown) {
    return { success: false, error: (err as Error).message || 'Google authentication error.' };
  }
}

export async function getCurrentUser(): Promise<User | null> {
  try {
    const token = await getStoredToken();
    const headers: Record<string, string> = {};
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }
    const res = await fetch(getApiUrl('/api/auth/me'), { headers });
    if (!res.ok) return null;
    const data = await parseJsonSafely<Record<string, any>>(res);
    return data?.user || null;
  } catch {
    return null;
  }
}

export async function logoutUser(): Promise<void> {
  try {
    await removePersistedToken();
    await fetch(getApiUrl('/api/auth/logout'), { method: 'POST' });
  } catch {
    // ignore
  }
}

export async function getUserHistory(): Promise<AnalysisResult[]> {
  try {
    const token = await getStoredToken();
    const headers: Record<string, string> = {};
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }
    const res = await fetch(getApiUrl('/api/user/history'), { headers });
    if (!res.ok) return [];
    const data = await parseJsonSafely<Record<string, any>>(res);
    return data?.history || [];
  } catch {
    return [];
  }
}

export async function saveUserScanHistory(scan: AnalysisResult): Promise<void> {
  try {
    const token = await getStoredToken();
    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }
    await fetch(getApiUrl('/api/user/history'), {
      method: 'POST',
      headers,
      body: JSON.stringify({ scan }),
    });
  } catch {
    // ignore
  }
}
