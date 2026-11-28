import React, { useState, useRef, useCallback, useEffect } from 'react';
import { animate } from 'framer-motion';
import transformationConfig from '../../data/transformation.json';
import { Camera, UploadCloud, AlertCircle, CheckCircle2 } from 'lucide-react';

export interface SplitComparisonSliderProps {
  beforeImage?: string;
  afterImage?: string;
  beforeLabel?: string;
  afterLabel?: string;
  hintLabel?: string;
  beforeAlt?: string;
  afterAlt?: string;
  credit?: string;
  license?: string;
  consentNote?: string;
  beforeObjectPosition?: string;
  afterObjectPosition?: string;
  aspectRatio?: string;
  className?: string;
}

export const SplitComparisonSlider: React.FC<SplitComparisonSliderProps> = ({
  beforeImage = transformationConfig.beforeImage,
  afterImage = transformationConfig.afterImage,
  beforeLabel = transformationConfig.weekLabels.before,
  afterLabel = transformationConfig.weekLabels.after,
  hintLabel = transformationConfig.weekLabels.hint,
  beforeAlt = transformationConfig.beforeAlt,
  afterAlt = transformationConfig.afterAlt,
  credit = transformationConfig.credit,
  license = transformationConfig.license,
  consentNote = transformationConfig.consentNote,
  beforeObjectPosition = transformationConfig.alignment.beforeObjectPosition,
  afterObjectPosition = transformationConfig.alignment.afterObjectPosition,
  className = '',
}) => {
  const [sliderPosition, setSliderPosition] = useState(50);
  const [isDragging, setIsDragging] = useState(false);
  const [imagesLoaded, setImagesLoaded] = useState(false);
  const [imageError, setImageError] = useState(false);
  const [customBefore, setCustomBefore] = useState<string | null>(null);
  const [customAfter, setCustomAfter] = useState<string | null>(null);
  const [beforeReady, setBeforeReady] = useState(false);
  const [afterReady, setAfterReady] = useState(false);
  const [hasAnimated, setHasAnimated] = useState(false);

  const containerRef = useRef<HTMLDivElement>(null);
  const isDraggingRef = useRef(false);
  isDraggingRef.current = isDragging;

  const activeBefore = customBefore || beforeImage;
  const activeAfter = customAfter || afterImage;

  // Preload and verify image existence
  useEffect(() => {
    setImageError(false);
    setImagesLoaded(false);
    setBeforeReady(false);
    setAfterReady(false);

    let isMounted = true;
    let bOk = false;
    let aOk = false;

    const img1 = new Image();
    const img2 = new Image();

    const updateStatus = () => {
      if (!isMounted) return;
      if (bOk && aOk) {
        setImagesLoaded(true);
        setImageError(false);
      }
    };

    img1.onload = () => {
      bOk = true;
      if (isMounted) setBeforeReady(true);
      updateStatus();
    };
    img1.onerror = () => {
      bOk = false;
      if (isMounted) {
        setBeforeReady(false);
        setImageError(true);
      }
    };
    img2.onload = () => {
      aOk = true;
      if (isMounted) setAfterReady(true);
      updateStatus();
    };
    img2.onerror = () => {
      aOk = false;
      if (isMounted) {
        setAfterReady(false);
        setImageError(true);
      }
    };

    img1.src = activeBefore;
    img2.src = activeAfter;

    return () => {
      isMounted = false;
    };
  }, [activeBefore, activeAfter]);

  // Subtle auto-reveal animation once when section enters viewport
  useEffect(() => {
    if (!containerRef.current || hasAnimated || imageError) return;

    const observer = new IntersectionObserver(
      (entries) => {
        const [entry] = entries;
        if (entry.isIntersecting && !hasAnimated) {
          setHasAnimated(true);

          // Respect prefers-reduced-motion
          if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
            return;
          }

          // Sweep from 50% -> 30% -> 70% -> 50%
          const controls = animate(50, [50, 30, 70, 50], {
            duration: 2.4,
            ease: 'easeInOut',
            onUpdate: (latest) => {
              if (!isDraggingRef.current) {
                setSliderPosition(latest);
              }
            },
          });

          return () => controls.stop();
        }
      },
      { threshold: 0.3 }
    );

    observer.observe(containerRef.current);
    return () => observer.disconnect();
  }, [hasAnimated, imageError]);

  const handleMove = useCallback((clientX: number) => {
    if (!containerRef.current) return;
    const rect = containerRef.current.getBoundingClientRect();
    const x = clientX - rect.left;
    const percentage = Math.max(0, Math.min(100, (x / rect.width) * 100));
    setSliderPosition(percentage);
  }, []);

  const handlePointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (imageError) return;
    const target = e.target as HTMLElement | null;
    if (target?.closest('label, input, button')) return;
    setIsDragging(true);
    e.currentTarget.setPointerCapture(e.pointerId);
    handleMove(e.clientX);
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (isDragging) {
      handleMove(e.clientX);
    }
  };

  const handlePointerUp = (e: React.PointerEvent<HTMLDivElement>) => {
    setIsDragging(false);
    try {
      e.currentTarget.releasePointerCapture(e.pointerId);
    } catch {}
  };

  // Keyboard accessibility
  const handleKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    let next = sliderPosition;
    if (e.key === 'ArrowLeft' || e.key === 'ArrowDown') {
      next = Math.max(0, sliderPosition - 4);
      e.preventDefault();
    } else if (e.key === 'ArrowRight' || e.key === 'ArrowUp') {
      next = Math.min(100, sliderPosition + 4);
      e.preventDefault();
    } else if (e.key === 'Home') {
      next = 0;
      e.preventDefault();
    } else if (e.key === 'End') {
      next = 100;
      e.preventDefault();
    }
    setSliderPosition(next);
  };

  // Local file upload handler for testing custom matching captures
  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>, type: 'before' | 'after') => {
    const file = e.target.files?.[0];
    if (file) {
      const url = URL.createObjectURL(file);
      if (type === 'before') {
        if (customBefore) URL.revokeObjectURL(customBefore);
        setCustomBefore(url);
      } else {
        if (customAfter) URL.revokeObjectURL(customAfter);
        setCustomAfter(url);
      }
    }
    e.target.value = '';
  };

  return (
    <div className="flex flex-col gap-3">
      <div
        ref={containerRef}
        role="slider"
        aria-valuenow={Math.round(sliderPosition)}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label="Same person Week 01 vs Week 04 dermal progression comparison slider"
        tabIndex={0}
        onKeyDown={handleKeyDown}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerCancel={handlePointerUp}
        className={`relative select-none overflow-hidden rounded-[2rem] sm:rounded-[2.5rem] shadow-soft aspect-[4/5] ${imageError ? 'cursor-default' : 'cursor-ew-resize'} border border-white/80 bg-[#FAF7F0] focus:outline-none focus:ring-2 focus:ring-[#8C6D2B]/40 ${className}`}
      >
        {imageError ? (
          /* Clean Frosted Glass Placeholder when required files are not on disk */
          <div className="absolute inset-0 flex flex-col items-center justify-center p-6 text-center space-y-4 glass backdrop-blur-xl bg-white/40">
            <div className="w-16 h-16 rounded-full glass-strong border border-white/90 flex items-center justify-center text-[#8C6D2B] shadow-sm">
              <Camera className="w-7 h-7" />
            </div>

            <div className="space-y-1.5 max-w-sm">
              <h4 className="font-serif text-2xl font-normal text-[#2A2420]">
                Add before/after photos
              </h4>
              <p className="font-sans text-xs text-[#554A42] leading-relaxed">
                Awaiting local standardized clinical comparison capture of the same subject under matched framing and lighting.
              </p>
            </div>

            {/* Expected File Locations (as listed in MISSING_IMAGES.md) */}
            <div className="w-full max-w-sm p-3.5 rounded-2xl glass-strong border border-white/80 space-y-2 text-left">
              <span className="font-mono text-[10px] uppercase tracking-wider text-[#8C6D2B] font-semibold block">
                Expected Local Files
              </span>
              <div className="space-y-1.5 font-mono text-[11px] text-[#2A2420]">
                <div className="flex items-center justify-between p-1.5 rounded-lg bg-black/5">
                  <span className="truncate">/public/transformation/week01-before.jpg</span>
                  {beforeReady ? (
                    <span className="text-[9px] px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-800 font-sans font-medium inline-flex items-center gap-1 shrink-0">
                      <CheckCircle2 className="w-2.5 h-2.5" />
                      Uploaded
                    </span>
                  ) : (
                    <span className="text-[9px] px-1.5 py-0.5 rounded bg-amber-500/10 text-amber-800 font-sans font-medium shrink-0">Week 01</span>
                  )}
                </div>
                <div className="flex items-center justify-between p-1.5 rounded-lg bg-black/5">
                  <span className="truncate">/public/transformation/week04-after.jpg</span>
                  {afterReady ? (
                    <span className="text-[9px] px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-800 font-sans font-medium inline-flex items-center gap-1 shrink-0">
                      <CheckCircle2 className="w-2.5 h-2.5" />
                      Uploaded
                    </span>
                  ) : (
                    <span className="text-[9px] px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-800 font-sans font-medium shrink-0">Week 04</span>
                  )}
                </div>
              </div>
            </div>

            {/* Quick interactive file load option */}
            <div
              className="flex items-center gap-2 pt-1"
              onPointerDown={(e) => e.stopPropagation()}
              onClick={(e) => e.stopPropagation()}
            >
              <label className="glass-btn text-xs px-3 py-1.5 cursor-pointer flex items-center gap-1.5 text-[#2A2420]">
                <UploadCloud className="w-3.5 h-3.5 text-[#8C6D2B]" />
                <span>{beforeReady ? 'Change W01' : 'Upload W01'}</span>
                <input
                  type="file"
                  accept="image/*"
                  className="sr-only"
                  onChange={(e) => handleFileUpload(e, 'before')}
                />
              </label>
              <label className="glass-btn text-xs px-3 py-1.5 cursor-pointer flex items-center gap-1.5 text-[#2A2420]">
                <UploadCloud className="w-3.5 h-3.5 text-[#8C6D2B]" />
                <span>{afterReady ? 'Change W04' : 'Upload W04'}</span>
                <input
                  type="file"
                  accept="image/*"
                  className="sr-only"
                  onChange={(e) => handleFileUpload(e, 'after')}
                />
              </label>
            </div>

            <span className="font-mono text-[10px] text-[#554A42] flex items-center gap-1 pt-1">
              <AlertCircle className="w-3 h-3 text-[#8C6D2B]" />
              Documented in MISSING_IMAGES.md • No substitute stock images
            </span>
          </div>
        ) : (
          <>
            {/* After image (Underneath / Right side / Week 04) */}
            <img
              src={activeAfter}
              alt={afterAlt}
              loading="lazy"
              decoding="async"
              style={{ objectPosition: afterObjectPosition }}
              className="absolute inset-0 w-full h-full object-cover pointer-events-none transition-transform duration-200"
            />
            <div className="absolute top-4 right-4 glass-chip px-3 py-1 text-[10px] font-mono uppercase tracking-wider text-[#2A2420] shadow-sm pointer-events-none border border-white/80">
              {afterLabel}
            </div>

            {/* Before image (Clipped overlay / Left side / Week 01) */}
            <div
              className="absolute inset-0 overflow-hidden pointer-events-none"
              style={{ clipPath: `inset(0 ${100 - sliderPosition}% 0 0)` }}
            >
              <img
                src={activeBefore}
                alt={beforeAlt}
                loading="lazy"
                decoding="async"
                style={{ objectPosition: beforeObjectPosition }}
                className="absolute inset-0 w-full h-full object-cover pointer-events-none transition-transform duration-200"
              />
              <div className="absolute top-4 left-4 glass-chip px-3 py-1 text-[10px] font-mono uppercase tracking-wider text-[#2A2420] shadow-sm pointer-events-none border border-white/80">
                {beforeLabel}
              </div>
            </div>

            {/* Vertical divider line */}
            <div
              className="absolute top-0 bottom-0 w-0.5 bg-white/95 shadow-[0_0_12px_rgba(0,0,0,0.35)] pointer-events-none transition-shadow"
              style={{ left: `${sliderPosition}%` }}
            >
              {/* Center Grab Handle with Circular Glass Design */}
              <div
                className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-11 h-11 sm:w-10 sm:h-10 rounded-full glass-strong border border-white/95 shadow-xl flex items-center justify-center transition-transform hover:scale-110 active:scale-95 group"
              >
                <div className="flex items-center gap-1 text-[#2A2420] font-mono text-xs select-none">
                  <span className="transition-transform group-hover:-translate-x-0.5">‹</span>
                  <span className="w-0.5 h-3 bg-[#8C6D2B]/50 rounded-full mx-0.5" />
                  <span className="transition-transform group-hover:translate-x-0.5">›</span>
                </div>
              </div>
            </div>

            {/* Drag hint chip */}
            <div className="absolute bottom-4 left-1/2 -translate-x-1/2 glass-chip px-4 py-1.5 text-[9px] font-mono uppercase tracking-widest text-[#554A42] pointer-events-none border border-white/80 shadow-sm">
              {hintLabel}
            </div>
          </>
        )}
      </div>

      {/* Configurable Source Line under the Slider */}
      <div className="px-2 flex flex-col sm:flex-row sm:items-center justify-between text-[11px] font-mono text-[#554A42] gap-1">
        <span className="truncate">
          Photos: {credit} • {license}
        </span>
        {consentNote && (
          <span className="text-[10px] text-[#8C6D2B] hidden md:inline truncate">
            {consentNote}
          </span>
        )}
      </div>
    </div>
  );
};
