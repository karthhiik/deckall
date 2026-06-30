/**
 * useDesignTokens — React context for per-deck design tokens.
 *
 * Provides the resolved DesignTokens to all slide components.
 * Tokens come from the backend project response (`project.design_tokens`)
 * and are merged with sensible defaults for any missing values.
 *
 * Usage:
 *   <DesignTokenProvider tokens={project.design_tokens}>
 *     <SlideRenderer slide={slide} />
 *   </DesignTokenProvider>
 *
 * Inside any slide kit:
 *   const tokens = useDesignTokens();
 *   // tokens.palette.accent, tokens.scale.h1, tokens.animation.easing, etc.
 */

import { createContext, useContext, useMemo, type ReactNode } from "react";
import {
  type DesignTokens,
  DEFAULT_TOKENS,
  mergeTokens,
  tokensToCssVars,
} from "@/lib/design-tokens";

// ─── Context ─────────────────────────────────────────────────────

const DesignTokenContext = createContext<DesignTokens>(DEFAULT_TOKENS);

// ─── Provider ────────────────────────────────────────────────────

interface ProviderProps {
  tokens: Partial<DesignTokens> | null | undefined;
  children: ReactNode;
}

export function DesignTokenProvider({ tokens, children }: ProviderProps) {
  const merged = useMemo(() => mergeTokens(tokens), [tokens]);
  return (
    <DesignTokenContext.Provider value={merged}>
      {children}
    </DesignTokenContext.Provider>
  );
}

// ─── Hook ────────────────────────────────────────────────────────

export function useDesignTokens(): DesignTokens {
  return useContext(DesignTokenContext);
}

// ─── CSS Vars Hook ───────────────────────────────────────────────

/**
 * Returns a style object with all CSS custom properties derived from tokens.
 * Apply this to the slide container so all children can use var(--st-*).
 */
export function useTokenCssVars(): Record<string, string> {
  const tokens = useDesignTokens();
  return useMemo(() => tokensToCssVars(tokens), [tokens]);
}
