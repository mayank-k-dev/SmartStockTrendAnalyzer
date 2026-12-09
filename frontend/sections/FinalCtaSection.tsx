"use client";

import { ArrowRight } from "lucide-react";
import { useEffect, useRef } from "react";
import { initSectionAnimations } from "@/animations/gsapConfig";
import { GoldButton } from "@/components/GoldButton";

/**
 * Final CTA band inviting visitors into the Stage 4-ready Dashboard workspace.
 */
export function FinalCtaSection() {
  const ctaRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    const el = ctaRef.current;
    if (!el) return;
    return initSectionAnimations(el);
  }, []);

  return (
    <section
      ref={ctaRef}
      className="relative overflow-hidden border-t border-[#ead5ad]/15 bg-[#07080b] py-24 sm:py-32"
    >
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0"
        style={{
          background:
            "radial-gradient(ellipse 60% 60% at 50% 50%, rgba(200,164,100,0.12), transparent 72%)",
        }}
      />

      <div className="relative z-10 mx-auto max-w-4xl px-6 text-center lg:px-10">
        <div data-reveal>
          <p className="font-mono-tech text-xs uppercase tracking-[0.26em] text-[#c8a464]">
            Ready For Interactive Analytics
          </p>
          <h2 className="font-display mt-4 text-4xl font-semibold leading-tight text-[#f4efe6] sm:text-5xl">
            Step into the Smart Stock Dashboard Workspace.
          </h2>
          <p className="mx-auto mt-5 max-w-2xl text-base leading-relaxed text-[#b5afa4]">
            Verify live FastAPI connectivity, browse supported NSE preset tickers,
            and inspect the Stage 4 analytics architecture—while keeping the full
            Streamlit app and CLI tools ready whenever you need them.
          </p>
          <div className="mt-9 flex flex-wrap items-center justify-center gap-4">
            <GoldButton href="/dashboard" variant="primary">
              Explore Dashboard
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </GoldButton>
            <GoldButton href="#hero" variant="secondary">
              Back to Top
            </GoldButton>
          </div>
        </div>
      </div>
    </section>
  );
}
