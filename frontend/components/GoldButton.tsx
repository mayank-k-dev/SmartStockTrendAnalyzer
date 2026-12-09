"use client";

import Link from "next/link";
import { motion } from "framer-motion";
import type { ReactNode } from "react";
import { buttonMotionProps } from "@/animations/motionVariants";

interface GoldButtonProps {
  children: ReactNode;
  href?: string;
  onClick?: () => void;
  variant?: "primary" | "secondary";
  className?: string;
  ariaLabel?: string;
}

/**
 * Signature champagne-gold & obsidian interactive button powered by Framer Motion.
 */
export function GoldButton({
  children,
  href,
  onClick,
  variant = "primary",
  className = "",
  ariaLabel,
}: GoldButtonProps) {
  const baseClasses =
    "inline-flex items-center justify-center gap-2.5 rounded-full px-6 py-3 text-sm font-medium tracking-wide transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#ead5ad] focus-visible:ring-offset-2 focus-visible:ring-offset-[#0a0b0e]";

  const variantClasses =
    variant === "primary"
      ? "bg-gradient-to-r from-[#ead5ad] via-[#c8a464] to-[#b58c4b] text-[#090a0d] font-semibold shadow-[0_10px_30px_-10px_rgba(200,164,100,0.55)] hover:from-[#f3e4c6] hover:to-[#cfa96a]"
      : "border border-[#ead5ad]/30 bg-[#12141a]/80 text-[#f4efe6] hover:border-[#ead5ad]/60 hover:bg-[#191c24]";

  const composed = `${baseClasses} ${variantClasses} ${className}`;

  if (href) {
    return (
      <motion.div {...buttonMotionProps} className="inline-block">
        <Link href={href} aria-label={ariaLabel} className={composed}>
          {children}
        </Link>
      </motion.div>
    );
  }

  return (
    <motion.button
      type="button"
      onClick={onClick}
      aria-label={ariaLabel}
      className={composed}
      {...buttonMotionProps}
    >
      {children}
    </motion.button>
  );
}
