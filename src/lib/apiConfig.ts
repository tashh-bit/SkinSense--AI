import { Capacitor } from '@capacitor/core';
import { Preferences } from '@capacitor/preferences';

const BACKEND_URL_KEY = 'skinsense_custom_backend_url';

export function getDefaultBaseUrl(): string {
  const envBase = (import.meta.env.VITE_API_BASE_URL || '').trim().replace(/\/+$/, '');
  if (!Capacitor.isNativePlatform()) {
    return envBase;
  }
  const platform = Capacitor.getPlatform();
  if (platform === 'android') {
    // 10.0.2.2 is Android emulator's loopback to host machine
    return envBase || 'http://10.0.2.2:8000';
  }
  if (platform === 'ios') {
    return envBase || 'http://127.0.0.1:8000';
  }
  return envBase;
}

let cachedBaseUrl: string | null = null;

export function getCachedBaseUrl(): string {
  if (cachedBaseUrl !== null) return cachedBaseUrl;
  try {
    const saved = localStorage.getItem(BACKEND_URL_KEY);
    if (saved && saved.trim()) {
      cachedBaseUrl = saved.trim().replace(/\/+$/, '');
      return cachedBaseUrl;
    }
  } catch {
    // ignore local storage errors
  }
  cachedBaseUrl = getDefaultBaseUrl();
  return cachedBaseUrl;
}

export async function setCustomBaseUrl(url: string): Promise<void> {
  const sanitized = url.trim().replace(/\/+$/, '');
  cachedBaseUrl = sanitized;
  try {
    if (sanitized) {
      localStorage.setItem(BACKEND_URL_KEY, sanitized);
      await Preferences.set({ key: BACKEND_URL_KEY, value: sanitized });
    } else {
      localStorage.removeItem(BACKEND_URL_KEY);
      await Preferences.remove({ key: BACKEND_URL_KEY });
    }
  } catch {
    // ignore storage errors
  }
}

export function getApiUrl(path: string): string {
  const cleanPath = path.startsWith('/') ? path : `/${path}`;
  const base = getCachedBaseUrl();
  if (!base) {
    return cleanPath;
  }
  return `${base}${cleanPath}`;
}

export async function parseJsonSafely<T = Record<string, any>>(res: Response): Promise<T | null> {
  try {
    const text = await res.text();
    if (!text || !text.trim()) return null;
    return JSON.parse(text) as T;
  } catch {
    return null;
  }
}

export async function checkBackendConnection(): Promise<{
  ok: boolean;
  status?: string;
  message?: string;
  url: string;
}> {
  const url = getApiUrl('/api/health');
  try {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 6000);
    const res = await fetch(url, { signal: controller.signal });
    clearTimeout(timeout);
    if (res.ok) {
      const data = await res.json().catch(() => ({}));
      return { ok: true, status: data.status || 'healthy', url };
    }
    return { ok: false, message: `HTTP ${res.status}: ${res.statusText}`, url };
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    return { ok: false, message: msg, url };
  }
}

