import { AnalysisResult } from '../types';
import { getApiUrl, parseJsonSafely } from './apiConfig';

/**
 * Sends image Blob or file to the FastAPI prediction endpoint using multipart/form-data.
 * Fails loudly with an explicit Error if the backend service is offline or returns an error.
 * No fake fallbacks, mock data, or client-side heuristic simulations are permitted.
 */
export async function sendPredictionRequest(
  imageBlobOrUrl: Blob | string,
  onProgress?: (stage: string) => void
): Promise<AnalysisResult> {
  let dataUrl: string;

  if (typeof imageBlobOrUrl === 'string') {
    dataUrl = imageBlobOrUrl;
  } else {
    dataUrl = await new Promise<string>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result as string);
      reader.onerror = reject;
      reader.readAsDataURL(imageBlobOrUrl);
    });
  }

  const configuredEndpoint = getApiUrl('/api/analyze');
  const endpoint =
    (typeof window !== 'undefined' &&
      (window as unknown as { __SKINSENSE_API_URL?: string }).__SKINSENSE_API_URL) ||
    configuredEndpoint;

  const formData = new FormData();
  if (typeof imageBlobOrUrl === 'string') {
    const res = await fetch(imageBlobOrUrl);
    const blob = await res.blob();
    formData.append('image', blob, 'scan.jpg');
  } else {
    formData.append('image', imageBlobOrUrl, 'scan.jpg');
  }

  onProgress?.('Sending optical matrix to prediction server...');

  let response: Response;
  try {
    response = await fetch(endpoint, {
      method: 'POST',
      body: formData,
    });
  } catch (networkErr: unknown) {
    const msg = networkErr instanceof Error ? networkErr.message : String(networkErr);
    throw new Error(
      `[NetworkError] Cannot reach the SkinSense AI analysis server (${endpoint}): ${msg}. If the server was sleeping, it may take 45–60 seconds to wake up—please wait a moment and try again.`
    );
  }

  if (!response.ok) {
    const errData = (await parseJsonSafely<Record<string, any>>(response)) || {};
    const errDetail = errData.detail || errData.message || response.statusText;
    if (response.status === 502 || response.status === 503 || response.status === 504) {
      throw new Error(
        `[NetworkError] The analysis server is waking up or temporarily unavailable (${response.status} ${errDetail}). Please wait a few seconds and retry.`
      );
    } else if (response.status >= 500) {
      throw new Error(`[ServerError] Server error (${response.status}): ${errDetail}. Please try again.`);
    } else {
      throw new Error(`[ClientError] Upload rejected (${response.status}): ${errDetail}`);
    }
  }

  const data = await parseJsonSafely<any>(response);
  if (!data || !data.metrics) {
    throw new Error('[ServerError] Inference server returned an empty or non-JSON response. Please verify VITE_API_BASE_URL points to the backend.');
  }

  return {
    ...data,
    imageUrl: dataUrl,
    confidence: data.calibrated_confidence ?? data.confidence,
    calibrated_confidence: data.calibrated_confidence,
    status: data.status || 'ok',
    regions: data.regions || [],
    top_predictions: data.top_predictions || [],
    heatmap: data.heatmap || undefined,
    quality: data.quality || data.quality_report,
    disclaimer:
      data.medical_disclaimer ||
      data.disclaimer ||
      'AI screening aid, not a medical diagnosis. Consult a dermatologist.',
  };
}
