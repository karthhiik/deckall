/**
 * ═══════════════════════════════════════════════════════════════════
 * UNIFIED DECK GENERATOR V2 — TypeScript Interfaces
 * 
 * These types match the Python dataclasses in unified_deck_generator_v2.py
 * Import and use in SlideRenderer and all visualization components.
 * ═══════════════════════════════════════════════════════════════════
 */

// ─── SHADER CONFIG ───────────────────────────────────────────────

export type ShaderType = 'nebula' | 'flowing' | 'prismatic' | 'wash' | 'aurora';

export interface ShaderConfig {
  type: ShaderType;
  colors: [string, string, string, string];  // 4 hex colors
  speed: number;
  scale: number;
  contrast: number;
  enabled: boolean;
}

// ─── TEXTURE CONFIG ──────────────────────────────────────────────

export type TextureType = 'mesh_gradient' | 'aurora' | 'smoke' | 'silk' | 'topography' | 'none';

export interface TextureConfig {
  type: TextureType | string;
  enabled: boolean;
  intensity: number;
  html: string;
}

// ─── BACKGROUND LAYER ────────────────────────────────────────────

export type BackgroundLayerType = 
  | 'solid' 
  | 'linear-gradient' 
  | 'radial-gradient' 
  | 'radial-mesh' 
  | 'grid' 
  | 'noise' 
  | 'edge-vignette';

export interface BackgroundLayer {
  type: BackgroundLayerType;
  color?: string;
  from_color?: string;
  to_color?: string;
  at?: string;
  angle?: number;
  opacity?: number;
  size?: number;
}

// ─── NARRATIVE TENSION ───────────────────────────────────────────

export type SuggestedEntry = 'fade-up' | 'slide-in' | 'zoom' | 'scale-pop';

export interface NarrativeTension {
  tension: number;  // 0-1
  type_scale_boost: number;
  accent_saturation_boost: number;
  spacing_multiplier: number;
  animation_speed: number;
  gradient_intensity: number;
  suggested_entry: SuggestedEntry;
}

// ─── GOLDEN COMPOSITION ──────────────────────────────────────────

export interface GoldenComposition {
  headline_top_pct: number;
  content_max_width_pct: number;
  stat_top_pct: number;
  primary_column_pct: number;
  secondary_column_pct: number;
  vertical_rhythm_px: number;
}

// ─── COGNITIVE LOAD ──────────────────────────────────────────────

export type CognitiveLevel = 'light' | 'optimal' | 'heavy' | 'overloaded';
export type CognitiveColor = 'green' | 'amber' | 'red';

export interface CognitiveLoad {
  score: number;
  level: CognitiveLevel;
  color: CognitiveColor;
  suggestion?: string;
}


// ─── CSS RECIPE SET ──────────────────────────────────────────────

export interface CSSRecipeSet {
  background: string[];
  accent: string[];
  typography: string;
  composition: string;
  motion: string;
  data_viz?: string;
}

// ─── CREATIVE DIRECTION ──────────────────────────────────────────

export type SlideRole = 
  | 'opener' | 'problem' | 'solution' | 'data' | 'trust' | 'ask' 
  | 'narrative' | 'comparison' | 'timeline' | 'team' | 'closing';

export type DensityTarget = 'sparse' | 'balanced' | 'dense' | 'maximal';
export type Emphasis = 'typography' | 'data' | 'visual' | 'balanced';
export type HeadlineAlignment = 'left' | 'center' | 'right';
export type VerticalPosition = 'top' | 'center' | 'bottom';
export type AccentPlacement = 'none' | 'top' | 'left' | 'bottom' | 'stat' | 'chart';

export interface CreativeDirection {
  role: SlideRole | string;
  preferred_kits: string[];
  background_style: string;
  background_pattern: string;
  image_role: string;
  density_target: DensityTarget | string;
  emphasis: Emphasis | string;
  headline_alignment: HeadlineAlignment;
  vertical_position: VerticalPosition;
  accent_placement: AccentPlacement | string;
  atmospheric_family: string;
}

// ─── VISUAL RHYTHM ───────────────────────────────────────────────

export type VisualDensity = 'sparse' | 'balanced' | 'dense' | 'maximal';
export type LayoutPattern = 
  | 'hero' | 'split_left' | 'split_right' | 'centered' 
  | 'grid' | 'asymmetric' | 'full_bleed';

export interface VisualRhythm {
  density: VisualDensity | string;
  pattern: LayoutPattern | string;
  spacing_level: number;
  visual_weight: number;
  background_treatment: string;
  background_signature: string;
}

// ─── COMPOSITION ANALYSIS ────────────────────────────────────────

export interface CompositionAnalysis {
  golden_ratio: number;
  balance: number;
  whitespace: number;
  alignment: number;
  focal_point: number;
  overall: number;
}

// ─── LAYOUT ZONES ────────────────────────────────────────────────

export interface LayoutZones {
  grid: string;
  narrative: string;
  data: string;
  footer: string;
}

// ─── COLOR ASSIGNMENT ────────────────────────────────────────────

export interface ColorAssignment {
  accent_target: string;
  headline_color: string;
  body_color: string;
}

// ─── VISUAL DIRECTION CONFIG ─────────────────────────────────────

export interface VisualDirectionConfig {
  name: string;
  motion_style: string;
  layout_posture: string;
  anti_patterns: string[];
}

// ─── TYPOGRAPHY ──────────────────────────────────────────────────

export interface Typography {
  heading_font: string;
  body_font: string;
  headline_size: number;
  body_size: number;
  max_headline_chars: number;
  max_bullets: number;
}

// ─── ANIMATION ───────────────────────────────────────────────────

export interface Animation {
  entry_duration_ms: number;
  stagger_ms: number;
  easing: string;
  suggested_entry: string;
}


// ─── COMPLETE SLIDE RENDER TOKENS ────────────────────────────────

export interface SlideRenderTokens {
  // Metadata
  slide_index: number;
  intent: string;
  
  // From slide_intelligence
  pattern: string;
  shade: string;
  emotion: string;
  energy: string;
  
  // Palette
  palette_name: string;
  palette_mood: string;
  accent: string;
  accent_muted: string;
  text_primary: string;
  text_secondary: string;
  text_muted: string;
  chart_colors: string[];
  flat_bg: string;
  
  // WebGL Shader
  shader: ShaderConfig;
  
  // SVG Texture
  texture: TextureConfig;
  
  // Background layers
  background_layers: BackgroundLayer[];
  background_style: string;
  
  // Narrative
  narrative: NarrativeTension;
  
  // Golden composition
  golden: GoldenComposition;
  
  // Cognitive load
  cognitive_load: CognitiveLoad;
  
  // CSS recipes
  css_recipes: CSSRecipeSet;
  
  // Creative direction
  creative: CreativeDirection;
  
  // Visual rhythm
  rhythm: VisualRhythm;
  
  // Composition
  composition: CompositionAnalysis;
  
  // Layout
  layout_mode: string;
  layout_zones: LayoutZones;
  color_assignment: ColorAssignment;
  
  // Bible spec
  bible_spec: Record<string, any>;
  
  // Element positions
  element_positions: Record<string, Record<string, string>>;
  
  // Visual direction
  visual_direction: string;
  visual_direction_config: VisualDirectionConfig;
  
  // Style family
  style_family: string;
  style_family_config: Record<string, any>;
  
  // Typography
  typography: Typography;
  
  // Animation
  animation: Animation;
  
  // Film grain + vignette
  grain_opacity: number;
  vignette_strength: number;
  
  // Render decisions
  use_webgl: boolean;
  use_svg_texture: boolean;
  is_dark: boolean;
}

// ─── DECK PALETTE ────────────────────────────────────────────────

export interface DeckPalette {
  name: string;
  mood: string;
  accent: string;
  accent_muted: string;
  text_primary: string;
  text_secondary: string;
  text_muted: string;
  chart_colors: string[];
  flat_dark: string;
  flat_light: string;
  shader_colors: [string, string, string, string];
  shader_speed: number;
  shader_scale: number;
  shader_contrast: number;
  grain_opacity: number;
  vignette_strength: number;
}

// ─── DECK RENDER TOKENS ──────────────────────────────────────────

export interface DeckRenderTokens {
  company_name: string;
  industry: string;
  description: string;
  total_slides: number;
  
  palette: DeckPalette;
  
  visual_direction: string;
  visual_direction_config: {
    name: string;
    heading_font: string;
    body_font: string;
    motion_style: string;
  };
  
  style_family: string;
  style_family_config: Record<string, any>;
  
  rhythm_plan: {
    total_slides: number;
    intents: string[];
  };
  
  tension_curve: number[];
  peak_tension_index: number;
  
  chart_palette: string[];
  chart_harmony_score: number;
  
  slides: SlideRenderTokens[];
}

// ─── DEFAULT TOKENS ──────────────────────────────────────────────

export const DEFAULT_SLIDE_TOKENS: Partial<SlideRenderTokens> = {
  pattern: 'Flow',
  shade: 'Filmic',
  emotion: 'confident',
  energy: 'building',
  accent: '#6366f1',
  accent_muted: '#4f46e5',
  text_primary: '#ffffff',
  text_secondary: 'rgba(255,255,255,0.75)',
  text_muted: 'rgba(255,255,255,0.5)',
  flat_bg: '#0a0a0f',
  grain_opacity: 0.03,
  vignette_strength: 0.4,
  use_webgl: false,
  use_svg_texture: false,
  is_dark: true,
  shader: {
    type: 'nebula',
    colors: ['#1a1a2e', '#16213e', '#0f3460', '#533483'],
    speed: 0.25,
    scale: 1.0,
    contrast: 1.0,
    enabled: false,
  },
  texture: {
    type: 'none',
    enabled: false,
    intensity: 0,
    html: '',
  },
  narrative: {
    tension: 0.5,
    type_scale_boost: 1.0,
    accent_saturation_boost: 1.0,
    spacing_multiplier: 1.0,
    animation_speed: 1.0,
    gradient_intensity: 1.0,
    suggested_entry: 'fade-up',
  },
  golden: {
    headline_top_pct: 0.236,
    content_max_width_pct: 0.618,
    stat_top_pct: 0.382,
    primary_column_pct: 0.618,
    secondary_column_pct: 0.382,
    vertical_rhythm_px: 8,
  },
  typography: {
    heading_font: 'Inter',
    body_font: 'Inter',
    headline_size: 56,
    body_size: 24,
    max_headline_chars: 60,
    max_bullets: 5,
  },
  animation: {
    entry_duration_ms: 600,
    stagger_ms: 80,
    easing: 'cubic-bezier(0.16, 1, 0.3, 1)',
    suggested_entry: 'fade-up',
  },
};

// ─── MERGE HELPER ────────────────────────────────────────────────

export function mergeSlideTokens(
  partial: Partial<SlideRenderTokens> | null | undefined
): SlideRenderTokens {
  if (!partial) return DEFAULT_SLIDE_TOKENS as SlideRenderTokens;
  
  return {
    ...DEFAULT_SLIDE_TOKENS,
    ...partial,
    shader: { ...DEFAULT_SLIDE_TOKENS.shader, ...(partial.shader || {}) } as ShaderConfig,
    texture: { ...DEFAULT_SLIDE_TOKENS.texture, ...(partial.texture || {}) } as TextureConfig,
    narrative: { ...DEFAULT_SLIDE_TOKENS.narrative, ...(partial.narrative || {}) } as NarrativeTension,
    golden: { ...DEFAULT_SLIDE_TOKENS.golden, ...(partial.golden || {}) } as GoldenComposition,
    typography: { ...DEFAULT_SLIDE_TOKENS.typography, ...(partial.typography || {}) } as Typography,
    animation: { ...DEFAULT_SLIDE_TOKENS.animation, ...(partial.animation || {}) } as Animation,
  } as SlideRenderTokens;
}
