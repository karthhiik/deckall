/**
 * Color contrast utilities.
 *
 * Provides WCAG-compliant contrast checking and automatic adjustment
 * to ensure text is always readable over its background.
 */

/**
 * Parse a hex color to RGB values.
 */
function hexToRgb(hex: string): [number, number, number] | null {
  const clean = hex.replace("#", "");
  if (clean.length === 3) {
    return [
      parseInt(clean[0] + clean[0], 16),
      parseInt(clean[1] + clean[1], 16),
      parseInt(clean[2] + clean[2], 16),
    ];
  }
  if (clean.length === 6) {
    return [
      parseInt(clean.substring(0, 2), 16),
      parseInt(clean.substring(2, 4), 16),
      parseInt(clean.substring(4, 6), 16),
    ];
  }
  return null;
}

/**
 * Calculate relative luminance (WCAG 2.1 formula).
 */
function relativeLuminance(r: number, g: number, b: number): number {
  const [rs, gs, bs] = [r, g, b].map((c) => {
    const s = c / 255;
    return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * rs + 0.7152 * gs + 0.0722 * bs;
}

/**
 * Calculate contrast ratio between two colors.
 * Returns a value between 1 (identical) and 21 (black vs white).
 */
export function contrastRatio(foreground: string, background: string): number {
  const fg = hexToRgb(foreground);
  const bg = hexToRgb(background);

  if (!fg || !bg) return 1; // Can't compute, assume worst case

  const lumFg = relativeLuminance(...fg);
  const lumBg = relativeLuminance(...bg);

  const lighter = Math.max(lumFg, lumBg);
  const darker = Math.min(lumFg, lumBg);

  return (lighter + 0.05) / (darker + 0.05);
}

/**
 * Ensure a text color meets minimum contrast against a background.
 * If it doesn't, adjust toward white (for dark bg) or black (for light bg).
 *
 * @param textColor - Desired text color (hex)
 * @param bgColor - Background color (hex)
 * @param minRatio - Minimum contrast ratio (default 4.5 for WCAG AA normal text)
 * @returns Adjusted text color that meets the contrast requirement
 */
export function ensureContrast(textColor: string, bgColor: string, minRatio: number = 4.5): string {
  // If we can't parse, return as-is
  const fg = hexToRgb(textColor);
  const bg = hexToRgb(bgColor);
  if (!fg || !bg) return textColor;

  const ratio = contrastRatio(textColor, bgColor);
  if (ratio >= minRatio) return textColor;

  // Determine if background is dark or light
  const bgLuminance = relativeLuminance(...bg);
  const isDarkBg = bgLuminance < 0.5;

  // Adjust text color toward white (dark bg) or black (light bg)
  const target = isDarkBg ? [255, 255, 255] : [0, 0, 0];
  let adjusted = [...fg];
  let step = 0;

  while (step < 20) {
    step++;
    const t = step * 0.05; // 5% per step
    adjusted = fg.map((c, i) => Math.round(c + (target[i] - c) * t));

    const newHex = `#${adjusted.map((c) => Math.min(255, Math.max(0, c)).toString(16).padStart(2, "0")).join("")}`;
    if (contrastRatio(newHex, bgColor) >= minRatio) {
      return newHex;
    }
  }

  // Fallback: pure white or black
  return isDarkBg ? "#ffffff" : "#000000";
}

/**
 * Check if a color is "dark" (luminance < 0.5).
 */
export function isColorDark(hex: string): boolean {
  const rgb = hexToRgb(hex);
  if (!rgb) return false;
  return relativeLuminance(...rgb) < 0.5;
}

/**
 * Generate a slightly transparent version of a color for overlays.
 */
export function withAlpha(hex: string, alpha: number): string {
  const rgb = hexToRgb(hex);
  if (!rgb) return hex;
  return `rgba(${rgb[0]}, ${rgb[1]}, ${rgb[2]}, ${alpha})`;
}
