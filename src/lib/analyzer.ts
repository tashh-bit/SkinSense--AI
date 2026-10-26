import { AnalysisResult } from '../types';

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

  const endpoint =
    (typeof window !== 'undefined' &&
      (window as unknown as { __SKINSENSE_API_URL?: string }).__SKINSENSE_API_URL) ||
    '/api/analyze';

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
      `Cannot connect to SkinSense AI backend (${endpoint}): ${msg}. Please ensure the FastAPI server is running on http://localhost:8000.`
    );
  }

  if (!response.ok) {
    const errData = await response.json().catch(() => ({}));
    const errDetail = errData.detail || errData.message || response.statusText;
    throw new Error(`Inference engine rejected image (HTTP ${response.status}): ${errDetail}`);
  }

  const data = await response.json();
  if (!data || !data.metrics) {
    throw new Error('Inference server returned an invalid or incomplete response structure.');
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
