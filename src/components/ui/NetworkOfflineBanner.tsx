import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { WifiOff, RefreshCw } from 'lucide-react';

interface NetworkOfflineBannerProps {
  isOffline: boolean;
  onRetry?: () => void;
}

export const NetworkOfflineBanner: React.FC<NetworkOfflineBannerProps> = ({
  isOffline,
  onRetry,
}) => {
  return (
    <AnimatePresence>
      {isOffline && (
        <motion.aside
          initial={{ y: -50, opacity: 0 }}
          animate={{ y: 0, opacity: 1 }}
          exit={{ y: -50, opacity: 0 }}
          transition={{ duration: 0.3 }}
          className="fixed top-0 left-0 right-0 z-50 bg-[#85341E] text-white px-4 py-2 text-center text-xs font-sans shadow-md safe-top flex items-center justify-center gap-2"
        >
          <WifiOff className="w-3.5 h-3.5 shrink-0" />
          <span>You are currently offline. Check your mobile internet connection.</span>
          {onRetry && (
            <button
              onClick={onRetry}
              className="ml-2 inline-flex items-center gap-1 underline font-mono text-[11px] hover:opacity-80"
            >
              <RefreshCw className="w-3 h-3" />
              <span>Retry</span>
            </button>
          )}
        </motion.aside>
      )}
    </AnimatePresence>
  );
};

