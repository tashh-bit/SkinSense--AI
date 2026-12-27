import React from 'react';
import { useSkinSense } from '../context/SkinSenseContext';
import { GlassCard } from '../components/ui/GlassCard';
import { Badge } from '../components/ui/Badge';
import { EditorialButton } from '../components/ui/EditorialButton';
import { ShieldCheck, Lock, EyeOff, Stethoscope, Database, ArrowLeft } from 'lucide-react';

export const PrivacyPolicy: React.FC = () => {
  const { setCurrentPage } = useSkinSense();

  return (
    <div className="min-h-screen py-10 md:py-16 px-4 sm:px-6 lg:px-12 bg-transparent text-[#2A2420]">
      <div className="max-w-4xl mx-auto space-y-10">
        <div className="space-y-4">
          <Badge variant="glass-warm" size="sm">
            <ShieldCheck className="w-3.5 h-3.5 text-[#3D5440]" />
            <span>Privacy & Clinical Notice</span>
          </Badge>
          <h1 className="editorial-heading text-4xl sm:text-5xl font-light text-[#2A2420]">
            Privacy Policy & Photo Handling.
          </h1>
          <p className="font-sans text-sm sm:text-base text-[#554A42] leading-relaxed">
            SkinSense AI is built with strict privacy-by-design safeguards so your facial photographs remain private and under your control.
          </p>
        </div>

        <GlassCard variant="strong" className="p-6 sm:p-8 rounded-[28px] border border-[#85341E]/25 bg-[#FBF4EF]/70 space-y-3">
          <div className="flex items-center gap-2.5 text-[#85341E]">
            <Stethoscope className="w-5 h-5 shrink-0" />
            <h2 className="font-serif text-xl font-normal">
              Important Medical Disclaimer
            </h2>
          </div>
          <p className="font-sans text-xs sm:text-sm text-[#554A42] leading-relaxed">
            SkinSense AI is an informational cosmetic and skin-wellness screening tool. <strong>Results are not a medical diagnosis</strong>, and a single photograph cannot measure complete skin health. Always consult a qualified dermatologist or healthcare professional for diagnosis or medical treatment.
          </p>
        </GlassCard>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <GlassCard variant="glass" className="p-6 sm:p-7 rounded-3xl space-y-3">
            <div className="w-10 h-10 rounded-2xl glass-sub flex items-center justify-center">
              <EyeOff className="w-5 h-5 text-[#3D5440]" />
            </div>
            <h3 className="font-serif text-xl font-normal text-[#2A2420]">
              Where Photos Are Processed & Stored
            </h3>
            <p className="font-sans text-xs sm:text-sm text-[#554A42] leading-relaxed">
              Uploaded or captured photos are transmitted over HTTPS and decoded strictly in volatile server memory (RAM) for analysis. <strong>Zero image files are written to server disk or cloud storage</strong>, and photos are discarded immediately once your results are returned.
            </p>
          </GlassCard>

          <GlassCard variant="glass" className="p-6 sm:p-7 rounded-3xl space-y-3">
            <div className="w-10 h-10 rounded-2xl glass-sub flex items-center justify-center">
              <Lock className="w-5 h-5 text-[#8C6D2B]" />
            </div>
            <h3 className="font-serif text-xl font-normal text-[#2A2420]">
              Automatic Metadata Removal
            </h3>
            <p className="font-sans text-xs sm:text-sm text-[#554A42] leading-relaxed">
              Before AI inference runs, our backend re-allocates raw RGB pixel buffers to strip all EXIF metadata—including GPS coordinates, device model, and timestamps—protecting your location and device identity.
            </p>
          </GlassCard>

          <GlassCard variant="glass" className="p-6 sm:p-7 rounded-3xl space-y-3">
            <div className="w-10 h-10 rounded-2xl glass-sub flex items-center justify-center">
              <Database className="w-5 h-5 text-[#3D5440]" />
            </div>
            <h3 className="font-serif text-xl font-normal text-[#2A2420]">
              Account & Scan History Retention
            </h3>
            <p className="font-sans text-xs sm:text-sm text-[#554A42] leading-relaxed">
              If you create an account or sign in with Google, your name, email, and numeric skin telemetry (health score, detected concerns, and routine suggestions—without your facial photographs) are saved in our encrypted PostgreSQL database so you can view your history across devices.
            </p>
          </GlassCard>

          <GlassCard variant="glass" className="p-6 sm:p-7 rounded-3xl space-y-3">
            <div className="w-10 h-10 rounded-2xl glass-sub flex items-center justify-center">
              <ShieldCheck className="w-5 h-5 text-[#8C6D2B]" />
            </div>
            <h3 className="font-serif text-xl font-normal text-[#2A2420]">
              Clinic Search & Third-Party APIs
            </h3>
            <p className="font-sans text-xs sm:text-sm text-[#554A42] leading-relaxed">
              When using Nearby Dermatologists, your location coordinates are used solely to find nearby clinics via OpenStreetMap or Google Places. Your skin photos and analysis results are never shared with any clinic or third party.
            </p>
          </GlassCard>
        </div>

        <div className="pt-2">
          <EditorialButton
            variant="outline"
            size="md"
            onClick={() => setCurrentPage('home')}
            className="gap-2 glass-btn"
          >
            <ArrowLeft className="w-4 h-4" />
            <span>Back to Home</span>
          </EditorialButton>
        </div>
      </div>
    </div>
  );
};
