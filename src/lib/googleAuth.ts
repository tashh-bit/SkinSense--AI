/**
 * SkinSense AI - Unified Cross-Platform Google OAuth 2.0 Service
 * - On Native Mobile (Capacitor Android/iOS): Uses system browser via @capacitor/browser and deep links (com.skinsense.ai://auth)
 * - On Web Browser: Uses Google Identity Services (GIS) token client with automatic popup fallback
 * Never uses simulated or fake credentials.
 */
import { Capacitor } from '@capacitor/core';
import { Browser } from '@capacitor/browser';
import { App } from '@capacitor/app';
import { getApiUrl } from './apiConfig';
import { User } from '../types';

declare global {
  interface Window {
    google?: {
      accounts?: {
        oauth2: {
          initTokenClient: (config: {
            client_id: string;
            scope: string;
            prompt?: string;
            callback: (response: GoogleTokenResponse) => void;
            error_callback?: (error: unknown) => void;
          }) => GoogleTokenClient;
        };
      };
      maps?: any;
    };
  }
}

export interface GoogleTokenResponse {
  access_token?: string;
  token_type?: string;
  expires_in?: number;
  scope?: string;
  error?: string;
  error_description?: string;
}

export interface GoogleTokenClient {
  requestAccessToken: (overrideConfig?: { prompt?: string }) => void;
}

export interface GoogleAuthResult {
  accessToken?: string;
  token?: string;
  user?: User;
}

export function getGoogleClientId(): string {
  const envId =
    (typeof import.meta !== 'undefined' && import.meta.env?.VITE_GOOGLE_CLIENT_ID) ||
    '978800538540-gt2i1m4m1o2kkghdpnrvl41vc94su0vt.apps.googleusercontent.com';
  return String(envId).trim();
}

/**
 * Loads the Google Identity Services client script for desktop web browsers.
 */
export async function loadGoogleScript(): Promise<void> {
  if (typeof window === 'undefined') return;
  if (window.google?.accounts?.oauth2) return;

  return new Promise<void>((resolve, reject) => {
    const existing = document.querySelector('script[src*="accounts.google.com/gsi/client"]');
    if (existing) {
      let attempts = 0;
      const interval = setInterval(() => {
        attempts++;
        if (window.google?.accounts?.oauth2) {
          clearInterval(interval);
          resolve();
        } else if (attempts > 50) {
          clearInterval(interval);
          resolve();
        }
      }, 100);
      return;
    }

    const script = document.createElement('script');
    script.src = 'https://accounts.google.com/gsi/client';
    script.async = true;
    script.defer = true;
    script.onload = () => {
      let attempts = 0;
      const interval = setInterval(() => {
        attempts++;
        if (window.google?.accounts?.oauth2) {
          clearInterval(interval);
          resolve();
        } else if (attempts > 30) {
          clearInterval(interval);
          resolve();
        }
      }, 50);
    };
    script.onerror = () => {
      reject(new Error('Failed to load Google Identity Services SDK.'));
    };
    document.head.appendChild(script);
  });
}

/**
 * Initiates authentic Google OAuth 2.0 sign-in across mobile and web.
 */
export async function promptGoogleAuth(): Promise<GoogleAuthResult> {
  const clientId = getGoogleClientId();
  if (!clientId || clientId.includes('placeholder')) {
    throw new Error('Google OAuth Client ID is not configured. Please set VITE_GOOGLE_CLIENT_ID.');
  }

  // =========================================================================
  // 1. NATIVE MOBILE APP FLOW (Capacitor Android / iOS)
  // =========================================================================
  if (Capacitor.isNativePlatform()) {
    return runNativeMobileGoogleAuth(clientId);
  }

  // =========================================================================
  // 2. DESKTOP / MOBILE WEB FLOW (Google Identity Services / Popup)
  // =========================================================================
  return runWebGoogleAuth(clientId);
}

/**
 * Native mobile OAuth flow using system browser and app deep links.
 */
async function runNativeMobileGoogleAuth(clientId: string): Promise<GoogleAuthResult> {
  return new Promise<GoogleAuthResult>(async (resolve, reject) => {
    let completed = false;
    let urlListener: { remove: () => void } | null = null;
    let browserFinishedListener: { remove: () => void } | null = null;

    const cleanup = () => {
      if (urlListener) urlListener.remove();
      if (browserFinishedListener) browserFinishedListener.remove();
    };

    try {
      // 1. Listen for deep link return: com.skinsense.ai://auth?token=...&user=...
      urlListener = await App.addListener('appUrlOpen', (event) => {
        if (completed) return;
        const urlStr = event.url;
        if (urlStr.startsWith('com.skinsense.ai://auth') || urlStr.includes('auth')) {
          completed = true;
          cleanup();
          try {
            Browser.close();
          } catch { }

          try {
            const urlObj = new URL(urlStr);
            const token = urlObj.searchParams.get('token');
            const userStr = urlObj.searchParams.get('user');
            const error = urlObj.searchParams.get('error');

            if (error) {
              reject(new Error(`Google sign-in cancelled or failed: ${error}`));
              return;
            }

            if (token && userStr) {
              const user = JSON.parse(decodeURIComponent(userStr)) as User;
              resolve({ token, user });
              return;
            }
          } catch (parseErr) {
            reject(new Error('Failed to parse Google login response.'));
            return;
          }
        }
      });

      // 2. Listen if user closes the system browser without authenticating
      browserFinishedListener = await Browser.addListener('browserFinished', () => {
        setTimeout(() => {
          if (!completed) {
            completed = true;
            cleanup();
            reject(new Error('Google sign-in was cancelled.'));
          }
        }, 500);
      });

      // 3. Build Google OAuth 2.0 authorization URL
      // Redirect goes to our backend callback endpoint
      const callbackUrl = getApiUrl('/api/auth/google/callback');
      const state = `mobile_${Date.now()}`;
      const authUrl = `https://accounts.google.com/o/oauth2/v2/auth?client_id=${encodeURIComponent(
        clientId
      )}&redirect_uri=${encodeURIComponent(
        callbackUrl
      )}&response_type=code&scope=${encodeURIComponent(
        'openid email profile'
      )}&prompt=select_account&state=${encodeURIComponent(state)}`;

      // 4. Open official Google Account chooser in system browser
      await Browser.open({ url: authUrl, windowName: '_system' });
    } catch (err: unknown) {
      cleanup();
      reject(new Error((err as Error).message || 'Unable to open Google sign-in window.'));
    }
  });
}

/**
 * Web browser OAuth flow using Google Identity Services (GIS) token client.
 */
async function runWebGoogleAuth(clientId: string): Promise<GoogleAuthResult> {
  try {
    await loadGoogleScript();
  } catch (err) {
    console.warn('[GoogleAuth] Could not load GIS, falling back to popup:', err);
  }

  const googleObj = typeof window !== 'undefined' ? window.google : undefined;

  // Primary Web: Google Identity Services Token Client
  if (googleObj?.accounts?.oauth2) {
    return new Promise<GoogleAuthResult>((resolve, reject) => {
      let handled = false;

      try {
        const client = googleObj.accounts!.oauth2.initTokenClient({
          client_id: clientId,
          scope: 'openid email profile',
          prompt: 'select_account',
          callback: (res: GoogleTokenResponse) => {
            if (handled) return;
            handled = true;

            if (res.error) {
              const errDetails = res.error_description || res.error;
              if (res.error === 'popup_closed_by_user') {
                reject(new Error('Authentication cancelled: The Google account selection window was closed.'));
              } else if (res.error === 'access_denied') {
                reject(new Error('Authentication cancelled: Access to your Google account was denied.'));
              } else if (errDetails.includes('origin_mismatch') || res.error === 'idpiframe_initialization_failed') {
                reject(
                  new Error(
                    `Google OAuth Error (origin_mismatch): Current origin "${window.location.origin}" is not registered in Google Cloud Console. Please add "${window.location.origin}" to "Authorized JavaScript origins" in Google Cloud Console.`
                  )
                );
              } else {
                reject(new Error(`Google authentication error: ${errDetails}`));
              }
              return;
            }

            if (!res.access_token) {
              reject(new Error('Google did not return an access token.'));
              return;
            }

            resolve({ accessToken: res.access_token });
          },
          error_callback: (err: unknown) => {
            if (handled) return;
            handled = true;
            const errObj = err as { type?: string; message?: string };
            const msg = errObj?.message || '';
            if (errObj?.type === 'popup_closed') {
              reject(new Error('Authentication cancelled: Google window closed.'));
            } else if (msg.includes('origin_mismatch') || errObj?.type === 'idpiframe_initialization_failed') {
              reject(
                new Error(
                  `Google OAuth Error (origin_mismatch): Origin "${window.location.origin}" is not authorized. Register "${window.location.origin}" in Google Cloud Console under "Authorized JavaScript origins".`
                )
              );
            } else {
              reject(new Error(errObj?.message || 'Google Sign-In window encountered an error.'));
            }
          },
        });

        client.requestAccessToken({ prompt: 'select_account' });
      } catch (err: unknown) {
        reject(new Error((err as Error).message || 'Failed to initialize Google Sign-In.'));
      }
    });
  }

  // Fallback Web: Popup window to backend OAuth callback
  return new Promise<GoogleAuthResult>((resolve, reject) => {
    const callbackUrl = `${window.location.origin}/api/auth/google/callback`;
    const authUrl = `https://accounts.google.com/o/oauth2/v2/auth?client_id=${encodeURIComponent(
      clientId
    )}&redirect_uri=${encodeURIComponent(
      callbackUrl
    )}&response_type=code&scope=${encodeURIComponent(
      'openid email profile'
    )}&prompt=select_account`;

    const popup = window.open(authUrl, 'GoogleSignIn', 'width=500,height=600');
    if (!popup) {
      reject(new Error('Popup blocked by browser. Please allow popups for this site.'));
      return;
    }

    const messageHandler = (event: MessageEvent) => {
      if (event.data?.type === 'GOOGLE_AUTH_SUCCESS') {
        window.removeEventListener('message', messageHandler);
        resolve({ token: event.data.token, user: event.data.user });
      } else if (event.data?.type === 'GOOGLE_AUTH_ERROR') {
        window.removeEventListener('message', messageHandler);
        reject(new Error(event.data.error || 'Google authentication failed.'));
      }
    };

    window.addEventListener('message', messageHandler);
  });
}
