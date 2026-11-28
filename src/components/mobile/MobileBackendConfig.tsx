import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  getCachedBaseUrl,
  setCustomBaseUrl,
  checkBackendConnection,
  getDefaultBaseUrl,
} from '../../lib/apiConfig';
import { Capacitor } from '@capacitor/core';
import { Server, CheckCircle2, AlertCircle, RefreshCw, Settings, ChevronDown, ChevronUp } from 'lucide-react';
import { GlassCard } from '../ui/GlassCard';
import { EditorialButton } from '../ui/EditorialButton';
import { Badge } from '../ui/Badge';

export const MobileBackendConfig: React.FC = () => {
  const [isOpen, setIsOpen] = useState(false);
  const [backendUrl, setBackendUrlState] = useState('');
  const [testResult, setTestResult] = useState<{
    tested: boolean;
    ok: boolean;
    message?: string;
  }>({ tested: false, ok: false });
  const [isTesting, setIsTesting] = useState(false);

  useEffect(() => {
    const current = getCachedBaseUrl() || getDefaultBaseUrl();
    setBackendUrlState(current);
  }, []);

  const handleTest = async () => {
    setIsTesting(true);
    setTestResult({ tested: false, ok: false });
    const res = await checkBackendConnection();
    setIsTesting(false);
    setTestResult({
      tested: true,
      ok: res.ok,
      message: res.ok
        ? `Connected (Model: ${res.status})`
        : `Offline: ${res.message || 'Cannot reach server'}`,
    });
  };

  const handleSave = async () => {
    await setCustomBaseUrl(backendUrl);
    await handleTest();
  };

  const handleReset = async () => {
    const defaultUrl = getDefaultBaseUrl();
    setBackendUrlState(defaultUrl);
    await setCustomBaseUrl(defaultUrl);
    await handleTest();
  };

  const isNative = Capacitor.isNativePlatform();

  return (
    <div className="pt-4">
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="w-full p-4 rounded-2xl glass-sub flex items-center justify-between text-xs text-[#554A42] hover:text-[#2A2420] transition-colors"
      >
        <div className="flex items-center gap-2.5">
          <Server className="w-4 h-4 text-[#8C6D2B]" />
          <span className="font-medium">Backend & Inference Connection</span>
          {isNative && (
            <Badge variant="glass-warm" size="sm">
              {Capacitor.getPlatform().toUpperCase()}
            </Badge>
          )}
        </div>
        {isOpen ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
      </button>

      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            className="overflow-hidden"
          >
            <div className="mt-3 p-5 rounded-2xl glass border border-white/80 space-y-4">
              <div className="space-y-1">
                <span className="font-mono text-[10px] uppercase tracking-wider text-[#7D7166]">
                  API Base Endpoint
                </span>
                <p className="text-xs text-[#554A42] leading-relaxed">
                  In Android emulator, host loopback is <code className="bg-white/60 px-1 py-0.5 rounded font-mono text-[11px]">http://10.0.2.2:8000</code>. On physical mobile phones, specify your computer’s local WiFi IP (e.g. <code className="bg-white/60 px-1 py-0.5 rounded font-mono text-[11px]">http://192.168.1.50:8000</code>).
                </p>
              </div>

              <div className="flex flex-col sm:flex-row gap-2">
                <input
                  type="text"
                  value={backendUrl}
                  onChange={(e) => setBackendUrlState(e.target.value)}
                  placeholder="e.g. http://10.0.2.2:8000"
                  className="flex-1 px-3.5 py-2 rounded-xl glass-input text-xs font-mono text-[#2A2420] focus:outline-none focus:ring-2 focus:ring-[#8C6D2B]/40"
                />
                <div className="flex gap-2">
                  <EditorialButton
                    variant="primary"
                    size="sm"
                    onClick={handleSave}
                    disabled={isTesting}
                    className="text-xs py-2 px-3"
                  >
                    Save
                  </EditorialButton>
                  <EditorialButton
                    variant="secondary"
                    size="sm"
                    onClick={handleTest}
                    disabled={isTesting}
                    className="text-xs py-2 px-3 gap-1.5"
                  >
                    <RefreshCw className={`w-3 h-3 ${isTesting ? 'animate-spin' : ''}`} />
                    <span>Test</span>
                  </EditorialButton>
                  <button
                    onClick={handleReset}
                    className="px-2.5 py-2 text-[11px] font-mono text-[#7D7166] hover:text-[#2A2420] underline"
                  >
                    Reset
                  </button>
                </div>
              </div>

              {testResult.tested && (
                <div
                  className={`p-3 rounded-xl flex items-center gap-2 text-xs font-mono ${
                    testResult.ok
                      ? 'bg-[#EEF3EE] text-[#3D5440] border border-[#C5D8C8]'
                      : 'bg-[#FDF2F0] text-[#934029] border border-[#F5C6CB]'
                  }`}
                >
                  {testResult.ok ? (
                    <CheckCircle2 className="w-4 h-4 shrink-0 text-[#3D5440]" />
                  ) : (
                    <AlertCircle className="w-4 h-4 shrink-0 text-[#934029]" />
                  )}
                  <span>{testResult.message}</span>
                </div>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};

