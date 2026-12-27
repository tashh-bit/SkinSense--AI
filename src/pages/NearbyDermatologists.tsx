import React from 'react';
import { useSkinSense } from '../context/SkinSenseContext';
import { GlassCard } from '../components/ui/GlassCard';
import { Badge } from '../components/ui/Badge';
import { EditorialButton } from '../components/ui/EditorialButton';
import { Compass, ShieldCheck, ExternalLink, MapPin, ArrowLeft, Stethoscope } from 'lucide-react';

const GOOGLE_MAPS_DERM_URL = 'https://www.google.com/maps/search/?api=1&query=dermatologist+near+me';

export const NearbyDermatologists: React.FC = () => {
  const { setCurrentPage } = useSkinSense();

  return (
    <div className="min-h-screen py-10 md:py-16 px-4 sm:px-6 lg:px-12 bg-transparent text-[#2A2420]">
      <div className="max-w-4xl mx-auto space-y-10">
        {/* Top Header */}
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 pb-6 border-b border-white/60">
          <div className="space-y-3">
            <div className="flex items-center gap-2.5 flex-wrap">
              <Badge variant="glass-warm" size="sm">
                <Compass className="w-3.5 h-3.5 text-[#8C6D2B]" />
                <span className="font-mono text-xs">Medical Provider Network</span>
              </Badge>
              <span className="glass-chip text-[11px] font-mono text-[#3D5440] font-semibold flex items-center gap-1">
                <ShieldCheck className="w-3.5 h-3.5 text-[#3D5440]" />
                Strict Privacy: Scan Data Never Shared
              </span>
            </div>
            <h1 className="editorial-heading text-3xl sm:text-4xl md:text-5xl font-light text-[#2A2420]">
              Nearby Dermatologists.
            </h1>
            <p className="font-sans text-xs sm:text-sm text-[#554A42] max-w-2xl leading-relaxed">
              Find verified dermatologists, skin clinics, and dermatology specialists near your current location using Google Maps—with zero API key or data sharing required.
            </p>
          </div>

          <EditorialButton
            variant="outline"
            size="sm"
            onClick={() => setCurrentPage('results')}
            className="gap-2 glass-btn shrink-0"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>Back to Analysis</span>
          </EditorialButton>
        </div>

        {/* Main Action Card */}
        <GlassCard variant="strong" className="p-8 sm:p-12 rounded-[2.5rem] border border-white/85 shadow-soft text-center space-y-6">
          <div className="w-16 h-16 rounded-full glass-sub border border-white/90 flex items-center justify-center mx-auto text-[#8C6D2B]">
            <MapPin className="w-7 h-7" />
          </div>

          <div className="space-y-2 max-w-xl mx-auto">
            <h2 className="font-serif text-2xl sm:text-3xl font-light text-[#2A2420]">
              Search Dermatologists Around You
            </h2>
            <p className="font-sans text-xs sm:text-sm text-[#554A42] leading-relaxed">
              Open Google Maps in a new tab to view live ratings, clinic hours, directions, and phone numbers for dermatologists near you. Your SkinSense AI photos and results are never shared.
            </p>
          </div>

          <div className="pt-2 flex flex-col sm:flex-row items-center justify-center gap-3">
            <a
              href={GOOGLE_MAPS_DERM_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center justify-center gap-2.5 px-7 py-3.5 rounded-full bg-[#2A2420] hover:bg-[#3D352F] text-[#FAF7F0] text-sm font-medium shadow-md hover:shadow-lg transition-all"
            >
              <MapPin className="w-4 h-4 text-[#E5CA8F]" />
              <span>Find Nearby Dermatologists on Google Maps</span>
              <ExternalLink className="w-4 h-4 opacity-80" />
            </a>
          </div>

          <div className="pt-4 border-t border-black/5 flex items-center justify-center gap-2 text-[11px] font-sans text-[#554A42]">
            <Stethoscope className="w-3.5 h-3.5 text-[#85341E] shrink-0" />
            <span>
              SkinSense AI is not a medical diagnosis tool. Always consult a qualified dermatologist for clinical evaluation.
            </span>
          </div>
        </GlassCard>
      </div>
    </div>
  );
};
