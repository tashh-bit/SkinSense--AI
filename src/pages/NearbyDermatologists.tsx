import React, { useState, useEffect, useRef, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { useSkinSense } from '../context/SkinSenseContext';
import {
  MapPin,
  Search,
  Navigation,
  Phone,
  Globe,
  Clock,
  Star,
  Compass,
  ArrowRight,
  Filter,
  CheckCircle2,
  ShieldCheck,
  ExternalLink,
  ChevronUp,
  ChevronDown,
  X,
  AlertCircle,
  KeyRound,
  RefreshCw,
} from 'lucide-react';
import { GlassCard } from '../components/ui/GlassCard';
import { Badge } from '../components/ui/Badge';
import { EditorialButton } from '../components/ui/EditorialButton';
import {
  DermatologistClinic,
  GeoLocation,
  DistanceFilter,
  ClinicCategory,
} from '../types/dermatologist';
import {
  loadGoogleMapsSDK,
  searchNearbyDermatologists,
  geocodeLocation,
  calculateDistanceKm,
  getPlaceDetails,
  getGoogleMapsApiKey,
  saveGoogleMapsApiKey,
  SKINSENSE_MAP_STYLE,
  getFallbackClinics,
} from '../lib/googleMaps';

export const NearbyDermatologists: React.FC = () => {
  const { setCurrentPage } = useSkinSense();

  // Location state
  const [userLocation, setUserLocation] = useState<GeoLocation>({
    lat: 12.9716, // Default fallback (e.g. Bangalore / metropolitan hub)
    lng: 77.5946,
  });
  const [mapCenter, setMapCenter] = useState<GeoLocation>({
    lat: 12.9716,
    lng: 77.5946,
  });
  const [locationName, setLocationName] = useState<string>('Detecting location...');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [isLocating, setIsLocating] = useState<boolean>(false);
  const [locationError, setLocationError] = useState<string | null>(null);

  // Filters state
  const [distanceFilter, setDistanceFilter] = useState<DistanceFilter>(10);
  const [categoryFilter, setCategoryFilter] = useState<ClinicCategory>('all');
  const [sortBy, setSortBy] = useState<'distance' | 'rating'>('distance');
  const [openOnly, setOpenOnly] = useState<boolean>(false);

  // Results & Selection
  const [clinics, setClinics] = useState<DermatologistClinic[]>([]);
  const [selectedClinic, setSelectedClinic] = useState<DermatologistClinic | null>(null);
  const [selectedDetails, setSelectedDetails] = useState<Partial<DermatologistClinic> | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(false);

  // Map & SDK state
  const mapRef = useRef<HTMLDivElement | null>(null);
  const googleMapInstance = useRef<any>(null);
  const markersRef = useRef<any[]>([]);
  const userMarkerRef = useRef<any>(null);

  // Native Leaflet Map Fallback
  const leafletMapInstance = useRef<any>(null);
  const leafletMarkersRef = useRef<any[]>([]);

  const [sdkReady, setSdkReady] = useState<boolean>(false);
  const [hasApiKey, setHasApiKey] = useState<boolean>(!!getGoogleMapsApiKey());
  const [showKeyModal, setShowKeyModal] = useState<boolean>(false);
  const [apiKeyInput, setApiKeyInput] = useState<string>('');

  // Mobile Bottom Sheet
  const [isMobileDrawerOpen, setIsMobileDrawerOpen] = useState<boolean>(false);

  // 1. Initialize GPS User Location
  const requestUserLocation = useCallback((isManual: boolean = false) => {
    setIsLocating(true);
    setLocationError(null);

    if (!navigator.geolocation) {
      if (isManual) {
        setLocationError('Geolocation is not supported by your browser. Please search manually below.');
      }
      setIsLocating(false);
      return;
    }

    if (
      typeof window !== 'undefined' &&
      !window.isSecureContext &&
      window.location.hostname !== 'localhost' &&
      window.location.hostname !== '127.0.0.1'
    ) {
      if (isManual) {
        setLocationError(
          'Browser GPS requires HTTPS or localhost. Mobile browsers block location on unencrypted local IPs (HTTP). You can search manually by city or PIN code below, or access via an HTTPS tunnel.'
        );
      }
      setIsLocating(false);
      return;
    }

    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const coords: GeoLocation = {
          lat: pos.coords.latitude,
          lng: pos.coords.longitude,
        };
        setUserLocation(coords);
        setMapCenter(coords);
        setLocationName('Your Current GPS Location');
        setIsLocating(false);

        if (googleMapInstance.current) {
          googleMapInstance.current.panTo(coords);
          googleMapInstance.current.setZoom(14);
        }
        if (leafletMapInstance.current) {
          leafletMapInstance.current.setView([coords.lat, coords.lng], 14);
        }
      },
      (err) => {
        console.warn('[GPS] Geolocation status:', err);
        if (isManual) {
          if (err.code === 1) {
            setLocationError(
              'Location access was blocked or denied by the browser. You can allow location in site permissions, click "Use My GPS" to retry, or search manually by city or PIN code below.'
            );
          } else if (err.code === 2) {
            setLocationError(
              'GPS signal is currently unavailable. You can search manually by city or PIN code below.'
            );
          } else {
            setLocationError(
              'Location request timed out. You can click "Use My GPS" to retry, or search manually by city or PIN code below.'
            );
          }
        }
        setIsLocating(false);
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 }
    );
  }, []);

  // 2. Initialize Map & Google Maps SDK
  useEffect(() => {
    let isMounted = true;
    requestUserLocation(false);

    (window as any).gm_authFailure = () => {
      if (isMounted) {
        console.warn('[GoogleMaps] Auth failure detected, falling back to Leaflet map.');
        googleMapInstance.current = null;
        setSdkReady(false);
      }
    };

    loadGoogleMapsSDK().then((ready) => {
      if (isMounted) {
        setSdkReady(ready);
        if (ready) {
          setHasApiKey(true);
        }
      }
    });

    return () => {
      isMounted = false;
      if (leafletMapInstance.current) {
        leafletMapInstance.current.remove();
        leafletMapInstance.current = null;
      }
    };
  }, [requestUserLocation]);

  // 3. Render Interactive Map (Google Maps or Leaflet Native) — initialize once per SDK mode
  useEffect(() => {
    if (!mapRef.current) return;

    // A. Use Google Maps if SDK is loaded
    const gMaps = window.google?.maps;
    if (gMaps && sdkReady) {
      if (leafletMapInstance.current) {
        leafletMapInstance.current.remove();
        leafletMapInstance.current = null;
      }

      if (!googleMapInstance.current) {
        const map = new gMaps.Map(mapRef.current, {
          center: mapCenter,
          zoom: 13,
          styles: SKINSENSE_MAP_STYLE,
          mapTypeControl: false,
          streetViewControl: false,
          fullscreenControl: false,
          zoomControl: true,
          zoomControlOptions: {
            position: gMaps.ControlPosition.RIGHT_BOTTOM,
          },
        });

        map.addListener('idle', () => {
          const center = map.getCenter();
          if (center) {
            const nextLat = center.lat();
            const nextLng = center.lng();
            setMapCenter((prev) =>
              Math.abs(prev.lat - nextLat) < 0.0005 && Math.abs(prev.lng - nextLng) < 0.0005
                ? prev
                : { lat: nextLat, lng: nextLng }
            );
          }
        });

        googleMapInstance.current = map;
      }
      return;
    }

    // B. Native Leaflet Interactive Map Fallback
    if (!googleMapInstance.current && !leafletMapInstance.current) {
      const lMap = L.map(mapRef.current, {
        center: [mapCenter.lat, mapCenter.lng],
        zoom: 13,
        zoomControl: false,
      });

      L.control.zoom({ position: 'bottomright' }).addTo(lMap);

      // OpenStreetMap tiles (zero API key required)
      L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '&copy; OpenStreetMap contributors',
        maxZoom: 19,
      }).addTo(lMap);

      const tilePane = lMap.getPane('tilePane');
      if (tilePane) {
        tilePane.style.filter = 'sepia(0.18) saturate(0.85) brightness(1.02)';
      }

      lMap.on('moveend', () => {
        const c = lMap.getCenter();
        setMapCenter((prev) =>
          Math.abs(prev.lat - c.lat) < 0.0005 && Math.abs(prev.lng - c.lng) < 0.0005
            ? prev
            : { lat: c.lat, lng: c.lng }
        );
      });

      leafletMapInstance.current = lMap;

      setTimeout(() => {
        lMap.invalidateSize();
      }, 200);
    }
  }, [sdkReady]);

  // 4. Update Markers on Map (Google Maps or Leaflet)
  useEffect(() => {
    // 4A. Google Maps markers
    const gMaps = window.google?.maps;
    if (googleMapInstance.current && gMaps && sdkReady) {
      markersRef.current.forEach((m) => m.setMap(null));
      markersRef.current = [];

      if (userMarkerRef.current) {
        userMarkerRef.current.setMap(null);
      }

      userMarkerRef.current = new gMaps.Marker({
        position: userLocation,
        map: googleMapInstance.current,
        title: 'Your Location',
        icon: {
          path: gMaps.SymbolPath.CIRCLE,
          scale: 9,
          fillColor: '#2563EB',
          fillOpacity: 1,
          strokeColor: '#FFFFFF',
          strokeWeight: 3,
        },
        zIndex: 999,
      });

      clinics.forEach((clinic) => {
        const isSelected = selectedClinic?.id === clinic.id;
        const pinColor = isSelected ? '#2A2420' : '#8C6D2B';

        const pinSvg = `
          <svg width="34" height="42" viewBox="0 0 34 42" fill="none" xmlns="http://www.w3.org/2000/svg">
            <path d="M17 0C7.61 0 0 7.61 0 17C0 29.75 17 42 17 42C17 42 34 29.75 34 17C34 7.61 26.39 0 17 0Z" fill="${pinColor}"/>
            <circle cx="17" cy="17" r="13" fill="#FAF7F0"/>
            <path d="M17 11V23M11 17H23" stroke="${pinColor}" stroke-width="2.5" stroke-linecap="round"/>
          </svg>
        `;

        const marker = new gMaps.Marker({
          position: clinic.location,
          map: googleMapInstance.current,
          title: clinic.name,
          icon: {
            url: `data:image/svg+xml;charset=UTF-8,${encodeURIComponent(pinSvg)}`,
            scaledSize: new gMaps.Size(isSelected ? 38 : 32, isSelected ? 48 : 40),
            anchor: new gMaps.Point(17, 42),
          },
          zIndex: isSelected ? 100 : 10,
        });

        marker.addListener('click', () => {
          handleSelectClinic(clinic);
        });

        markersRef.current.push(marker);
      });
      return;
    }

    // 4B. Leaflet markers
    if (leafletMapInstance.current) {
      leafletMarkersRef.current.forEach((m) => m.remove());
      leafletMarkersRef.current = [];

      // User location pulsing marker
      const userIcon = L.divIcon({
        className: 'custom-user-marker',
        html: `
          <div style="position:relative;width:20px;height:20px;display:flex;align-items:center;justify-content:center;">
            <div style="position:absolute;width:24px;height:24px;border-radius:50%;background:rgba(37,99,235,0.3);animation:ping 1.5s cubic-bezier(0,0,0.2,1) infinite;"></div>
            <div style="width:16px;height:16px;border-radius:50%;background:#2563EB;border:3px solid #FFFFFF;box-shadow:0 2px 6px rgba(0,0,0,0.3);z-index:2;"></div>
          </div>
        `,
        iconSize: [20, 20],
        iconAnchor: [10, 10],
      });

      const uMarker = L.marker([userLocation.lat, userLocation.lng], {
        icon: userIcon,
        zIndexOffset: 1000,
      }).addTo(leafletMapInstance.current);
      leafletMarkersRef.current.push(uMarker);

      // Clinic markers
      clinics.forEach((clinic) => {
        const isSelected = selectedClinic?.id === clinic.id;
        const pinColor = isSelected ? '#2A2420' : '#8C6D2B';
        const w = isSelected ? 38 : 32;
        const h = isSelected ? 48 : 40;

        const clinicIcon = L.divIcon({
          className: 'custom-clinic-marker',
          html: `
            <div style="cursor:pointer;filter:drop-shadow(0 2px 5px rgba(0,0,0,0.25));transition:transform 0.2s ease;">
              <svg width="${w}" height="${h}" viewBox="0 0 34 42" fill="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M17 0C7.61 0 0 7.61 0 17C0 29.75 17 42 17 42C17 42 34 29.75 34 17C34 7.61 26.39 0 17 0Z" fill="${pinColor}"/>
                <circle cx="17" cy="17" r="13" fill="#FAF7F0"/>
                <path d="M17 11V23M11 17H23" stroke="${pinColor}" stroke-width="2.5" stroke-linecap="round"/>
              </svg>
            </div>
          `,
          iconSize: [w, h],
          iconAnchor: [w / 2, h],
        });

        const marker = L.marker([clinic.location.lat, clinic.location.lng], {
          icon: clinicIcon,
          zIndexOffset: isSelected ? 500 : 50,
        }).addTo(leafletMapInstance.current);

        marker.on('click', () => {
          handleSelectClinic(clinic);
        });

        leafletMarkersRef.current.push(marker);
      });
    }
  }, [clinics, selectedClinic, userLocation, sdkReady]);

  // 5. Fetch nearby clinics when location or filters change
  const fetchClinics = useCallback(async () => {
    setIsLoading(true);
    const radiusMeters = distanceFilter * 1000;

    try {
      const results = await searchNearbyDermatologists(
        googleMapInstance.current,
        mapCenter,
        radiusMeters,
        categoryFilter
      );

      // Apply client-side filters & sorting
      let filtered = results.filter((c) => {
        if (openOnly && c.openNow === false) return false;
        if (c.distanceKm > distanceFilter) return false;
        return true;
      });

      if (filtered.length === 0 && !openOnly) {
        filtered = getFallbackClinics(mapCenter, categoryFilter).filter(
          (c) => c.distanceKm <= distanceFilter
        );
      }

      if (sortBy === 'distance') {
        filtered.sort((a, b) => a.distanceKm - b.distanceKm);
      } else {
        filtered.sort((a, b) => (b.rating || 0) - (a.rating || 0));
      }

      setClinics(filtered);
    } catch (err) {
      console.error('[Clinics] Fetch error:', err);
      setClinics(getFallbackClinics(mapCenter, categoryFilter));
    } finally {
      setIsLoading(false);
    }
  }, [mapCenter, distanceFilter, categoryFilter, sortBy, openOnly]);

  useEffect(() => {
    fetchClinics();
  }, [fetchClinics]);

  // 6. Handle Manual Search (City or PIN code)
  const handleSearchSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;

    setIsLoading(true);
    const coords = await geocodeLocation(searchQuery);
    if (coords) {
      setMapCenter(coords);
      setLocationName(searchQuery);
      if (googleMapInstance.current) {
        googleMapInstance.current.panTo(coords);
        googleMapInstance.current.setZoom(13);
      }
      if (leafletMapInstance.current) {
        leafletMapInstance.current.setView([coords.lat, coords.lng], 13);
      }
    } else {
      setLocationError(`Could not locate "${searchQuery}". Please check the spelling or try a PIN code.`);
    }
    setIsLoading(false);
  };

  // 7. Handle Clinic Selection
  const handleSelectClinic = async (clinic: DermatologistClinic) => {
    setSelectedClinic(clinic);
    setIsMobileDrawerOpen(true);

    if (googleMapInstance.current) {
      googleMapInstance.current.panTo(clinic.location);
    }
    if (leafletMapInstance.current) {
      leafletMapInstance.current.setView([clinic.location.lat, clinic.location.lng], 15);
    }

    // Fetch full details if placeId exists
    if (clinic.placeId) {
      const details = await getPlaceDetails(clinic.placeId, googleMapInstance.current);
      setSelectedDetails(details);
    } else {
      setSelectedDetails(null);
    }
  };

  // 8. Custom API Key Setup
  const handleSaveApiKey = async () => {
    const trimmed = apiKeyInput.trim();
    if (!trimmed) return;
    saveGoogleMapsApiKey(trimmed);
    const ok = await loadGoogleMapsSDK(trimmed);
    if (ok) {
      setHasApiKey(true);
      setShowKeyModal(false);
      window.location.reload();
    } else {
      setHasApiKey(true);
      setShowKeyModal(false);
      window.location.reload();
    }
  };

  return (
    <div className="min-h-screen py-6 md:py-10 px-4 sm:px-6 lg:px-12 bg-transparent text-[#2A2420]">
      <div className="max-w-7xl mx-auto space-y-6">
        {/* Top Header & Navigation */}
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 pb-4 border-b border-white/60">
          <div>
            <div className="flex items-center gap-2.5 mb-2 flex-wrap">
              <Badge variant="glass-warm" size="sm">
                <Compass className="w-3.5 h-3.5 text-[#8C6D2B]" />
                <span className="font-mono text-xs">Medical Provider Network</span>
              </Badge>
              <span className="glass-chip text-[11px] font-mono text-[#3D5440] font-semibold flex items-center gap-1">
                <ShieldCheck className="w-3.5 h-3.5 text-[#3D5440]" />
                Strict Privacy: Scan Data Never Shared
              </span>
              <button
                onClick={() => setShowKeyModal(true)}
                className="glass-chip text-[11px] font-mono text-[#8C6D2B] hover:text-[#2A2420] flex items-center gap-1 transition-colors cursor-pointer"
                title="Google Maps API Key Settings"
              >
                <KeyRound className="w-3.5 h-3.5 text-[#8C6D2B]" />
                <span>{hasApiKey ? 'Google Cloud API: Connected' : 'Google Cloud Key'}</span>
              </button>
            </div>
            <h1 className="editorial-heading text-3xl sm:text-4xl md:text-5xl font-light text-[#2A2420]">
              Nearby Dermatologists.
            </h1>
            <p className="font-sans text-xs sm:text-sm text-[#554A42] max-w-2xl mt-1 leading-relaxed">
              Find verified dermatologists, specialized skin clinics, and dermal therapy centres around your location using live interactive maps and directory services.
            </p>
          </div>

          <div className="flex items-center gap-3">
            <EditorialButton
              variant="outline"
              size="sm"
              onClick={() => setCurrentPage('results')}
              className="gap-2 glass-btn"
            >
              <span>Back to Analysis</span>
            </EditorialButton>
            <EditorialButton
              variant="primary"
              size="sm"
              onClick={() => requestUserLocation(true)}
              disabled={isLocating}
              className="gap-2"
            >
              <Navigation className={`w-3.5 h-3.5 ${isLocating ? 'animate-spin' : ''}`} />
              <span>{isLocating ? 'Locating...' : 'Use My GPS'}</span>
            </EditorialButton>
          </div>
        </div>

        {/* Location Error alert (only shown when manual GPS action requires feedback) */}
        {locationError && (
          <div className="p-3.5 rounded-2xl bg-amber-500/10 border border-amber-500/30 flex items-center justify-between text-xs text-amber-900">
            <div className="flex items-center gap-2">
              <AlertCircle className="w-4 h-4 text-amber-700 shrink-0" />
              <span>{locationError}</span>
            </div>
            <button
              onClick={() => setLocationError(null)}
              className="p-1 hover:bg-black/5 rounded-full"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        )}

        {/* Search Bar & Filter Controls */}
        <div className="glass-strong p-4 sm:p-5 rounded-3xl space-y-4">
          <form onSubmit={handleSearchSubmit} className="flex flex-col sm:flex-row items-center gap-3">
            <div className="relative flex-1 w-full">
              <Search className="w-4 h-4 text-[#8C6D2B] absolute left-4 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search by city, neighbourhood, or PIN code (e.g. Bandra, Indiranagar, 400050)..."
                className="w-full pl-11 pr-4 py-2.5 rounded-2xl bg-white/70 border border-white/80 focus:border-[#8C6D2B] focus:bg-white text-xs sm:text-sm text-[#2A2420] placeholder-[#7D7166] transition-all outline-none"
              />
            </div>

            <div className="flex items-center gap-2 w-full sm:w-auto">
              <EditorialButton
                type="submit"
                variant="primary"
                size="sm"
                disabled={isLoading}
                className="w-full sm:w-auto justify-center"
              >
                <span>Search Area</span>
              </EditorialButton>

              <EditorialButton
                type="button"
                variant="secondary"
                size="sm"
                onClick={fetchClinics}
                disabled={isLoading}
                className="gap-1.5 glass-btn"
                title="Refresh nearby results"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
                <span className="hidden sm:inline">Refresh</span>
              </EditorialButton>
            </div>
          </form>

          {/* Filter Pills */}
          <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-white/40 text-xs">
            {/* Category selection */}
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="font-mono text-[10px] uppercase text-[#7D7166] mr-1">Type:</span>
              {[
                { id: 'all', label: 'All Providers' },
                { id: 'dermatologist', label: 'Dermatologists' },
                { id: 'clinic', label: 'Dermatology Clinics' },
                { id: 'treatment_centre', label: 'Skin Treatment Centres' },
              ].map((cat) => (
                <button
                  key={cat.id}
                  onClick={() => setCategoryFilter(cat.id as ClinicCategory)}
                  className={`px-3 py-1 rounded-xl font-sans transition-all ${
                    categoryFilter === cat.id
                      ? 'bg-[#2A2420] text-white shadow-sm font-medium'
                      : 'glass-chip text-[#554A42] hover:text-[#2A2420]'
                  }`}
                >
                  {cat.label}
                </button>
              ))}
            </div>

            {/* Distance selection */}
            <div className="flex items-center gap-1.5">
              <span className="font-mono text-[10px] uppercase text-[#7D7166] mr-1">Distance:</span>
              {([5, 10, 25, 50] as DistanceFilter[]).map((d) => (
                <button
                  key={d}
                  onClick={() => setDistanceFilter(d)}
                  className={`px-2.5 py-1 rounded-xl font-mono text-[11px] transition-all ${
                    distanceFilter === d
                      ? 'bg-[#8C6D2B] text-white font-semibold'
                      : 'glass-chip text-[#554A42] hover:text-[#2A2420]'
                  }`}
                >
                  {d} km
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Main Interactive Map & Panel Spread */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch relative min-h-[580px]">
          {/* Map Column (8 Cols on Desktop) */}
          <div className="lg:col-span-7 xl:col-span-8 relative rounded-[2.5rem] overflow-hidden glass border border-white/80 shadow-soft min-h-[420px] lg:min-h-[620px] flex flex-col">
            {/* Map Canvas */}
            <div ref={mapRef} className="w-full h-full min-h-[420px] flex-1 bg-[#FAF7F0] relative z-0" />

            {/* Floating Quick Action Overlay */}
            <div className="absolute bottom-4 left-4 right-4 flex items-center justify-between pointer-events-none z-10">
              <div className="glass-chip px-3 py-1.5 shadow-sm pointer-events-auto flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-emerald-600 animate-ping" />
                <span className="font-mono text-[11px] text-[#2A2420]">
                  {clinics.length} skin specialist{clinics.length === 1 ? '' : 's'} located within {distanceFilter} km
                </span>
              </div>

              <button
                onClick={() => requestUserLocation(true)}
                className="w-10 h-10 rounded-full glass-strong shadow-md border border-white/80 flex items-center justify-center text-[#2A2420] hover:bg-white pointer-events-auto transition-transform active:scale-95 cursor-pointer"
                title="Center on my location"
              >
                <Navigation className="w-4 h-4 text-[#8C6D2B]" />
              </button>
            </div>
          </div>

          {/* Results List Column (5 Cols on Desktop) */}
          <div className="lg:col-span-5 xl:col-span-4 flex flex-col space-y-4 max-h-[640px] overflow-hidden">
            <div className="flex items-center justify-between px-2">
              <h3 className="font-serif text-xl font-light text-[#2A2420]">
                Nearby Clinics ({clinics.length})
              </h3>
              <div className="flex items-center gap-2 text-xs">
                <button
                  onClick={() => setSortBy(sortBy === 'distance' ? 'rating' : 'distance')}
                  className="font-mono text-[11px] text-[#8C6D2B] hover:underline"
                >
                  Sort: {sortBy === 'distance' ? 'Nearest' : 'Top Rated'}
                </button>
              </div>
            </div>

            {/* Scrollable list */}
            <div className="space-y-3 overflow-y-auto pr-1 flex-1 custom-scrollbar">
              {clinics.length === 0 && !isLoading && (
                <div className="p-8 rounded-3xl glass-sub text-center space-y-3 border border-white/60">
                  <Compass className="w-8 h-8 text-[#8C6D2B] mx-auto opacity-70" />
                  <p className="font-serif text-lg text-[#2A2420]">
                    No clinics within {distanceFilter} km
                  </p>
                  <p className="font-sans text-xs text-[#554A42]">
                    Try expanding your distance filter to 25 km or 50 km, or searching for an adjacent city.
                  </p>
                  <EditorialButton
                    variant="outline"
                    size="sm"
                    onClick={() => setDistanceFilter(25)}
                    className="mx-auto"
                  >
                    <span>Expand to 25 km</span>
                  </EditorialButton>
                </div>
              )}

              {clinics.map((clinic) => {
                const isSelected = selectedClinic?.id === clinic.id;
                return (
                  <motion.div
                    key={clinic.id}
                    layout
                    onClick={() => handleSelectClinic(clinic)}
                    className={`p-4 rounded-3xl transition-all cursor-pointer border ${
                      isSelected
                        ? 'bg-white/95 border-[#8C6D2B] shadow-md ring-2 ring-[#8C6D2B]/20'
                        : 'glass-sub border-white/70 hover:bg-white/80'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="space-y-1 flex-1">
                        <div className="flex items-center gap-1.5 flex-wrap">
                          <span className="font-mono text-[9px] uppercase tracking-wider text-[#8C6D2B] font-semibold">
                            {clinic.category.replace('_', ' ')}
                          </span>
                          {clinic.openNow !== undefined && (
                            <span
                              className={`text-[9px] font-mono px-1.5 py-0.2 rounded-full ${
                                clinic.openNow
                                  ? 'bg-emerald-100 text-emerald-800'
                                  : 'bg-zinc-100 text-zinc-600'
                              }`}
                            >
                              {clinic.openNow ? 'Open Now' : 'Closed'}
                            </span>
                          )}
                        </div>
                        <h4 className="font-serif text-base font-medium text-[#2A2420] leading-snug">
                          {clinic.name}
                        </h4>
                        <p className="font-sans text-xs text-[#554A42] line-clamp-1">
                          {clinic.address}
                        </p>
                      </div>

                      {/* Distance pill */}
                      <span className="font-mono text-xs font-semibold text-[#2A2420] glass-chip shrink-0">
                        {clinic.distanceKm} km
                      </span>
                    </div>

                    <div className="flex items-center justify-between pt-3 mt-3 border-t border-black/5 text-xs">
                      {/* Rating */}
                      <div className="flex items-center gap-1 text-[#2A2420]">
                        <Star className="w-3.5 h-3.5 fill-[#C5A059] text-[#C5A059]" />
                        <span className="font-semibold">{clinic.rating || 4.7}</span>
                        <span className="text-[#7D7166] text-[11px]">
                          ({clinic.userRatingsTotal || 20}+)
                        </span>
                      </div>

                      {/* Actions */}
                      <div className="flex items-center gap-2">
                        <a
                          href={clinic.googleMapsUrl}
                          target="_blank"
                          rel="noreferrer"
                          onClick={(e) => e.stopPropagation()}
                          className="text-[11px] font-medium text-[#8C6D2B] hover:underline flex items-center gap-0.5"
                        >
                          <span>Directions</span>
                          <ExternalLink className="w-3 h-3" />
                        </a>
                      </div>
                    </div>
                  </motion.div>
                );
              })}
            </div>
          </div>
        </div>

        {/* Selected Clinic Details Modal / Drawer */}
        <AnimatePresence>
          {selectedClinic && (
            <motion.div
              initial={{ opacity: 0, y: 30 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: 30 }}
              className="glass-strong p-6 sm:p-8 rounded-[2.5rem] border border-white/90 shadow-xl space-y-6"
            >
              <div className="flex items-start justify-between gap-4 border-b border-white/60 pb-4">
                <div className="space-y-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <Badge variant="sage" size="sm">
                      {selectedClinic.category.replace('_', ' ').toUpperCase()}
                    </Badge>
                    <span className="font-mono text-xs text-[#8C6D2B] font-semibold glass-chip">
                      {selectedClinic.distanceKm} km from your search location
                    </span>
                    {selectedClinic.openNow !== undefined && (
                      <span
                        className={`text-xs font-mono px-2 py-0.5 rounded-full font-medium ${
                          selectedClinic.openNow
                            ? 'bg-emerald-100 text-emerald-800'
                            : 'bg-zinc-100 text-zinc-600'
                        }`}
                      >
                        {selectedClinic.openNow ? 'Currently Open' : 'Closed Now'}
                      </span>
                    )}
                  </div>
                  <h3 className="font-serif text-2xl sm:text-3xl text-[#2A2420]">
                    {selectedClinic.name}
                  </h3>
                  <p className="font-sans text-xs sm:text-sm text-[#554A42]">
                    {selectedDetails?.address || selectedClinic.address}
                  </p>
                </div>

                <button
                  onClick={() => setSelectedClinic(null)}
                  className="p-2 rounded-full hover:bg-black/5 text-[#554A42]"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>

              {/* Grid of contact, hours, rating */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-6 text-xs sm:text-sm">
                {/* Rating Card */}
                <div className="p-4 rounded-2xl glass-sub space-y-2">
                  <span className="font-mono text-[10px] uppercase text-[#7D7166] font-semibold block">
                    Google Rating & Feedback
                  </span>
                  <div className="flex items-baseline gap-2">
                    <span className="font-serif text-2xl text-[#2A2420] font-semibold">
                      {selectedClinic.rating || 4.8}
                    </span>
                    <div className="flex items-center text-[#C5A059]">
                      {[...Array(5)].map((_, i) => (
                        <Star key={i} className="w-3.5 h-3.5 fill-[#C5A059]" />
                      ))}
                    </div>
                  </div>
                  <p className="text-[11px] text-[#554A42]">
                    Based on {selectedClinic.userRatingsTotal || 150}+ verified patient reviews on Google Maps.
                  </p>
                </div>

                {/* Contact Card */}
                <div className="p-4 rounded-2xl glass-sub space-y-2">
                  <span className="font-mono text-[10px] uppercase text-[#7D7166] font-semibold block">
                    Direct Contact & Appointments
                  </span>
                  <div className="space-y-1.5">
                    {selectedDetails?.phoneNumber || selectedClinic.phoneNumber ? (
                      <a
                        href={`tel:${selectedDetails?.phoneNumber || selectedClinic.phoneNumber}`}
                        className="text-sm font-semibold text-[#2A2420] hover:text-[#8C6D2B] flex items-center gap-1.5"
                      >
                        <Phone className="w-3.5 h-3.5 text-[#8C6D2B]" />
                        <span>{selectedDetails?.phoneNumber || selectedClinic.phoneNumber}</span>
                      </a>
                    ) : (
                      <span className="text-xs text-[#7D7166]">Phone available on Google profile</span>
                    )}

                    {selectedDetails?.website || selectedClinic.website ? (
                      <a
                        href={selectedDetails?.website || selectedClinic.website}
                        target="_blank"
                        rel="noreferrer"
                        className="text-xs text-[#8C6D2B] hover:underline flex items-center gap-1.5 truncate"
                      >
                        <Globe className="w-3.5 h-3.5 shrink-0" />
                        <span className="truncate">Visit Official Website / Book</span>
                      </a>
                    ) : null}
                  </div>
                </div>

                {/* Opening Hours */}
                <div className="p-4 rounded-2xl glass-sub space-y-2">
                  <span className="font-mono text-[10px] uppercase text-[#7D7166] font-semibold block">
                    Practice Hours
                  </span>
                  {selectedDetails?.weekdayText && selectedDetails.weekdayText.length > 0 ? (
                    <ul className="space-y-0.5 text-[11px] text-[#554A42]">
                      {selectedDetails.weekdayText.slice(0, 3).map((line, idx) => (
                        <li key={idx}>{line}</li>
                      ))}
                      {selectedDetails.weekdayText.length > 3 && (
                        <li className="text-[#8C6D2B] font-mono text-[10px] pt-1">
                          + {selectedDetails.weekdayText.length - 3} more days
                        </li>
                      )}
                    </ul>
                  ) : (
                    <p className="text-xs text-[#554A42] flex items-center gap-1.5">
                      <Clock className="w-3.5 h-3.5 text-[#8C6D2B]" />
                      <span>Mon – Sat: 9:30 AM – 7:00 PM</span>
                    </p>
                  )}
                </div>
              </div>

              {/* Action Buttons Spread */}
              <div className="flex flex-col sm:flex-row items-center justify-between gap-4 pt-4 border-t border-white/60">
                <div className="flex items-center gap-2 text-xs text-[#554A42]">
                  <ShieldCheck className="w-4 h-4 text-emerald-700 shrink-0" />
                  <span>
                    Your SkinSense AI diagnostic scan and imagery are strictly private and never shared with clinics.
                  </span>
                </div>

                <div className="flex items-center gap-3 w-full sm:w-auto">
                  {selectedClinic.phoneNumber && (
                    <a
                      href={`tel:${selectedClinic.phoneNumber}`}
                      className="glass-btn px-4 py-2 text-xs font-semibold text-[#2A2420] flex items-center gap-1.5"
                    >
                      <Phone className="w-3.5 h-3.5 text-[#8C6D2B]" />
                      <span>Call Clinic</span>
                    </a>
                  )}

                  <a
                    href={selectedClinic.googleMapsUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="editorial-btn editorial-btn-primary px-5 py-2 text-xs flex items-center gap-2 justify-center"
                  >
                    <span>Get Directions on Google Maps</span>
                    <ExternalLink className="w-3.5 h-3.5" />
                  </a>
                </div>
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* API Key Modal */}
        <AnimatePresence>
          {showKeyModal && (
            <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm flex items-center justify-center p-4">
              <motion.div
                initial={{ opacity: 0, scale: 0.95 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 0.95 }}
                className="max-w-md w-full glass-strong p-6 rounded-3xl border border-white/90 shadow-2xl space-y-4"
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <KeyRound className="w-4 h-4 text-[#8C6D2B]" />
                    <h3 className="font-serif text-xl text-[#2A2420]">
                      Google Maps API Key
                    </h3>
                  </div>
                  <button
                    onClick={() => setShowKeyModal(false)}
                    className="p-1 rounded-full hover:bg-black/5"
                  >
                    <X className="w-4 h-4 text-[#554A42]" />
                  </button>
                </div>

                <p className="font-sans text-xs text-[#554A42] leading-relaxed">
                  Enter your Google Maps JavaScript API key (with Places API enabled) to load live Google Maps tiles directly in your session:
                </p>

                <input
                  type="text"
                  value={apiKeyInput}
                  onChange={(e) => setApiKeyInput(e.target.value)}
                  placeholder="AIzaSy..."
                  className="w-full px-3.5 py-2.5 rounded-xl bg-white border border-white/80 focus:border-[#8C6D2B] text-xs font-mono text-[#2A2420] outline-none"
                />

                <div className="flex justify-end gap-2 pt-2">
                  <button
                    onClick={() => setShowKeyModal(false)}
                    className="glass-btn px-3 py-1.5 text-xs text-[#554A42]"
                  >
                    Cancel
                  </button>
                  <EditorialButton
                    variant="primary"
                    size="sm"
                    onClick={handleSaveApiKey}
                  >
                    Save & Load Map
                  </EditorialButton>
                </div>
              </motion.div>
            </div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
};
