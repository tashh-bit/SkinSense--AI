import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useSkinSense } from '../../context/SkinSenseContext';
import { Menu, X, Sparkles, LogOut } from 'lucide-react';

interface NavbarProps {
  embeddedInHero?: boolean;
}

export const Navbar: React.FC<NavbarProps> = ({ embeddedInHero = false }) => {
  const { setCurrentPage, user, logout } = useSkinSense();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const navLinks = [
    { label: 'Explore', action: () => setCurrentPage('home') },
    { label: 'Your Skin', action: () => setCurrentPage('skin') },
    { label: 'Conditions', action: () => setCurrentPage('results') },
    { label: 'AI Guidance', action: () => setCurrentPage('routine') },
    { label: 'Dermatologists', action: () => setCurrentPage('dermatologists') },
    { label: 'Products', action: () => setCurrentPage('products') },
    { label: 'Diet & Nutrition', action: () => setCurrentPage('diet') },
  ];

  return (
    <>
      <header
        className={`w-full z-40 transition-all duration-300 ${
          embeddedInHero
            ? 'pt-2 pb-6'
            : 'sticky top-3 px-4 sm:px-6 lg:px-12 py-1'
        }`}
      >
        <div
          className={`mx-auto flex flex-col md:flex-row md:items-center justify-between gap-4 transition-all duration-300 ${
            embeddedInHero
              ? 'w-full'
              : 'max-w-7xl glass-strong px-6 py-3 rounded-full'
          }`}
        >
          {/* Left: Brand Logo */}
          <div className="flex flex-col sm:flex-row sm:items-center gap-3">
            <button
              onClick={() => setCurrentPage('home')}
              className="flex items-center gap-2 group text-left focus:outline-none"
            >
              <span className="font-serif text-2xl sm:text-[1.7rem] tracking-tight text-[#2A2420] font-medium group-hover:opacity-85 transition-opacity">
                SkinSense
              </span>
              <span className="font-mono text-[9px] uppercase tracking-widest px-2 py-0.5 rounded-full bg-[#2A2420] text-[#FAF7F0] shadow-sm">
                AI
              </span>
            </button>
          </div>

          {/* Centered Navigation Links with animated underline */}
          <nav className="hidden lg:flex items-center gap-6 xl:gap-8">
            {navLinks.map((item) => (
              <button
                key={item.label}
                onClick={item.action}
                className="relative py-1 text-xs font-sans font-medium tracking-wide text-[#554A42] hover:text-[#2A2420] transition-colors group focus:outline-none"
              >
                <span>{item.label}</span>
                <span className="absolute bottom-0 left-0 w-0 h-[1.5px] bg-[#2A2420] rounded-full transition-all duration-300 group-hover:w-full" />
              </button>
            ))}
          </nav>

          {/* Right Action Buttons */}
          <div className="hidden sm:flex items-center gap-2.5">

            {user ? (
              <div className="flex items-center gap-2">
                <button
                  onClick={() => setCurrentPage('skin')}
                  title="Your Skin Dashboard"
                  className="glass-chip py-1 px-2.5 flex items-center gap-1.5 border border-white/60 hover:bg-white/40 transition-colors cursor-pointer"
                >
                  {user.picture ? (
                    <img
                      src={user.picture}
                      alt={user.name}
                      referrerPolicy="no-referrer"
                      className="w-5 h-5 rounded-full object-cover border border-white/60"
                    />
                  ) : (
                    <div className="w-5 h-5 rounded-full bg-[#E5CA8F]/40 text-[#2A2420] text-[10px] font-bold flex items-center justify-center">
                      {user.name ? user.name[0].toUpperCase() : 'U'}
                    </div>
                  )}
                  <span className="text-xs font-medium text-[#2A2420] max-w-[100px] truncate">
                    {user.name.split(' ')[0]}
                  </span>
                </button>
                <button
                  onClick={logout}
                  title="Sign out"
                  className="p-2 rounded-full glass hover:bg-white/40 text-[#554A42] hover:text-[#934029] transition-colors"
                >
                  <LogOut className="w-3.5 h-3.5" />
                </button>
              </div>
            ) : (
              <button
                onClick={() => setCurrentPage('login')}
                className="glass-btn text-xs font-sans font-medium px-4 py-2 hover:bg-white/50"
              >
                Sign In
              </button>
            )}

            {/* Dark filled "Try the App" Button */}
            <button
              onClick={() => setCurrentPage('analyze')}
              className="group text-xs font-sans font-medium px-4 py-2 rounded-full bg-[#2A2420] hover:bg-[#3D352F] text-[#FAF7F0] shadow-md hover:shadow-lg transition-all duration-200 flex items-center gap-1.5"
            >
              <Sparkles className="w-3 h-3 text-[#E5CA8F] group-hover:rotate-12 transition-transform" />
              <span>Analyze Skin</span>
            </button>
          </div>

          {/* Mobile Menu Toggle */}
          <div className="flex sm:hidden items-center justify-between pt-1">
            <button
              onClick={() => setCurrentPage('analyze')}
              className="text-xs bg-[#2A2420] text-white px-3.5 py-1.5 rounded-full font-medium"
            >
              Analyze Skin
            </button>

            <button
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              className="p-1.5 rounded-full hover:bg-black/5 text-[#2A2420]"
              aria-label="Toggle navigation"
            >
              {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>

        {/* Mobile Dropdown */}
        <AnimatePresence>
          {mobileMenuOpen && (
            <motion.div
              initial={{ opacity: 0, y: -10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              className="mt-3 sm:hidden p-4 rounded-3xl glass-strong shadow-xl border border-white/80 flex flex-col gap-2"
            >
              {user && (
                <div className="px-4 py-2 mb-1 flex items-center justify-between border-b border-white/60">
                  <div className="flex items-center gap-2">
                    {user.picture ? (
                      <img
                        src={user.picture}
                        alt={user.name}
                        referrerPolicy="no-referrer"
                        className="w-5 h-5 rounded-full object-cover border border-white/60"
                      />
                    ) : (
                      <div className="w-5 h-5 rounded-full bg-[#E5CA8F]/40 text-[#2A2420] text-[10px] font-bold flex items-center justify-center">
                        {user.name ? user.name[0].toUpperCase() : 'U'}
                      </div>
                    )}
                    <span className="text-xs font-medium text-[#2A2420]">
                      Signed in as <strong>{user.name}</strong>
                    </span>
                  </div>
                  <button
                    onClick={() => {
                      logout();
                      setMobileMenuOpen(false);
                    }}
                    className="text-xs text-[#934029] font-medium"
                  >
                    Logout
                  </button>
                </div>
              )}
              {navLinks.map((item) => (
                <button
                  key={item.label}
                  onClick={() => {
                    item.action();
                    setMobileMenuOpen(false);
                  }}
                  className="px-4 py-2 rounded-xl text-left text-sm font-medium text-[#554A42] hover:text-[#2A2420] hover:bg-white/40 transition-colors"
                >
                  {item.label}
                </button>
              ))}
              <div className="pt-2 border-t border-white/60 flex gap-2">
                {!user && (
                  <button
                    onClick={() => {
                      setCurrentPage('login');
                      setMobileMenuOpen(false);
                    }}
                    className="flex-1 py-2 text-xs glass-btn font-medium text-center"
                  >
                    Sign In
                  </button>
                )}
                <button
                  onClick={() => {
                    setCurrentPage('analyze');
                    setMobileMenuOpen(false);
                  }}
                  className="flex-1 py-2 text-xs bg-[#2A2420] text-white rounded-full font-medium text-center shadow-md"
                >
                  Analyze
                </button>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </header>
    </>
  );
};
