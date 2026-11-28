import { Camera, CameraResultType, CameraSource } from '@capacitor/camera';
import { Capacitor } from '@capacitor/core';

export interface CapturedImage {
  dataUrl: string;
  format?: string;
  source: 'camera' | 'gallery' | 'web';
}

export const isNativePlatform = (): boolean => {
  return Capacitor.isNativePlatform();
};

/**
 * Checks and requests Camera permission on mobile devices.
 */
export async function ensureCameraPermissions(): Promise<boolean> {
  if (!Capacitor.isNativePlatform()) {
    return true;
  }

  try {
    const status = await Camera.checkPermissions();
    if (status.camera === 'granted') {
      return true;
    }
    const requested = await Camera.requestPermissions({
      permissions: ['camera'],
    });
    return requested.camera === 'granted' || requested.camera === 'limited';
  } catch (err) {
    console.warn('[Camera] Permission check warning:', err);
    return true; // continue and let OS prompt
  }
}

/**
 * Captures a new skin photo using the native camera.
 */
export async function takePhotoWithCamera(): Promise<CapturedImage | null> {
  // 1. Attempt Capacitor Camera plugin (works on native Android/iOS and Web via @ionic/pwa-elements)
  try {
    if (Capacitor.isNativePlatform()) {
      await ensureCameraPermissions();
    }
    const image = await Camera.getPhoto({
      quality: 92,
      allowEditing: false,
      resultType: CameraResultType.DataUrl,
      source: CameraSource.Camera,
      correctOrientation: true,
      saveToGallery: false,
    });

    if (image?.dataUrl) {
      return {
        dataUrl: image.dataUrl,
        format: image.format || 'jpeg',
        source: 'camera',
      };
    }
    return null;
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    if (
      msg.toLowerCase().includes('cancel') ||
      msg.toLowerCase().includes('user cancel') ||
      msg.toLowerCase().includes('dismiss')
    ) {
      return null; // user dismissed camera
    }
    console.warn('[Camera] Camera.getPhoto failed, using resilient fallback:', err);
  }

  // 2. Resilient Browser input fallback
  return triggerWebFileInput(true);
}

/**
 * Selects an existing photo from the native photo gallery.
 */
export async function pickPhotoFromGallery(): Promise<CapturedImage | null> {
  try {
    const image = await Camera.getPhoto({
      quality: 92,
      allowEditing: false,
      resultType: CameraResultType.DataUrl,
      source: CameraSource.Photos,
      correctOrientation: true,
    });

    if (image?.dataUrl) {
      return {
        dataUrl: image.dataUrl,
        format: image.format || 'jpeg',
        source: 'gallery',
      };
    }
    return null;
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    if (
      msg.toLowerCase().includes('cancel') ||
      msg.toLowerCase().includes('user cancel') ||
      msg.toLowerCase().includes('dismiss')
    ) {
      return null; // user dismissed gallery
    }
    console.warn('[Camera] Photo gallery picker failed, using resilient fallback:', err);
  }

  // Web / Browser fallback: standard file input
  return triggerWebFileInput(false);
}

/**
 * Resilient Browser fallback using DOM-attached hidden file input
 */
function triggerWebFileInput(isCapture: boolean): Promise<CapturedImage | null> {
  return new Promise((resolve) => {
    const input = document.createElement('input');
    input.type = 'file';
    input.accept = 'image/*';
    input.style.position = 'fixed';
    input.style.top = '-9999px';
    input.style.left = '-9999px';
    input.style.opacity = '0';
    input.style.pointerEvents = 'none';

    if (isCapture) {
      input.setAttribute('capture', 'user');
    }

    let cleanedUp = false;
    const cleanup = () => {
      if (cleanedUp) return;
      cleanedUp = true;
      try {
        if (input.parentNode) {
          input.parentNode.removeChild(input);
        }
      } catch {
        // ignore
      }
    };

    input.onchange = () => {
      const file = input.files?.[0];
      cleanup();
      if (!file) {
        resolve(null);
        return;
      }
      const reader = new FileReader();
      reader.onload = () => {
        resolve({
          dataUrl: reader.result as string,
          format: file.type.split('/')[1] || 'jpeg',
          source: isCapture ? 'camera' : 'gallery',
        });
      };
      reader.onerror = () => {
        cleanup();
        resolve(null);
      };
      reader.readAsDataURL(file);
    };

    input.oncancel = () => {
      cleanup();
      resolve(null);
    };

    // Attach to DOM so mobile Safari / Android Chrome don't drop the file picker
    document.body.appendChild(input);
    input.click();
  });
}
