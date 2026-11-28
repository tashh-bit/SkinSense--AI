/**
 * SkinSense AI - Nearby Dermatologists Types
 */

export type ClinicCategory = 'all' | 'dermatologist' | 'clinic' | 'treatment_centre';

export type DistanceFilter = 5 | 10 | 25 | 50;

export interface GeoLocation {
  lat: number;
  lng: number;
}

export interface DermatologistClinic {
  id: string;
  name: string;
  address: string;
  location: GeoLocation;
  distanceKm: number;
  rating?: number;
  userRatingsTotal?: number;
  phoneNumber?: string;
  website?: string;
  openNow?: boolean;
  weekdayText?: string[];
  category: 'dermatologist' | 'clinic' | 'treatment_centre';
  photoUrl?: string;
  placeId?: string;
  googleMapsUrl?: string;
}

export interface ClinicFiltersState {
  distance: DistanceFilter;
  category: ClinicCategory;
  sortBy: 'distance' | 'rating';
  openOnly: boolean;
}

