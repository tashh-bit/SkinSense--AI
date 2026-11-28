import React from 'react';
import { Hero } from '../components/hero/Hero';
import { SkinIntelligenceSection } from '../components/editorial/SkinIntelligenceSection';
import { ProfilePreviewSection } from '../components/editorial/ProfilePreviewSection';
import { PersonalizedCareSection } from '../components/editorial/PersonalizedCareSection';
import { JourneySection } from '../components/editorial/JourneySection';
import { AboutSection } from '../components/editorial/AboutSection';
import { FinalCtaSection } from '../components/editorial/FinalCtaSection';

export const Home: React.FC = () => {
  return (
    <div className="w-full">
      <Hero />
      <SkinIntelligenceSection />
      <ProfilePreviewSection />
      <PersonalizedCareSection />
      <JourneySection />
      <AboutSection />
      <FinalCtaSection />
    </div>
  );
};
