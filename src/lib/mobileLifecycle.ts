import { Capacitor } from '@capacitor/core';
import { SplashScreen } from '@capacitor/splash-screen';
import { StatusBar, Style } from '@capacitor/status-bar';
import { App } from '@capacitor/app';
import { Network, ConnectionStatus } from '@capacitor/network';

/**
 * Initializes mobile native features (status bar, splash screen, hardware back button, network listener).
 */
export async function initializeMobileApp(options: {
  onBackButton?: () => boolean; // return true if handled, false to allow default
  onNetworkChange?: (status: ConnectionStatus) => void;
}): Promise<() => void> {
  const isNative = Capacitor.isNativePlatform();

  // 1. Status Bar Setup
  if (isNative) {
    try {
      await StatusBar.setStyle({ style: Style.Dark });
      await StatusBar.setBackgroundColor({ color: '#FAF7F0' });
      await StatusBar.setOverlaysWebView({ overlay: false });
    } catch (err) {
      console.warn('[Mobile] Status bar init warning:', err);
    }
  }

  // 2. Hide Splash Screen smoothly once React is ready
  if (isNative) {
    try {
      setTimeout(async () => {
        await SplashScreen.hide({ fadeOutDuration: 400 });
      }, 300);
    } catch (err) {
      console.warn('[Mobile] Splash screen hide warning:', err);
    }
  }

  // 3. Hardware Back Button Handling (Android)
  let backButtonListener: { remove: () => void } | null = null;
  if (isNative) {
    try {
      backButtonListener = await App.addListener('backButton', () => {
        if (options.onBackButton) {
          const handled = options.onBackButton();
          if (handled) return;
        }
        // If not handled by custom page navigation, check history or exit
        if (window.history.length > 1) {
          window.history.back();
        } else {
          App.exitApp();
        }
      });
    } catch (err) {
      console.warn('[Mobile] Back button listener warning:', err);
    }
  }

  // 4. Network Status Monitoring
  let networkListener: { remove: () => void } | null = null;
  try {
    const initialStatus = await Network.getStatus();
    if (options.onNetworkChange) {
      options.onNetworkChange(initialStatus);
    }

    networkListener = await Network.addListener('networkStatusChange', (status) => {
      if (options.onNetworkChange) {
        options.onNetworkChange(status);
      }
    });
  } catch (err) {
    console.warn('[Mobile] Network listener warning:', err);
  }

  // Cleanup function
  return () => {
    if (backButtonListener) {
      backButtonListener.remove();
    }
    if (networkListener) {
      networkListener.remove();
    }
  };
}

