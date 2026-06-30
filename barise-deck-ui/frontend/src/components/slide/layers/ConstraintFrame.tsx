/**
 * ConstraintFrame — positions a child element using absolute coords
 * from the backend constraint solver.
 *
 * Frame values are normalized 0-1 in 16:9 space.
 * Multiply by slide dimensions for pixel positions.
 */

import type { ReactNode } from "react";

interface Frame {
  x: number;
  y: number;
  w: number;
  h: number;
}

interface Props {
  frame: Frame;
  slideW: number;
  slideH: number;
  children: ReactNode;
  className?: string;
}

export function ConstraintFrame({ frame, slideW, slideH, children, className = "" }: Props) {
  const left = frame.x * slideW;
  const top = frame.y * slideH;
  const width = frame.w * slideW;
  const height = frame.h * slideH;

  return (
    <div
      className={`absolute ${className}`}
      style={{
        left,
        top,
        width,
        height,
        overflow: "hidden",
        // Prevent text from escaping the frame
        wordBreak: "break-word",
      }}
    >
      {children}
    </div>
  );
}
