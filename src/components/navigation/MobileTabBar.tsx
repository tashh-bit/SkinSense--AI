import React from 'react';
import { motion } from 'framer-motion';
import { useSkinSense } from '../../context/SkinSenseContext';
import { Page } from '../../types';
import {
  Home as HomeIcon,
  Camera,
  Activity,
  Clock,
  Sparkles,
} from 'lucide-react';

interface TabItem {
  id: Page;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  isPrimary?: boolean;
}

const TABS: TabItem[] = [
  { id: 'home', label: 'Home', icon: HomeIcon },
  { id: 'skin', label: 'Health', icon: Activity },
  { id: 'analyze', label: 'Scan', icon: Camera, isPrimary: true },
  { id: 'history', label: 'History', icon: Clock },
  { id: 'routine', label: 'Routine', icon: Sparkles },
];

export const MobileTabBar: React.FC = () => {
  const { currentPage, setCurrentPage } = useSkinSense();

  return (
    <nav
      aria-label="Mobile Navigation"
      className="md:hidden fixed bottom-0 left-0 right-0 z-50 bg-[#FAF7F0]/92 backdrop-blur-2xl border-t border-white/80 shadow-[0_-8px_24px_rgba(42,36,32,0.08)] px-3 pt-2 pb-[max(0.5rem,env(safe-area-inset-bottom))]"
    >
      <div className="max-w-md mx-auto flex items-center justify-around">
        {TABS.map((tab) => {
          const isActive = currentPage === tab.id;
          const Icon = tab.icon;

          if (tab.isPrimary) {
            return (
              <button
                key={tab.id}
                onClick={() => setCurrentPage(tab.id)}
                className="relative -top-4 flex flex-col items-center group focus:outline-none"
                aria-label={tab.label}
              >
                <motion.div
                  whileTap={{ scale: 0.92 }}
                  whileHover={{ scale: 1.05 }}
                  className={`w-14 h-14 rounded-full flex items-center justify-center shadow-xl border-2 border-white transition-all ${
                    isActive
                      ? 'bg-[#8C6D2B] text-white shadow-[#8C6D2B]/30'
                      : 'bg-[#2A2420] text-[#FAF7F0] hover:bg-[#3D352F]'
                  }`}
                >
                  <Icon className="w-6 h-6" />
                </motion.div>
                <span
                  className={`text-[10px] font-mono tracking-tight mt-1 ${
                    isActive ? 'text-[#8C6D2B] font-semibold' : 'text-[#554A42]'
                  }`}
                >
                  {tab.label}
                </span>
              </button>
            );
          }

          return (
            <button
              key={tab.id}
              onClick={() => setCurrentPage(tab.id)}
              className="flex-1 py-1 flex flex-col items-center justify-center relative group focus:outline-none min-h-[44px]"
              aria-label={tab.label}
            >
              <div
                className={`p-1.5 rounded-xl transition-all ${
                  isActive ? 'bg-[#2A2420]/10 text-[#2A2420]' : 'text-[#7D7166] group-hover:text-[#2A2420]'
                }`}
              >
                <Icon className={`w-5 h-5 ${isActive ? 'stroke-[2.5]' : 'stroke-[1.8]'}`} />
              </div>
              <span
                className={`text-[10px] font-sans transition-colors ${
                  isActive
                    ? 'font-semibold text-[#2A2420]'
                    : 'font-normal text-[#7D7166] group-hover:text-[#2A2420]'
                }`}
              >
                {tab.label}
              </span>

              {isActive && (
                <motion.div
                  layoutId="activeTabIndicator"
                  className="w-1 h-1 rounded-full bg-[#8C6D2B] absolute bottom-0.5"
                  transition={{ type: 'spring', stiffness: 380, damping: 30 }}
                />
              )}
            </button>
          );
        })}
      </div>
    </nav>
  );
};

