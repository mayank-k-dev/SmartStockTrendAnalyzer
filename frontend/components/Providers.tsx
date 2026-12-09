"use client";

import type { ReactNode } from "react";
import { MotionConfig } from "framer-motion";

/**
 * Client-side providers wrapping Framer Motion with OS reduced-motion support.
 */
export function Providers({ children }: { children: ReactNode }) {
  return <MotionConfig reducedMotion="user">{children}</MotionConfig>;
}
