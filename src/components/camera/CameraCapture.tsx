import React, { useState, useRef, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Camera,
  RefreshCw,
  X,
  AlertCircle,
  Upload,
  SwitchCamera,
  Sparkles,
  Zap,
  Info,
  CheckCircle2,
  Lock,
  RotateCcw,
  Check,
  Play,
  Sliders,
  ShieldCheck,
} from 'lucide-react';
import { GlassCard } from '../ui/GlassCard';
import { EditorialButton } from '../ui/EditorialButton';
import { Badge } from '../ui/Badge';
import { MagneticPill } from '../motion/MagneticPill';

export interface CameraCaptureProps {
  onCapture: (blob: Blob, dataUrl: string) => void;
  onCancel: () => void;
  onFallbackUpload: () => void;
  isAnalyzing?: boolean;
}

const CLINICAL_SAMPLE_SCANS = [
  { name: 'Acne Vulgaris', path: '/samples/acne.jpg', category: 'Active Blemishes' },
  { name: 'Balanced Skin', path: '/samples/healthy.jpg', category: 'Natural Barrier' },
  { name: 'Eczema', path: '/samples/eczema.jpg', category: 'Dry / Irritated' },
  { name: 'Hyperpigmentation', path: '/samples/pigmentation.jpg', category: 'Dark Spots' },
  { name: 'Psoriasis', path: '/samples/psoriasis.jpg', category: 'Scaly Plaque' },
  { name: 'Rosacea', path: '/samples/rosacea.jpg', category: 'Facial Flushing' },
];

export const CameraCapture: React.FC<CameraCaptureProps> = ({
  onCapture,
  onCancel,
  onFallbackUpload,
  isAnalyzing = false,
}) => {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);

  // Hidden direct file and camera inputs for 100% synchronous, reliable fallback
  const directFileInputRef = useRef<HTMLInputElement | null>(null);
  const directCameraAppRef = useRef<HTMLInputElement | null>(null);

  const [facingMode, setFacingMode] = useState<'user' | 'environment'>('user');
  const [hasMultipleCameras, setHasMultipleCameras] = useState<boolean>(false);
  const [videoDevices, setVideoDevices] = useState<MediaDeviceInfo[]>([]);
  const [selectedDeviceId, setSelectedDeviceId] = useState<string | null>(null);

  // Optical Stream States
  const [isStreamReady, setIsStreamReady] = useState<boolean>(false);
  const [isInitializing, setIsInitializing] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [errorType, setErrorType] = useState<string | null>(null);
  const [permissionState, setPermissionState] = useState<'granted' | 'prompt' | 'denied' | 'unknown'>('unknown');

  // Freeze/Snapshot Preview State (Retake vs Accept workflow)
  const [capturedPreview, setCapturedPreview] = useState<string | null>(null);
  const [capturedBlob, setCapturedBlob] = useState<Blob | null>(null);

  // Live Mode State
  const [isLiveMode, setIsLiveMode] = useState<boolean>(false);
  const [liveTelemetry, setLiveTelemetry] = useState<{
    condition: string;
    confidence: number;
    score: number;
    timestamp: string;
  } | null>(null);
  const liveInFlightRef = useRef<boolean>(false);
  const liveIntervalRef = useRef<number | null>(null);

  // Stop all active stream tracks
  const stopTracks = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => {
        try {
          track.stop();
        } catch {
          // ignore
        }
      });
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    setIsStreamReady(false);
  }, []);

  // Enumerate cameras to detect front/back
  const checkDevices = useCallback(async () => {
    if (!navigator.mediaDevices?.enumerateDevices) return;
    try {
      const devices = await navigator.mediaDevices.enumerateDevices();
      const videoInputs = devices.filter((d) => d.kind === 'videoinput');
      setVideoDevices(videoInputs);
      setHasMultipleCameras(videoInputs.length > 1);
    } catch (err) {
      console.warn('Unable to enumerate camera devices:', err);
    }
  }, []);

  // Initialize camera stream
  const initCamera = useCallback(
    async (fallbackToBasic = false) => {
      stopTracks();
      setCapturedPreview(null);
      setCapturedBlob(null);
      setIsInitializing(true);
      setErrorMessage(null);
      setErrorType(null);

      // Check for secure context (HTTPS or localhost)
      if (typeof window !== 'undefined') {
        const isLoc =
          window.location.hostname === 'localhost' ||
          window.location.hostname === '127.0.0.1' ||
          window.location.hostname === '[::1]';
        const isSec = window.isSecureContext || isLoc;

        if (!isSec) {
          setIsInitializing(false);
          setErrorType('InsecureContext');
          setErrorMessage(
            'Camera access requires a secure connection (HTTPS) or localhost. When testing on a mobile device via Wi-Fi IP, browser security blocks direct camera streaming over plain HTTP. Please use the "Snap with Camera App" button below or run Vite with HTTPS.'
          );
          return;
        }
      }

      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        setIsInitializing(false);
        setErrorType('Unsupported');
        setErrorMessage(
          'Your browser does not support live video capture (navigator.mediaDevices.getUserMedia is unavailable). Please use Chrome, Safari, or Edge, or upload a photo.'
        );
        return;
      }

      try {
        let constraints: MediaStreamConstraints;

        if (fallbackToBasic) {
          constraints = { video: true, audio: false };
        } else if (selectedDeviceId) {
          constraints = {
            video: {
              deviceId: { exact: selectedDeviceId },
              width: { ideal: 1280 },
              height: { ideal: 720 },
            },
            audio: false,
          };
        } else {
          constraints = {
            video: {
              facingMode: facingMode,
              width: { ideal: 1280 },
              height: { ideal: 720 },
            },
            audio: false,
          };
        }

        const stream = await navigator.mediaDevices.getUserMedia(constraints);
        streamRef.current = stream;
        setPermissionState('granted');

        if (videoRef.current) {
          const video = videoRef.current;
          video.srcObject = stream;
          video.setAttribute('playsinline', 'true');
          video.setAttribute('autoplay', 'true');
          video.muted = true;

          // Attach multiple events for fast metadata readiness
          const onReady = async () => {
            try {
              await video.play();
              setIsStreamReady(true);
              setIsInitializing(false);
              checkDevices();
            } catch (playErr) {
              console.warn('video.play() failed on metadata load:', playErr);
              setIsInitializing(false);
            }
          };

          video.onloadedmetadata = onReady;
          video.oncanplay = onReady;

          // Direct play attempt
          try {
            await video.play();
            setIsStreamReady(true);
            setIsInitializing(false);
          } catch {
            // onloadedmetadata will handle
          }
        }
      } catch (err: unknown) {
        console.error('Camera initialization error:', err);
        setIsInitializing(false);
        const error = err as { name?: string; message?: string };
        const name = error.name || 'UnknownError';
        setErrorType(name);

        if (name === 'NotAllowedError' || name === 'PermissionDeniedError') {
          setPermissionState('denied');
          setErrorMessage(
            'Camera permission is blocked in your browser for this site. Follow the steps below to allow camera access, or upload an image.'
          );
        } else if (name === 'NotFoundError' || name === 'DevicesNotFoundError') {
          setErrorMessage(
            'No camera hardware was detected on your system. Please connect a webcam or upload a photo.'
          );
        } else if (name === 'NotReadableError' || name === 'TrackStartError') {
          setErrorMessage(
            'Camera is currently in use by another application (e.g. Zoom, Teams, Meet). Close other apps and retry.'
          );
        } else if (name === 'OverconstrainedError' && !fallbackToBasic) {
          console.warn('OverconstrainedError encountered; retrying with standard video: true...');
          initCamera(true);
          return;
        } else {
          setErrorMessage(
            error.message ||
              'Could not establish a stable video stream. Please check camera permissions or upload an image.'
          );
        }
      }
    },
    [facingMode, selectedDeviceId, stopTracks, checkDevices]
  );

  // Monitor permission status and auto-recover if user enables camera in address bar
  useEffect(() => {
    if (typeof navigator !== 'undefined' && navigator.permissions?.query) {
      navigator.permissions
        .query({ name: 'camera' as PermissionName })
        .then((status) => {
          setPermissionState(status.state as 'granted' | 'prompt' | 'denied');
          status.onchange = () => {
            setPermissionState(status.state as 'granted' | 'prompt' | 'denied');
            if (status.state === 'granted') {
              initCamera();
            }
          };
        })
        .catch(() => {
          // Ignore if browser does not support permission querying
        });
    }
  }, [initCamera]);

  // Request camera access on mount (if granted) or allow direct click to initiate
  useEffect(() => {
    initCamera();
    return () => {
      stopTracks();
      if (liveIntervalRef.current) {
        clearInterval(liveIntervalRef.current);
      }
    };
  }, [initCamera, stopTracks]);

  // Flip front/back camera
  const handleToggleFacingMode = () => {
    if (videoDevices.length > 1 && selectedDeviceId) {
      const currentIndex = videoDevices.findIndex((d) => d.deviceId === selectedDeviceId);
      const nextIndex = (currentIndex + 1) % videoDevices.length;
      setSelectedDeviceId(videoDevices[nextIndex].deviceId);
    } else {
      setFacingMode((prev) => (prev === 'user' ? 'environment' : 'user'));
      setSelectedDeviceId(null);
    }
  };

  // Synchronous direct file selection handler
  const handleDirectFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = (ev) => {
      if (ev.target?.result) {
        stopTracks();
        onCapture(file, ev.target.result as string);
      }
    };
    reader.readAsDataURL(file);
  };

  // Instant clinical sample selection handler
  const handleSelectSample = async (samplePath: string) => {
    try {
      const res = await fetch(samplePath);
      const blob = await res.blob();
      const reader = new FileReader();
      reader.onload = (ev) => {
        if (ev.target?.result) {
          stopTracks();
          onCapture(blob, ev.target.result as string);
        }
      };
      reader.readAsDataURL(blob);
    } catch (err) {
      console.error('Failed to load sample image:', err);
    }
  };

  // Capture single frame from live video
  const captureFrame = useCallback(
    (quality = 0.92): { blob: Blob; dataUrl: string } | null => {
      const video = videoRef.current;
      const canvas = canvasRef.current || document.createElement('canvas');
      if (!video || !video.videoWidth || !video.videoHeight) return null;

      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;
      const ctx = canvas.getContext('2d', { willReadFrequently: true });
      if (!ctx) return null;

      // Note: Visually preview is mirrored via CSS scaleX(-1) for natural selfie feel.
      // But captured frame is drawn UN-MIRRORED to preserve accurate clinical orientation!
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
      const dataUrl = canvas.toDataURL('image/jpeg', quality);

      const byteString = atob(dataUrl.split(',')[1]);
      const mimeString = dataUrl.split(',')[0].split(':')[1].split(';')[0];
      const ab = new ArrayBuffer(byteString.length);
      const ia = new Uint8Array(ab);
      for (let i = 0; i < byteString.length; i++) {
        ia[i] = byteString.charCodeAt(i);
      }
      const blob = new Blob([ab], { type: mimeString });

      return { blob, dataUrl };
    },
    []
  );

  // Shutter action: grabs frame, freezes preview, and prompts user to Retake or Accept
  const handleShutterClick = () => {
    const frame = captureFrame(0.92);
    if (!frame) return;
    setCapturedPreview(frame.dataUrl);
    setCapturedBlob(frame.blob);
    stopTracks(); // Release camera hardware
  };

  // Retake action: unfreezes and restarts live camera stream
  const handleRetakeClick = () => {
    setCapturedPreview(null);
    setCapturedBlob(null);
    initCamera();
  };

  // Accept action: sends captured snapshot to parent analysis workflow
  const handleAcceptClick = () => {
    if (capturedBlob && capturedPreview) {
      onCapture(capturedBlob, capturedPreview);
    }
  };

  // Live Mode Interval (throttled every 2 seconds)
  useEffect(() => {
    if (!isLiveMode || !isStreamReady || capturedPreview) {
      if (liveIntervalRef.current) {
        clearInterval(liveIntervalRef.current);
        liveIntervalRef.current = null;
      }
      return;
    }

    const runLiveInference = async () => {
      if (liveInFlightRef.current) return;
      const frame = captureFrame(0.85);
      if (!frame) return;

      liveInFlightRef.current = true;
      try {
        const formData = new FormData();
        formData.append('image', frame.blob, 'frame.jpg');

        const apiRes = await fetch('/api/analyze', { method: 'POST', body: formData });
        if (apiRes.ok) {
          const d = await apiRes.json();
          setLiveTelemetry({
            condition: d.condition || 'Analyzing...',
            confidence: Math.round(d.calibrated_confidence ?? d.confidence),
            score: d.overallScore || 80,
            timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }),
          });
        }
      } catch (err) {
        console.warn('Live frame telemetry stream note:', err);
      } finally {
        liveInFlightRef.current = false;
      }
    };

    liveIntervalRef.current = window.setInterval(runLiveInference, 2000);
    runLiveInference();

    return () => {
      if (liveIntervalRef.current) {
        clearInterval(liveIntervalRef.current);
      }
    };
  }, [isLiveMode, isStreamReady, capturedPreview, captureFrame]);

  return (
    <GlassCard variant="glass" className="p-5 md:p-8 rounded-[2.5rem] relative overflow-hidden shadow-soft">
      {/* Hidden processing canvas & direct synchronous file inputs */}
      <canvas ref={canvasRef} className="hidden" />
      <input
        ref={directFileInputRef}
        type="file"
        accept="image/*"
        onChange={handleDirectFileSelect}
        className="hidden"
      />
      <input
        ref={directCameraAppRef}
        type="file"
        accept="image/*"
        capture="user"
        onChange={handleDirectFileSelect}
        className="hidden"
      />

      {/* Header controls & live mode pill */}
      <div className="flex items-center justify-between gap-4 mb-4 pb-3 border-b border-white/60">
        <div className="flex items-center gap-2.5">
          <Badge variant="glass-warm" size="sm" className="gap-1.5">
            <span
              className={`w-2 h-2 rounded-full ${
                capturedPreview
                  ? 'bg-amber-500'
                  : isStreamReady
                  ? 'bg-emerald-500 animate-pulse'
                  : 'bg-amber-400'
              }`}
            />
            <span className="font-mono text-xs">
              {capturedPreview
                ? 'Frame Snapshot Ready'
                : isStreamReady
                ? 'Live Optical Viewfinder'
                : 'Optical Sensor Setup'}
            </span>
          </Badge>
          {isLiveMode && isStreamReady && !capturedPreview && (
            <Badge variant="neutral" size="sm" className="gap-1 bg-amber-500/15 text-[#8C6D2B] border-amber-500/30">
              <Zap className="w-3 h-3 text-[#8C6D2B]" />
              <span className="font-mono text-[10px]">2s Live Stream Active</span>
            </Badge>
          )}
        </div>

        <div className="flex items-center gap-2">
          {/* Live Mode Toggle Button */}
          {isStreamReady && !capturedPreview && (
            <button
              type="button"
              onClick={() => setIsLiveMode((prev) => !prev)}
              title="Toggle real-time 2s frame telemetry"
              className={`text-xs px-3 py-1.5 rounded-full font-mono transition-all flex items-center gap-1.5 ${
                isLiveMode
                  ? 'bg-[#2A2420] text-white shadow-sm'
                  : 'glass-sub text-[#554A42] hover:text-[#2A2420]'
              }`}
            >
              <Sparkles className="w-3.5 h-3.5 text-[#C5A059]" />
              <span>Live Mode</span>
            </button>
          )}

          {/* Switch Camera Button (if multiple cameras exist) */}
          {hasMultipleCameras && !capturedPreview && (
            <button
              type="button"
              onClick={handleToggleFacingMode}
              title="Switch camera device (front/back)"
              className="glass-btn p-2 rounded-full text-[#554A42] hover:text-[#2A2420]"
            >
              <SwitchCamera className="w-4 h-4" />
            </button>
          )}

          {/* Close Camera Button */}
          <button
            type="button"
            onClick={() => {
              stopTracks();
              onCancel();
            }}
            title="Close camera"
            className="glass-btn p-2 rounded-full text-[#554A42] hover:text-[#2A2420]"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Main Viewfinder Section */}
      <div className="relative mx-auto max-w-lg aspect-[4/3] rounded-3xl overflow-hidden bg-[#1E1B18] border border-white/60 shadow-inner">
        {/* ================= STAGE A: FROZEN CAPTURED PREVIEW (RETAKE / ACCEPT) ================= */}
        {capturedPreview ? (
          <div className="relative w-full h-full flex items-center justify-center bg-black">
            <img
              src={capturedPreview}
              alt="Captured Frame Preview"
              className="w-full h-full object-cover"
            />
            {/* Overlay framing indicator */}
            <div className="absolute top-4 left-1/2 -translate-x-1/2 glass-chip bg-black/60 text-white/95 border-white/30 text-xs font-mono uppercase tracking-wider px-3.5 py-1.5 flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-400" />
              <span>Snapshot Captured — Review Image</span>
            </div>
          </div>
        ) : (
          /* ================= STAGE B: LIVE VIDEO ELEMENT ================= */
          <>
            <video
              ref={videoRef}
              autoPlay
              playsInline
              muted
              className={`w-full h-full object-cover transition-opacity duration-300 ${
                facingMode === 'user' ? 'transform -scale-x-100' : ''
              } ${isStreamReady ? 'opacity-100' : 'opacity-0'}`}
            />

            {/* Loading Spinner while camera initializes */}
            {isInitializing && !errorMessage && (
              <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 bg-[#2A2420]/80 backdrop-blur-sm text-white p-6 text-center">
                <span className="w-8 h-8 rounded-full border-2 border-[#C5A059] border-t-transparent animate-spin" />
                <p className="font-mono text-xs text-[#FAF7F0]/90">
                  Initializing camera optical sensors...
                </p>
              </div>
            )}

            {/* Prompt to click button if permission needs explicit user interaction */}
            {!isStreamReady && !isInitializing && !errorMessage && (
              <div className="absolute inset-0 flex flex-col items-center justify-center gap-4 bg-[#2A2420]/90 backdrop-blur-sm text-white p-6 text-center">
                <div className="w-14 h-14 rounded-full bg-[#FAF7F0]/10 flex items-center justify-center border border-white/20">
                  <Camera className="w-7 h-7 text-[#E5CA8F]" />
                </div>
                <div className="space-y-1 max-w-xs">
                  <h3 className="font-serif text-lg text-white font-medium">Ready to Scan</h3>
                  <p className="font-sans text-xs text-[#FAF7F0]/80 leading-relaxed">
                    Click below to open your camera and position your face within the optical guide.
                  </p>
                </div>
                <EditorialButton
                  variant="primary"
                  size="md"
                  onClick={() => initCamera()}
                  className="gap-2"
                >
                  <Play className="w-4 h-4" />
                  <span>Start Camera Stream</span>
                </EditorialButton>
              </div>
            )}

            {/* Face-Guide Oval Overlay & Reticle */}
            {isStreamReady && (
              <div className="absolute inset-0 pointer-events-none flex items-center justify-center">
                <div className="relative w-48 sm:w-60 h-64 sm:h-76 rounded-[50%] border-2 border-white/40 border-dashed shadow-[0_0_20px_rgba(255,255,255,0.15)] flex items-center justify-center">
                  <div className="absolute top-2 left-1/2 -translate-x-1/2 w-4 h-0.5 bg-[#C5A059]/80 rounded-full" />
                  <div className="absolute bottom-2 left-1/2 -translate-x-1/2 w-4 h-0.5 bg-[#C5A059]/80 rounded-full" />
                  <div className="absolute left-2 top-1/2 -translate-y-1/2 h-4 w-0.5 bg-[#C5A059]/80 rounded-full" />
                  <div className="absolute right-2 top-1/2 -translate-y-1/2 h-4 w-0.5 bg-[#C5A059]/80 rounded-full" />
                </div>

                <div className="absolute top-4 left-1/2 -translate-x-1/2 glass-chip bg-black/40 text-white/90 border-white/20 text-[10px] font-mono uppercase tracking-wider px-3 py-1">
                  Position face within oval
                </div>

                {(isAnalyzing || isLiveMode) && (
                  <motion.div
                    animate={{ top: ['10%', '90%', '10%'] }}
                    transition={{ duration: 2.8, repeat: Infinity, ease: 'easeInOut' }}
                    className="absolute left-6 right-6 h-0.5 bg-gradient-to-r from-transparent via-[#E5CA8F] to-transparent shadow-[0_0_15px_#E5CA8F]"
                  />
                )}
              </div>
            )}

            {/* Live Telemetry Pill Overlay */}
            <AnimatePresence>
              {isLiveMode && liveTelemetry && (
                <motion.div
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0 }}
                  className="absolute bottom-4 left-4 right-4 glass-chip bg-black/60 text-white border-white/30 p-2.5 flex items-center justify-between gap-3 text-xs"
                >
                  <div className="flex items-center gap-2">
                    <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                    <span className="font-sans font-medium text-white">{liveTelemetry.condition}</span>
                    <span className="font-mono text-[10px] text-[#E5CA8F]">
                      ({liveTelemetry.confidence}% conf)
                    </span>
                  </div>
                  <div className="flex items-center gap-2 font-mono text-[10px] text-white/80">
                    <span>Score: <strong className="text-white">{liveTelemetry.score}</strong></span>
                    <span className="opacity-60">{liveTelemetry.timestamp}</span>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </>
        )}

        {/* ============ Comprehensive Error & Permission Recovery Overlay ============ */}
        {errorMessage && !capturedPreview && (
          <div className="absolute inset-0 bg-[#2A2420]/95 backdrop-blur-md p-5 sm:p-6 flex flex-col justify-between text-white overflow-y-auto">
            <div className="space-y-3 text-center pt-2">
              <div className="w-10 h-10 mx-auto rounded-full bg-amber-500/20 text-amber-300 flex items-center justify-center">
                {errorType === 'NotAllowedError' ? (
                  <Lock className="w-5 h-5 text-amber-300" />
                ) : (
                  <AlertCircle className="w-5 h-5 text-amber-300" />
                )}
              </div>

              <div className="space-y-1">
                <h3 className="font-serif text-lg font-medium text-white">
                  {errorType === 'NotAllowedError'
                    ? 'Camera Permission Blocked in Browser'
                    : 'Camera Sensor Unavailable'}
                </h3>
                <p className="font-sans text-xs text-[#FAF7F0]/80 max-w-sm mx-auto leading-relaxed">
                  {errorMessage}
                </p>
              </div>

              {/* Insecure Context (HTTP over Wi-Fi IP) Guide */}
              {errorType === 'InsecureContext' && (
                <div className="p-3.5 rounded-2xl bg-black/40 border border-amber-500/30 text-left max-w-md mx-auto space-y-2 text-xs">
                  <div className="flex items-center gap-2 text-[#E5CA8F] font-mono text-[11px] font-semibold">
                    <ShieldCheck className="w-3.5 h-3.5" />
                    <span>Secure HTTPS Connection Required:</span>
                  </div>
                  <p className="text-[#FAF7F0]/85 text-[11px] leading-relaxed">
                    Mobile browsers (Chrome on Android, Safari on iPhone) restrict live camera streams to secure HTTPS connections or localhost.
                  </p>
                  <div className="p-2.5 rounded-xl bg-white/5 border border-white/10 font-mono text-[10px] text-amber-200 space-y-1">
                    <div>1. Run on PC: <strong className="text-white">npm run tunnel:cloudflare</strong></div>
                    <div>2. Open the <strong className="text-white">https://*.trycloudflare.com</strong> link on your phone!</div>
                  </div>
                </div>
              )}

              {/* Step-by-step unblocking guide for Chrome/Edge/Safari */}
              {errorType === 'NotAllowedError' && (
                <div className="p-3 rounded-2xl bg-black/40 border border-white/10 text-left max-w-md mx-auto space-y-2 text-xs">
                  <div className="flex items-center gap-2 text-[#E5CA8F] font-mono text-[11px] font-semibold">
                    <Sliders className="w-3.5 h-3.5" />
                    <span>How to unblock camera in 3 seconds:</span>
                  </div>
                  <ol className="list-decimal list-inside space-y-1 text-[#FAF7F0]/85 text-[11px]">
                    <li>Click the 🔒 or ⚙️ icon next to <strong>localhost:5173</strong> in your browser address bar.</li>
                    <li>Toggle <strong>Camera</strong> from &quot;Block&quot; to <strong>&quot;Allow&quot;</strong>.</li>
                    <li>Click <strong>&quot;Re-check Camera&quot;</strong> below (or refresh).</li>
                  </ol>
                </div>
              )}
            </div>

            {/* Quick Action Recovery Buttons */}
            <div className="space-y-3 pt-3 border-t border-white/10">
              <div className="flex flex-wrap items-center justify-center gap-2">
                <EditorialButton
                  variant="primary"
                  size="sm"
                  onClick={() => initCamera()}
                  className="gap-1.5"
                >
                  <RefreshCw className="w-3.5 h-3.5" />
                  <span>Re-check Camera</span>
                </EditorialButton>

                <EditorialButton
                  variant="secondary"
                  size="sm"
                  onClick={() => directCameraAppRef.current?.click()}
                  className="gap-1.5 glass-btn"
                >
                  <Camera className="w-3.5 h-3.5" />
                  <span>Snap with Camera App</span>
                </EditorialButton>

                <EditorialButton
                  variant="secondary"
                  size="sm"
                  onClick={() => directFileInputRef.current?.click()}
                  className="gap-1.5 glass-btn"
                >
                  <Upload className="w-3.5 h-3.5" />
                  <span>Upload Image</span>
                </EditorialButton>
              </div>

              {/* Instant Clinical Demo Scans for Zero-Friction Testing */}
              <div className="text-center space-y-1.5 pt-1">
                <span className="font-mono text-[10px] text-[#C5A059] uppercase tracking-wider block">
                  ⚡ Or test AI scan immediately with a clinical photo:
                </span>
                <div className="flex flex-wrap items-center justify-center gap-1.5">
                  {CLINICAL_SAMPLE_SCANS.slice(0, 4).map((sample) => (
                    <button
                      key={sample.name}
                      type="button"
                      onClick={() => handleSelectSample(sample.path)}
                      className="px-2.5 py-1 rounded-full text-[10px] font-mono bg-white/10 hover:bg-[#C5A059] hover:text-[#2A2420] text-white transition-all border border-white/20"
                    >
                      {sample.name}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Photography & Alignment Tips Bar */}
      <div className="mt-4 p-3 rounded-2xl glass-sub flex flex-wrap items-center justify-between gap-3 text-xs text-[#554A42]">
        <div className="flex items-center gap-2">
          <Info className="w-4 h-4 text-[#8C6D2B] shrink-0" />
          <span>
            <strong>Capture Tips:</strong> Good natural lighting • Face directly forward • Keep a neutral expression
          </span>
        </div>
        <div className="flex items-center gap-1.5 font-mono text-[10px] text-[#8C6D2B]">
          <CheckCircle2 className="w-3 h-3 text-[#3D5440]" />
          <span>Clinical ML Optical Telemetry</span>
        </div>
      </div>

      {/* Action Controls Footer */}
      <div className="mt-5 flex flex-wrap items-center justify-center gap-3">
        {capturedPreview ? (
          /* Controls after a photo is captured: Retake or Accept */
          <>
            <MagneticPill strength={0.35}>
              <EditorialButton
                variant="primary"
                size="lg"
                onClick={handleAcceptClick}
                className="gap-2.5 px-8"
              >
                <Check className="w-5 h-5 text-emerald-400" />
                <span>Accept & Analyze Photo</span>
              </EditorialButton>
            </MagneticPill>

            <EditorialButton
              variant="secondary"
              size="md"
              onClick={handleRetakeClick}
              className="gap-2 glass-btn"
            >
              <RotateCcw className="w-4 h-4 text-[#8C6D2B]" />
              <span>Retake Photo</span>
            </EditorialButton>

            <EditorialButton
              variant="ghost"
              size="md"
              onClick={() => {
                stopTracks();
                onCancel();
              }}
            >
              Cancel
            </EditorialButton>
          </>
        ) : (
          /* Controls during live video stream: Shutter capture */
          <>
            <MagneticPill strength={0.35}>
              <EditorialButton
                variant="primary"
                size="lg"
                onClick={handleShutterClick}
                disabled={!isStreamReady || !!errorMessage || isAnalyzing}
                className="gap-2.5 px-8"
              >
                <Camera className="w-5 h-5 text-[#C5A059]" />
                <span>{isAnalyzing ? 'Scanning Frame...' : 'Capture for AI Analysis'}</span>
              </EditorialButton>
            </MagneticPill>

            <EditorialButton
              variant="secondary"
              size="md"
              onClick={() => directFileInputRef.current?.click()}
              className="gap-2 glass-btn"
            >
              <Upload className="w-4 h-4" />
              <span>Upload Image</span>
            </EditorialButton>

            <EditorialButton
              variant="ghost"
              size="md"
              onClick={() => {
                stopTracks();
                onCancel();
              }}
            >
              Cancel
            </EditorialButton>
          </>
        )}
      </div>
    </GlassCard>
  );
};
