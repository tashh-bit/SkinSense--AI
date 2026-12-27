export type Page = 'home' | 'analyze' | 'results' | 'skin' | 'routine' | 'history' | 'about' | 'diet' | 'login' | 'products' | 'dermatologists' | 'privacy';

export type MetricStatus = 'optimal' | 'balanced' | 'moderate' | 'attention' | 'low';

export type DetectedCondition =
  | 'acne'
  | 'eczema'
  | 'pigmentation'
  | 'fungal'
  | 'fungal_infection'
  | 'psoriasis'
  | 'rosacea'
  | 'healthy'
  | 'other'
  | 'dryness'
  | 'general_barrier';

export interface User {
  id: string;
  name: string;
  email: string;
  picture?: string;
  avatar?: string;
  googleId?: string;
  authProvider?: string;
  createdAt?: string;
  lastLoginAt?: string;
}

export type ProductTier = 'affordable' | 'mid' | 'premium';
export type ProductCategory = 'cleanser' | 'serum' | 'moisturizer' | 'sunscreen' | 'treatment';

export interface Product {
  id: string;
  name: string;
  brand: string;
  category: ProductCategory;
  price_inr: number;
  size: string;
  tier: ProductTier;
  key_ingredients: string[];
  suits_conditions: DetectedCondition[];
  skin_types: string[];
  image: string;
  product_url: string;
  price_checked_date: string;
  store?: string;
}

export interface SkinMetric {
  id: 'hydration' | 'oilBalance' | 'texture' | 'clarity' | 'redness' | 'pigmentation';
  name: string;
  score: number; // 0 - 100
  status: MetricStatus;
  displayValue: string; // "78%", "Balanced", "Low", etc.
  description: string;
  category: 'barrier' | 'tone' | 'texture';
  optimalRange?: string;
}

export interface SkinConcern {
  id: string;
  name: string;
  severity: 'mild' | 'moderate' | 'pronounced';
  description: string;
  area: string;
}

export interface RoutineStep {
  id: string;
  stepNumber: number;
  timeOfDay: 'morning' | 'evening' | 'both';
  category: 'Cleanser' | 'Treatment' | 'Moisturizer' | 'SPF' | 'Specialty';
  productName: string;
  subtitle: string;
  keyActives: string[];
  what: string;
  why: string;
  when: string;
  how: string;
  textureNote?: string;
}

export interface RegionBox {
  x: number;
  y: number;
  width: number;
  height: number;
  label: string;
  score: number;
}

export interface TopPrediction {
  condition_id: string;
  condition_name: string;
  confidence: number;
  calibrated_confidence: number;
}

export interface QualityReport {
  is_valid: boolean;
  blur_score: number;
  luminance_score: number;
  detected_face: boolean;
  issues: string[];
  guidance?: string;
}

export interface ConditionExplanation {
  detected_concern: string;
  what_it_means: string;
  common_signs: string[];
  possible_causes: string[];
  basic_skincare_tips: string[];
  when_to_see_doctor: string[];
}

export interface AnalysisResult {
  id: string;
  date: string;
  formattedDate: string;
  imageUrl: string;
  overallScore: number | null;
  scoreTier?: string;
  scoreTierDescription?: string;
  severityLevel?: string;
  positiveObservations?: string[];
  areasForAttention?: string[];
  skincareSuggestions?: string[];
  skinType: 'Balanced' | 'Combination' | 'Dry' | 'Oily' | 'Sensitive';
  headline: string;
  summary: string;
  metrics: SkinMetric[];
  concerns: SkinConcern[];
  routine: RoutineStep[];
  disclaimer: string;
  detectedCondition?: DetectedCondition;
  confidence?: number;
  calibrated_confidence?: number;
  conditionLabel?: string;
  status?: 'ok' | 'uncertain' | 'low_quality' | 'success';
  top_predictions?: TopPrediction[];
  regions?: RegionBox[];
  heatmap?: string;
  quality?: QualityReport;
  explanation?: ConditionExplanation;
}

export interface DietNutrient {
  name: string;
  benefit: string;
  sources: string;
}

export interface FoodItem {
  item: string;
  reason: string;
  category?: string;
}

export interface SampleMealPlan {
  breakfast: { veg: string; nonVeg: string };
  lunch: { veg: string; nonVeg: string };
  snack: { veg: string; nonVeg: string };
  dinner: { veg: string; nonVeg: string };
}

export interface DietRecommendation {
  conditionId: DetectedCondition;
  name: string;
  tagline: string;
  keyNutrients: DietNutrient[];
  foodsToEat: FoodItem[];
  foodsToLimit: FoodItem[];
  hydrationTip: string;
  sampleMealPlan: SampleMealPlan;
}

export interface DailyHabit {
  waterIntake: boolean;
  sunProtection: boolean;
  restfulSleep: boolean;
  eveningCleanse: boolean;
}

export interface JournalCheckIn {
  date: string;
  score: number;
  feeling: 'radiant' | 'balanced' | 'dry' | 'reactive';
  habits: DailyHabit;
  note: string;
}

