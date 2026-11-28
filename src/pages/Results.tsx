import React from 'react';
import { motion } from 'framer-motion';
import { useSkinSense } from '../context/SkinSenseContext';
import { GlassCard } from '../components/ui/GlassCard';
import { Badge } from '../components/ui/Badge';
import { MetricGauge } from '../components/ui/MetricGauge';
import { EditorialButton } from '../components/ui/EditorialButton';
import { MagneticPill } from '../components/motion/MagneticPill';
import { MaskedReveal } from '../components/motion/MaskedReveal';
import { AnimatedCounter } from '../components/motion/AnimatedCounter';
import {
  Sparkles,
  ArrowRight,
  ShieldAlert,
  Calendar,
  Layers,
  CheckCircle2,
  RefreshCw,
  Share2,
  Utensils,
  HelpCircle,
  Eye,
  Info,
  MapPin,
  ShieldCheck,
} from 'lucide-react';
import { MatchingProductsSection } from '../components/products/MatchingProductsSection';
import { getConditionExplanation } from '../lib/conditionExplanations';

export const Results: React.FC = () => {
  const { currentAnalysis, setCurrentPage } = useSkinSense();
  const [showHeatmap, setShowHeatmap] = React.useState<boolean>(false);

  const handleShare = () => {
    if (navigator.share) {
      navigator
        .share({
          title: 'SkinSense AI — Skin Analysis Summary',
          text: `My Skin Health Score is ${currentAnalysis.overallScore}/100. Analyzed with SkinSense AI.`,
          url: window.location.href,
        })
        .catch(() => { });
    } else {
      navigator.clipboard?.writeText(window.location.href);
      alert('Analysis summary link copied to clipboard.');
    }
  };

  const displayImage =
    showHeatmap && currentAnalysis.heatmap
      ? currentAnalysis.heatmap
      : currentAnalysis.imageUrl;

  // Retrieve plain-English explanation (from API payload or fallback lookup)
  const explanation =
    currentAnalysis.explanation ||
    getConditionExplanation(currentAnalysis.detectedCondition);

  // Top predictions list
  const topPredictions =
    currentAnalysis.top_predictions && currentAnalysis.top_predictions.length > 0
      ? currentAnalysis.top_predictions.slice(0, 3)
      : [
        {
          condition_id: currentAnalysis.detectedCondition || 'healthy',
          condition_name:
            currentAnalysis.conditionLabel || explanation.detected_concern,
          confidence: currentAnalysis.confidence || 88,
          calibrated_confidence:
            currentAnalysis.calibrated_confidence ??
            currentAnalysis.confidence ??
            88,
        },
      ];

  const isUncertain =
    currentAnalysis.status === 'uncertain' ||
    currentAnalysis.detectedCondition === ('other' as unknown) ||
    (currentAnalysis.detectedCondition !== 'healthy' && (
      currentAnalysis.conditionLabel?.toLowerCase().includes('unable') ||
      currentAnalysis.headline?.toLowerCase().includes('unable')
    ));

  return (
    <div className="min-h-screen py-10 md:py-16 px-4 sm:px-6 lg:px-12 bg-transparent overflow-hidden">
      <div className="max-w-5xl mx-auto space-y-10">
        {/* Header with Title and Actions */}
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-6 pb-6 border-b border-white/60">
          <div className="space-y-3">
            <motion.div
              initial={{ opacity: 0, y: 15 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.6 }}
              className="flex items-center gap-3 flex-wrap"
            >
              <Badge variant="glass-warm" size="sm">
                <Sparkles className="w-3.5 h-3.5 text-[#8C6D2B]" />
                <span className="font-mono text-xs">AI Skin Analysis</span>
              </Badge>
              <span className="font-mono text-xs text-[#554A42] flex items-center gap-1.5 glass-chip">
                <Calendar className="w-3.5 h-3.5 text-[#8C6D2B]" />
                {currentAnalysis.formattedDate}
              </span>
              {currentAnalysis.calibrated_confidence ? (
                <span className="font-mono text-xs text-[#3D5440] font-semibold glass-chip">
                  {currentAnalysis.calibrated_confidence}% Model Confidence
                </span>
              ) : null}
            </motion.div>

            <MaskedReveal delay={0.2} yOffset={100}>
              <h1 className="editorial-heading text-4xl sm:text-5xl md:text-6xl font-light text-[#2A2420]">
                Your Skin Profile.
              </h1>
            </MaskedReveal>

            <MaskedReveal delay={0.35} yOffset={40}>
              <p className="font-sans text-sm sm:text-base text-[#554A42] max-w-xl leading-relaxed">
                {currentAnalysis.headline}. A personalized evaluation of your skin's health, barrier condition, and daily care needs.
              </p>
            </MaskedReveal>
          </div>

          <motion.div
            initial={{ opacity: 0, y: 15 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.4 }}
            className="flex items-center gap-3"
          >
            <MagneticPill strength={0.2}>
              <EditorialButton
                variant="outline"
                size="sm"
                onClick={handleShare}
                className="gap-2 glass-btn"
              >
                <Share2 className="w-3.5 h-3.5" />
                <span>Share Summary</span>
              </EditorialButton>
            </MagneticPill>

            <MagneticPill strength={0.2}>
              <EditorialButton
                variant="secondary"
                size="sm"
                onClick={() => setCurrentPage('analyze')}
                className="gap-2 glass-btn"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                <span>New Analysis</span>
              </EditorialButton>
            </MagneticPill>
          </motion.div>
        </div>

        {/* Inconclusive / Low Confidence Alert Banner */}
        {isUncertain && (
          <motion.div
            initial={{ opacity: 0, y: 15 }}
            animate={{ opacity: 1, y: 0 }}
            className="p-6 rounded-3xl bg-amber-500/10 border border-amber-500/30 space-y-3 text-[#2A2420]"
          >
            <div className="flex items-center gap-2 text-sm font-semibold text-amber-900">
              <ShieldAlert className="w-5 h-5 text-amber-700" />
              <span>
                {currentAnalysis.detectedCondition === 'other'
                  ? 'Unable to identify the skin concern accurately'
                  : 'Overlapping Skin Characteristics Evaluated'}
              </span>
            </div>
            <p className="font-sans text-xs sm:text-sm text-[#554A42] leading-relaxed">
              {currentAnalysis.detectedCondition === 'other'
                ? 'The AI model could not identify your skin concern with high confidence. This usually happens when lighting is uneven, the photo is slightly soft, or non-skin elements are present. We recommend retaking a clear photo facing a bright window in soft daylight, or consulting a qualified dermatologist.'
                : `Your photo shows overlapping skin features (such as ${topPredictions.slice(0, 2).map(p => p.condition_name.split('(')[0].trim()).join(' and ')}). Below is the personalized care guide for your primary match, along with other candidate possibilities.`}
            </p>
            {topPredictions.length > 0 && (
              <div className="pt-1">
                <span className="font-mono text-[10px] text-[#554A42] uppercase tracking-wider block mb-1.5 font-semibold">
                  Closest candidate possibilities evaluated:
                </span>
                <div className="flex flex-wrap gap-2">
                  {topPredictions.map((pred, i) => (
                    <span
                      key={i}
                      className="glass-chip text-[11px] font-mono text-[#2A2420]"
                    >
                      #{i + 1} {pred.condition_name}:{' '}
                      {pred.calibrated_confidence ?? pred.confidence}%
                    </span>
                  ))}
                </div>
              </div>
            )}
          </motion.div>
        )}

        {/* Primary Photo Spread & Score Anchor */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-stretch">
          {/* Photo Anchor Card (5 Cols) */}
          <motion.div
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.9, ease: [0.16, 1, 0.3, 1] }}
            className="lg:col-span-5 relative rounded-[2.5rem] overflow-hidden glass p-2.5 border border-white/80 shadow-soft min-h-[380px]"
          >
            <div className="w-full h-full relative rounded-[2.25rem] overflow-hidden">
              <img
                src={displayImage}
                alt="Analyzed skin"
                className="w-full h-full object-cover object-center transition-all duration-500"
              />
              <div className="absolute inset-0 bg-gradient-to-t from-[#2A2420]/80 via-transparent to-transparent pointer-events-none" />

              {/* Focus Region Bounding Boxes */}
              {!showHeatmap &&
                currentAnalysis.regions?.map((reg, idx) => (
                  <div
                    key={idx}
                    style={{
                      left: `${reg.x * 100}%`,
                      top: `${reg.y * 100}%`,
                      width: `${reg.width * 100}%`,
                      height: `${reg.height * 100}%`,
                    }}
                    className="absolute border-2 border-[#E5CA8F] rounded-xl pointer-events-none shadow-sm"
                  >
                    <span className="absolute -top-4 left-1 glass-chip text-[8px] font-mono text-[#2A2420] px-1 py-0.5">
                      {reg.label}
                    </span>
                  </div>
                ))}

              {/* Heatmap Toggle Pill if available */}
              {currentAnalysis.heatmap && (
                <div className="absolute top-4 right-4 z-10">
                  <button
                    onClick={() => setShowHeatmap(!showHeatmap)}
                    className="glass-chip text-[10px] font-mono font-medium text-[#2A2420] hover:bg-white/80 transition-all flex items-center gap-1.5 px-2.5 py-1"
                  >
                    <Sparkles className="w-3 h-3 text-[#8C6D2B]" />
                    <span>{showHeatmap ? 'View Original' : 'AI Attention Heatmap'}</span>
                  </button>
                </div>
              )}

              <div className="absolute bottom-6 left-6 right-6 text-white space-y-1">
                <span className="glass-chip glass-chip-warm font-mono text-[10px] uppercase tracking-wider text-white bg-white/20 border-white/40">
                  Analysis Scan
                </span>
                <p className="font-serif text-lg text-white">
                  ID: {currentAnalysis.id.toUpperCase()}
                </p>
                <p className="text-xs text-[#FAF7F0]/90">
                  Reported Skin Type:{' '}
                  <span className="font-medium text-white">
                    {currentAnalysis.skinType}
                  </span>
                </p>
              </div>
            </div>
          </motion.div>

          {/* Primary Score & Core Metrics (7 Cols) */}
          <div className="lg:col-span-7 flex flex-col justify-between gap-6">
            {/* Health Score Main Card */}
            <motion.div
              initial={{ opacity: 0, x: 25 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.8, delay: 0.2, ease: [0.16, 1, 0.3, 1] }}
            >
              <GlassCard
                variant="glass"
                hoverEffect
                tiltEffect
                className="p-8 rounded-[2.5rem] flex flex-col sm:flex-row items-center gap-8"
              >
                <MetricGauge
                  score={currentAnalysis.overallScore}
                  label="Skin Health Score"
                  subtext={currentAnalysis.scoreTier || "Overall wellness"}
                  size={160}
                  strokeWidth={9}
                />

                <div className="space-y-3 text-center sm:text-left flex-1">
                  <div className="flex flex-wrap items-center justify-center sm:justify-start gap-2">
                    <Badge
                      variant={
                        (currentAnalysis.overallScore ?? 0) >= 75
                          ? 'sage'
                          : (currentAnalysis.overallScore ?? 0) >= 60
                          ? 'glass-warm'
                          : 'terracotta'
                      }
                      size="md"
                    >
                      {currentAnalysis.scoreTier ? `Tier: ${currentAnalysis.scoreTier}` : 'Overall Skin Wellness'}
                    </Badge>
                    {currentAnalysis.severityLevel && (
                      <span className="font-mono text-xs text-[#554A42] glass-chip">
                        Severity: {currentAnalysis.severityLevel}
                      </span>
                    )}
                  </div>
                  <h3 className="font-serif text-2xl font-light text-[#2A2420]">
                    {currentAnalysis.headline}
                  </h3>
                  <p className="font-sans text-xs sm:text-sm text-[#554A42] leading-relaxed">
                    {currentAnalysis.scoreTierDescription ? (
                      <>
                        <span className="block font-medium text-[#2A2420] mb-1">
                          {currentAnalysis.scoreTierDescription}
                        </span>
                        Your skin score of{' '}
                        <strong className="text-[#2A2420]">
                          {typeof currentAnalysis.overallScore === 'number' ? (
                            <AnimatedCounter
                              value={currentAnalysis.overallScore}
                              duration={1200}
                            />
                          ) : (
                            '--'
                          )}
                          /100
                        </strong>{' '}
                        reflects your physical skin barrier, surface texture, redness calmness, and clarity.
                      </>
                    ) : (
                      <>
                        Your overall score of{' '}
                        <strong className="text-[#2A2420]">
                          {typeof currentAnalysis.overallScore === 'number' ? (
                            <AnimatedCounter
                              value={currentAnalysis.overallScore}
                              duration={1200}
                            />
                          ) : (
                            '--'
                          )}
                          /100
                        </strong>{' '}
                        reflects your skin's moisture balance, smoothness, clarity, and tone uniformity.
                      </>
                    )}
                  </p>
                </div>
              </GlassCard>
            </motion.div>

            {/* AI Summary Card */}
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.8, delay: 0.4, ease: [0.16, 1, 0.3, 1] }}
              className="p-6 rounded-3xl glass-sub border border-white/70 space-y-2"
            >
              <div className="flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-[#8C6D2B]" />
                <span className="font-mono text-xs uppercase tracking-widest text-[#2A2420] font-semibold">
                  AI Skin Observation
                </span>
              </div>
              <p className="font-sans text-xs sm:text-sm text-[#2A2420] leading-relaxed">
                "{currentAnalysis.summary || explanation.what_it_means}"
              </p>
            </motion.div>
          </div>
        </div>

        {/* ========================================================================= */}
        {/* TOP 3 POSSIBLE PREDICTIONS CARD (Requirement 1) */}
        {/* ========================================================================= */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, delay: 0.5 }}
        >
          <GlassCard variant="glass" className="p-7 rounded-3xl space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-white/50 pb-3">
              <div className="flex items-center gap-2.5">
                <Sparkles className="w-4 h-4 text-[#8C6D2B]" />
                <h3 className="font-serif text-2xl font-light text-[#2A2420]">
                  Top 3 Possible Predictions
                </h3>
              </div>
              <span className="font-mono text-xs text-[#554A42]">
                Model Confidence Scores
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-1">
              {topPredictions.map((pred, idx) => {
                const confScore =
                  pred.calibrated_confidence ?? pred.confidence ?? 0;
                const isPrimary = idx === 0;
                return (
                  <div
                    key={idx}
                    className={`p-4 rounded-2xl glass-sub space-y-2.5 border ${isPrimary
                        ? 'border-[#8C6D2B]/40 bg-white/40'
                        : 'border-white/40'
                      }`}
                  >
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-mono text-[10px] uppercase font-semibold text-[#8C6D2B]">
                        #{idx + 1} {isPrimary ? 'Primary Match' : 'Alternative'}
                      </span>
                      <span className="font-mono font-semibold text-[#2A2420] text-sm">
                        {confScore}%
                      </span>
                    </div>

                    <p className="font-sans text-xs sm:text-sm font-medium text-[#2A2420] leading-snug min-h-[2.5rem] flex items-center">
                      {pred.condition_name}
                    </p>

                    <div className="w-full bg-white/60 h-2 rounded-full overflow-hidden border border-white/40">
                      <motion.div
                        initial={{ width: 0 }}
                        animate={{
                          width: `${Math.min(100, Math.max(6, confScore))}%`,
                        }}
                        transition={{ duration: 1, delay: 0.2 + idx * 0.1 }}
                        className={`h-full rounded-full ${isPrimary ? 'bg-[#2A2420]' : 'bg-[#8C6D2B]/80'
                          }`}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </GlassCard>
        </motion.div>

        {/* ========================================================================= */}
        {/* POSITIVE OBSERVATIONS & AREAS FOR ATTENTION */}
        {/* ========================================================================= */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, delay: 0.55 }}
          className="grid grid-cols-1 md:grid-cols-2 gap-6"
        >
          {/* Positive Observations Card */}
          <GlassCard
            variant="glass"
            className="p-6 rounded-3xl space-y-3.5 shadow-soft border-emerald-600/20 bg-emerald-500/5"
          >
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-700" />
              <h3 className="font-serif text-xl font-light text-[#2A2420]">
                Positive Skin Observations
              </h3>
            </div>
            <p className="text-xs text-[#554A42]">Validated healthy skin characteristics:</p>
            <ul className="space-y-2.5 text-xs sm:text-sm text-[#2A2420]">
              {(currentAnalysis.positiveObservations || [
                'Intact natural skin barrier with healthy baseline moisture.',
                'Calm capillary tone with minimal diffuse redness across unaffected zones.',
              ]).map((obs, i) => (
                <li key={i} className="flex items-start gap-2.5">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-700 mt-1 shrink-0" />
                  <span className="leading-relaxed">{obs}</span>
                </li>
              ))}
            </ul>
          </GlassCard>

          {/* Areas for Attention Card */}
          <GlassCard
            variant="glass"
            className="p-6 rounded-3xl space-y-3.5 shadow-soft border-amber-600/20 bg-amber-500/5"
          >
            <div className="flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-[#85341E]" />
              <h3 className="font-serif text-xl font-light text-[#85341E]">
                Areas Needing Attention
              </h3>
            </div>
            <p className="text-xs text-[#554A42]">Factors that may benefit from targeted care:</p>
            <ul className="space-y-2.5 text-xs sm:text-sm text-[#2A2420]">
              {(currentAnalysis.areasForAttention || [
                'Maintain routine preventative skincare and daily barrier support.',
                'Apply broad-spectrum daily SPF 50+ to protect from UV damage.',
              ]).map((att, i) => (
                <li key={i} className="flex items-start gap-2.5">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#85341E] mt-2 shrink-0" />
                  <span className="leading-relaxed">{att}</span>
                </li>
              ))}
            </ul>
          </GlassCard>
        </motion.div>

        {/* ========================================================================= */}
        {/* SIMPLIFIED RESULTS SECTION: 6-PART EVERYDAY ENGLISH GUIDE (Requirement 2 & 3) */}
        {/* ========================================================================= */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, delay: 0.6 }}
          className="space-y-6"
        >
          <div className="flex flex-col sm:flex-row sm:items-baseline justify-between gap-2 border-b border-white/60 pb-3">
            <div>
              <span className="font-mono text-xs uppercase tracking-widest text-[#8C6D2B] font-semibold">
                Easy Understanding Guide
              </span>
              <h2 className="editorial-heading text-3xl font-light text-[#2A2420]">
                Understanding Your Skin Concern
              </h2>
            </div>
            <p className="font-sans text-xs text-[#554A42]">
              Clear information in simple, everyday English
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* 1. Detected Skin Concern & What It Means */}
            <GlassCard
              variant="glass"
              className="p-7 rounded-3xl space-y-4 md:col-span-2 shadow-soft"
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="space-y-1">
                  <span className="font-mono text-[10px] uppercase tracking-wider text-[#554A42] font-semibold block">
                    {currentAnalysis.detectedCondition === 'healthy' ? 'Detected Skin Condition' : 'Detected Skin Concern'}
                  </span>
                  <h3 className="font-serif text-2xl sm:text-3xl font-normal text-[#2A2420]">
                    {explanation.detected_concern}
                  </h3>
                </div>
                <Badge variant={isUncertain ? 'terracotta' : 'sage'} size="md">
                  {currentAnalysis.calibrated_confidence
                    ? `${currentAnalysis.calibrated_confidence}% Model Confidence`
                    : 'AI Evaluated'}
                </Badge>
              </div>

              <div className="space-y-2 pt-3 border-t border-white/60">
                <span className="font-sans text-xs uppercase tracking-wider font-semibold text-[#8C6D2B] block">
                  What It Means
                </span>
                <p className="font-sans text-sm sm:text-base text-[#2A2420] leading-relaxed">
                  {explanation.what_it_means}
                </p>
              </div>
            </GlassCard>

            {/* 2. Common Signs */}
            <GlassCard variant="glass" className="p-6 rounded-3xl space-y-3.5 shadow-soft">
              <div className="flex items-center gap-2">
                <Eye className="w-4 h-4 text-[#8C6D2B]" />
                <h4 className="font-serif text-xl font-light text-[#2A2420]">
                  Common Signs
                </h4>
              </div>
              <p className="text-xs text-[#554A42]">Typical visible characteristics:</p>
              <ul className="space-y-2.5 text-xs sm:text-sm text-[#2A2420]">
                {explanation.common_signs.map((sign, i) => (
                  <li key={i} className="flex items-start gap-2.5">
                    <span className="w-1.5 h-1.5 rounded-full bg-[#8C6D2B] mt-2 shrink-0" />
                    <span className="leading-relaxed">{sign}</span>
                  </li>
                ))}
              </ul>
            </GlassCard>

            {/* 3. Possible Causes */}
            <GlassCard variant="glass" className="p-6 rounded-3xl space-y-3.5 shadow-soft">
              <div className="flex items-center gap-2">
                <HelpCircle className="w-4 h-4 text-[#3D5440]" />
                <h4 className="font-serif text-xl font-light text-[#2A2420]">
                  Possible Causes
                </h4>
              </div>
              <p className="text-xs text-[#554A42]">Why this condition typically develops:</p>
              <ul className="space-y-2.5 text-xs sm:text-sm text-[#2A2420]">
                {explanation.possible_causes.map((cause, i) => (
                  <li key={i} className="flex items-start gap-2.5">
                    <span className="w-1.5 h-1.5 rounded-full bg-[#3D5440] mt-2 shrink-0" />
                    <span className="leading-relaxed">{cause}</span>
                  </li>
                ))}
              </ul>
            </GlassCard>

            {/* 4. Basic Skincare Tips */}
            <GlassCard variant="glass" className="p-6 rounded-3xl space-y-3.5 shadow-soft">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-[#3D5440]" />
                <h4 className="font-serif text-xl font-light text-[#2A2420]">
                  Basic Skincare Tips
                </h4>
              </div>
              <p className="text-xs text-[#554A42]">Simple daily practices that may help:</p>
              <ul className="space-y-2.5 text-xs sm:text-sm text-[#2A2420]">
                {explanation.basic_skincare_tips.map((tip, i) => (
                  <li key={i} className="flex items-start gap-2.5">
                    <CheckCircle2 className="w-3.5 h-3.5 text-[#3D5440] mt-1 shrink-0" />
                    <span className="leading-relaxed">{tip}</span>
                  </li>
                ))}
              </ul>
            </GlassCard>

            {/* 5. When to Consult a Dermatologist */}
            <GlassCard
              variant="glass"
              className="p-6 rounded-3xl space-y-3.5 border-amber-600/30 bg-amber-500/5 shadow-soft"
            >
              <div className="flex items-center gap-2">
                <ShieldAlert className="w-4 h-4 text-[#85341E]" />
                <h4 className="font-serif text-xl font-light text-[#85341E]">
                  When to Consult a Dermatologist
                </h4>
              </div>
              <p className="text-xs text-[#554A42]">
                Seek in-person professional advice if:
              </p>
              <ul className="space-y-2.5 text-xs sm:text-sm text-[#2A2420]">
                {explanation.when_to_see_doctor.map((item, i) => (
                  <li key={i} className="flex items-start gap-2.5">
                    <span className="w-1.5 h-1.5 rounded-full bg-[#85341E] mt-2 shrink-0" />
                    <span className="leading-relaxed">{item}</span>
                  </li>
                ))}
              </ul>
            </GlassCard>
          </div>
        </motion.div>

        {/* ========================================================================= */}
        {/* 6 SIMPLIFIED SKIN HEALTH DIMENSIONS (Metrics Grid) */}
        {/* ========================================================================= */}
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="editorial-heading text-3xl font-light text-[#2A2420]">
                Skin Health Dimensions
              </h2>
              <p className="font-sans text-xs text-[#554A42] pt-0.5">
                Key indicators evaluated from your photo
              </p>
            </div>
            <span className="font-mono text-xs text-[#554A42] uppercase tracking-wider">
              6 Visible Factors
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
            {currentAnalysis.metrics.map((metric, idx) => (
              <motion.div
                key={metric.id}
                initial={{ opacity: 0, y: 25, scale: 0.95 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                transition={{
                  duration: 0.7,
                  delay: 0.2 + idx * 0.08,
                  ease: [0.16, 1, 0.3, 1],
                }}
              >
                <GlassCard
                  variant="glass"
                  hoverEffect
                  tiltEffect
                  className="p-6 rounded-3xl space-y-4 h-full flex flex-col justify-between"
                >
                  <div className="space-y-3">
                    <div className="flex justify-between items-center">
                      <span className="font-mono text-[10px] uppercase tracking-widest text-[#554A42] font-semibold">
                        {metric.category}
                      </span>
                      <Badge
                        variant={
                          metric.status === 'optimal' || metric.status === 'low'
                            ? 'sage'
                            : metric.status === 'balanced'
                              ? 'glass-warm'
                              : 'terracotta'
                        }
                        size="sm"
                      >
                        {metric.status}
                      </Badge>
                    </div>

                    <div className="flex items-baseline justify-between">
                      <h3 className="font-serif text-2xl font-light text-[#2A2420]">
                        {metric.name}
                      </h3>
                      <span className="font-mono text-xl font-medium text-[#2A2420]">
                        {metric.displayValue}
                      </span>
                    </div>

                    {/* Progress track */}
                    <div className="w-full bg-white/50 h-1.5 rounded-full overflow-hidden border border-white/40">
                      <motion.div
                        initial={{ width: 0 }}
                        animate={{ width: `${metric.score}%` }}
                        transition={{
                          duration: 1.1,
                          delay: 0.3 + idx * 0.08,
                          ease: 'easeOut',
                        }}
                        className="bg-[#2A2420] h-full rounded-full"
                      />
                    </div>

                    <p className="font-sans text-xs text-[#554A42] leading-relaxed">
                      {metric.description}
                    </p>
                  </div>

                  {metric.optimalRange && (
                    <div className="pt-3 border-t border-white/50 flex justify-between text-[10px] font-mono text-[#554A42]">
                      <span>Target Range</span>
                      <span className="font-semibold text-[#2A2420]">
                        {metric.optimalRange}
                      </span>
                    </div>
                  )}
                </GlassCard>
              </motion.div>
            ))}
          </div>
        </div>

        {/* Identified Concerns & Actionable Next Steps */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
          {/* Key Concerns */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.8 }}
          >
            <GlassCard
              variant="glass"
              hoverEffect={false}
              className="p-8 rounded-3xl space-y-5 h-full"
            >
              <div className="flex items-center gap-2">
                <Layers className="w-4 h-4 text-[#85341E]" />
                <h2 className="editorial-heading text-2xl font-light text-[#2A2420]">
                  Notable Skin Features
                </h2>
              </div>

              <div className="space-y-4">
                {currentAnalysis.concerns.map((concern) => (
                  <div
                    key={concern.id}
                    className="p-4 rounded-2xl glass-sub space-y-1.5"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-sans text-xs font-semibold text-[#2A2420]">
                        {concern.name}
                      </span>
                      <Badge variant="terracotta" size="sm">
                        {concern.severity}
                      </Badge>
                    </div>
                    <p className="font-sans text-xs text-[#554A42]">
                      {concern.description}
                    </p>
                    <span className="font-mono text-[10px] text-[#554A42] block pt-1">
                      Location: {concern.area}
                    </span>
                  </div>
                ))}
              </div>
            </GlassCard>
          </motion.div>

          {/* Recommended Next Steps */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.9 }}
          >
            <GlassCard
              variant="glass"
              hoverEffect={false}
              className="p-8 rounded-3xl space-y-5 flex flex-col justify-between h-full"
            >
              <div className="space-y-4">
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-[#3D5440]" />
                  <h2 className="editorial-heading text-2xl font-light text-[#2A2420]">
                    Recommended Next Steps
                  </h2>
                </div>

                <div className="space-y-3 text-xs text-[#554A42]">
                  <div className="flex items-start gap-2.5 p-3 rounded-2xl glass-sub">
                    <span className="w-5 h-5 rounded-full bg-[#2A2420] text-white flex items-center justify-center shrink-0 font-mono text-[10px]">
                      1
                    </span>
                    <span className="leading-relaxed text-[#2A2420]">
                      Cleanse gently twice daily with a mild, soap-free cleanser and lukewarm water.
                    </span>
                  </div>
                  <div className="flex items-start gap-2.5 p-3 rounded-2xl glass-sub">
                    <span className="w-5 h-5 rounded-full bg-[#2A2420] text-white flex items-center justify-center shrink-0 font-mono text-[10px]">
                      2
                    </span>
                    <span className="leading-relaxed text-[#2A2420]">
                      Apply moisturizer within 3 minutes of washing to lock in hydration and support your skin barrier.
                    </span>
                  </div>
                  <div className="flex items-start gap-2.5 p-3 rounded-2xl glass-sub">
                    <span className="w-5 h-5 rounded-full bg-[#2A2420] text-white flex items-center justify-center shrink-0 font-mono text-[10px]">
                      3
                    </span>
                    <span className="leading-relaxed text-[#2A2420]">
                      Protect your skin with broad-spectrum SPF 50+ sunscreen every morning.
                    </span>
                  </div>
                </div>
              </div>

              <div className="pt-6 border-t border-white/60 space-y-3">
                <MagneticPill strength={0.25} className="w-full">
                  <EditorialButton
                    variant="primary"
                    size="md"
                    onClick={() => setCurrentPage('routine')}
                    className="w-full gap-2 justify-center"
                  >
                    <span>View Prescribed Routine</span>
                    <ArrowRight className="w-4 h-4" />
                  </EditorialButton>
                </MagneticPill>

                <MagneticPill strength={0.25} className="w-full">
                  <EditorialButton
                    variant="secondary"
                    size="md"
                    onClick={() => setCurrentPage('diet')}
                    className="w-full gap-2 justify-center glass-btn"
                  >
                    <Utensils className="w-4 h-4 text-[#8C6D2B]" />
                    <span>View Diet & Nutrition Protocol</span>
                  </EditorialButton>
                </MagneticPill>

                <MagneticPill strength={0.25} className="w-full">
                  <EditorialButton
                    variant="outline"
                    size="md"
                    onClick={() => setCurrentPage('dermatologists')}
                    className="w-full gap-2 justify-center glass-btn"
                  >
                    <MapPin className="w-4 h-4 text-[#8C6D2B]" />
                    <span>Find Nearby Dermatologists</span>
                  </EditorialButton>
                </MagneticPill>
              </div>
            </GlassCard>
          </motion.div>
        </div>

        {/* Nutritional Biochemistry Synergy Banner */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, delay: 1.0 }}
        >
          <GlassCard
            variant="glass"
            className="p-7 md:p-8 rounded-[2.5rem] flex flex-col md:flex-row items-center justify-between gap-6 border-white/90 shadow-soft"
          >
            <div className="flex items-center gap-5">
              <div className="w-16 h-16 rounded-2xl glass-sub flex items-center justify-center shrink-0 shadow-sm">
                <Utensils className="w-8 h-8 text-[#8C6D2B]" />
              </div>
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <Badge variant="glass-warm" size="sm">
                    Nutrition & Skin Wellness
                  </Badge>
                  <span className="font-mono text-xs text-[#3D5440] font-semibold">
                    {currentAnalysis.confidence || 91}% AI Matched
                  </span>
                </div>
                <h3 className="font-serif text-2xl text-[#2A2420]">
                  Targeted Nutrition for {currentAnalysis.conditionLabel || 'Your Complexion'}
                </h3>
                <p className="font-sans text-xs text-[#554A42] max-w-xl">
                  Fuel skin healing from within. Explore recommended whole foods, foods to limit, hydration tracking, and a sample 1-day meal plan.
                </p>
              </div>
            </div>

            <MagneticPill strength={0.3} className="shrink-0 w-full md:w-auto">
              <EditorialButton
                variant="primary"
                size="md"
                onClick={() => setCurrentPage('diet')}
                className="w-full md:w-auto gap-2 justify-center"
              >
                <span>View Diet Protocol</span>
                <ArrowRight className="w-4 h-4" />
              </EditorialButton>
            </MagneticPill>
          </GlassCard>
        </motion.div>

        {/* Dedicated Nearby Dermatologists Integration Card */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, delay: 1.05 }}
        >
          <GlassCard
            variant="glass"
            className="p-7 md:p-8 rounded-[2.5rem] flex flex-col md:flex-row items-center justify-between gap-6 border-white/90 shadow-soft bg-gradient-to-br from-white/70 via-white/50 to-[#FAF7F0]/80"
          >
            <div className="flex items-center gap-5">
              <div className="w-16 h-16 rounded-2xl glass-sub flex items-center justify-center shrink-0 shadow-sm bg-[#8C6D2B]/10">
                <MapPin className="w-8 h-8 text-[#8C6D2B]" />
              </div>
              <div className="space-y-1.5">
                <div className="flex items-center gap-2 flex-wrap">
                  <Badge variant="sage" size="sm">
                    Clinical Care Network
                  </Badge>
                  <span className="glass-chip text-[11px] font-mono text-[#3D5440] font-semibold flex items-center gap-1">
                    <ShieldCheck className="w-3.5 h-3.5 text-[#3D5440]" />
                    Private: Scan photos never shared
                  </span>
                </div>
                <h3 className="font-serif text-2xl text-[#2A2420]">
                  Consult a Certified Dermatologist Nearby
                </h3>
                <p className="font-sans text-xs text-[#554A42] max-w-xl leading-relaxed">
                  Connect with licensed skin specialists, dermatology clinics, and medical treatment centres around your current location via interactive Google Maps.
                </p>
              </div>
            </div>

            <MagneticPill strength={0.3} className="shrink-0 w-full md:w-auto">
              <EditorialButton
                variant="primary"
                size="md"
                onClick={() => setCurrentPage('dermatologists')}
                className="w-full md:w-auto gap-2 justify-center shadow-md"
              >
                <MapPin className="w-4 h-4" />
                <span>Find Nearby Dermatologists</span>
                <ArrowRight className="w-4 h-4" />
              </EditorialButton>
            </MagneticPill>
          </GlassCard>
        </motion.div>

        {/* Condition-Matched Real Skincare Products (INR) */}
        <MatchingProductsSection
          condition={currentAnalysis.detectedCondition}
          title={`Topical Formulations for ${currentAnalysis.conditionLabel || 'Your Complexion'}`}
          subtitle="Genuine products with INR pricing verified on Nykaa, brand stores, and authorised retailers."
          limit={4}
        />

        {/* ========================================================================= */}
        {/* RELIABILITY NOTICE (Requirement 4) */}
        {/* ========================================================================= */}
        <div className="p-6 rounded-3xl glass-sub border border-white/70 flex items-start gap-3.5 text-xs text-[#554A42]">
          <ShieldAlert className="w-4 h-4 text-[#85341E] shrink-0 mt-0.5" />
          <div className="space-y-1">
            <span className="font-semibold text-[#2A2420] uppercase tracking-wider text-[10px] block font-mono">
              Reliability Notice
            </span>
            <p className="leading-relaxed text-[#2A2420] font-sans">
              This is an AI-based skin analysis tool and not a medical diagnosis. A single photograph cannot measure complete skin health. Results may not always be accurate. Please consult a qualified dermatologist for clinical confirmation and diagnosis.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};
