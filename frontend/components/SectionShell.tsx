"use client";

import { useEffect, useRef, type ReactNode } from "react";
import { initSectionAnimations } from "@/animations/gsapConfig";

interface SectionShellProps {
  id: string;
  eyebrow: string;
  title: string;
  description?: string;
  children: ReactNode;
  className?: string;
}

/**
 * Consistent editorial section wrapper wiring GSAP ScrollTrigger reveals cleanly.
 */
export function SectionShell({
  id,
  eyebrow,
  title,
  description,
  children,
  className = "",
}: SectionShellProps) {
  const sectionRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    const el = sectionRef.current;
    if (!el) return;
    return initSectionAnimations(el);
  }, []);

  return (
    <section
      id={id}
      ref={sectionRef}
      className={`relative scroll-mt-24 border-t border-[#ead5ad]/10 py-24 sm:py-32 ${className}`}
    >
      <div className="mx-auto max-w-7xl px-6 lg:px-10">
        <div data-reveal className="max-w-3xl">
          <p className="font-mono-tech text-xs uppercase tracking-[0.26em] text-[#c8a464]">
            {eyebrow}
          </p>
          <h2 className="font-display mt-4 text-4xl font-semibold leading-[1.1] tracking-tight text-[#f4efe6] sm:text-5xl">
            {title}
          </h2>
          {description && (
            <p className="mt-5 text-base leading-relaxed text-[#b5afa4] sm:text-lg">
              {description}
            </p>
          )}
        </div>

        <div className="mt-14">{children}</div>
      </div>
    </section>
  );
}
