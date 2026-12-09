"use client";

import { ArrowDownRight, ArrowRight, Sparkles } from "lucide-react";
import { useEffect, useRef } from "react";
import { ensureGsapRegistered, gsap, isReducedMotionPreferred } from "@/animations/gsapConfig";
import { BackendStatusBadge } from "@/components/BackendStatusBadge";
import { GoldButton } from "@/components/GoldButton";
import { HeroCanvas } from "@/components/HeroCanvas";

/**
 * Full-screen cinematic hero section with Three.js particle horizon and GSAP entrance.
 */
export function HeroSection() {
  const heroRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    const el = heroRef.current;
    if (!el) return;

    ensureGsapRegistered();
    if (isReducedMotionPreferred()) {
      gsap.set(el.querySelectorAll("[data-hero-anim]"), {
        opacity: 1,
        y: 0,
        clearProps: "transform",
      });
      return;
    }

    const ctx = gsap.context(() => {
      gsap.fromTo(
        "[data-hero-anim]",
        { opacity: 0, y: 26 },
        {
          opacity: 1,
          y: 0,
          duration: 0.9,
          stagger: 0.11,
          ease: "power3.out",
          delay: 0.08,
        }
      );
    }, el);

    return () => ctx.revert();
  }, []);

  return (
    <section
      id="hero"
      ref={heroRef}
      className="relative flex min-h-screen flex-col justify-center overflow-hidden pt-24 pb-16"
    >
      <HeroCanvas />

      <div className="relative z-10 mx-auto w-full max-w-7xl px-6 lg:px-10">
        <div className="max-w-4xl">
          <div
            data-hero-anim
            className="mb-7 flex flex-wrap items-center gap-3 opacity-0"
          >
            <span className="inline-flex items-center gap-2 rounded-full border border-[#ead5ad]/25 bg-[#12141a]/85 px-4 py-1.5 font-mono-tech text-[11px] uppercase tracking-[0.22em] text-[#ead5ad]">
              <Sparkles className="h-3.5 w-3.5 text-[#c8a464]" aria-hidden="true" />
              Smart Stock Trend Analyzer 2.0
            </span>
            <BackendStatusBadge />
          </div>

          <h1
            data-hero-anim
            className="font-display text-5xl font-semibold leading-[1.03] tracking-tight text-[#f4efe6] opacity-0 sm:text-6xl lg:text-[5.25rem]"
          >
            Explainable Equity
            <span className="text-gold-gradient block">
              Intelligence &amp; Simulation.
            </span>
          </h1>

          <p
            data-hero-anim
            className="mt-7 max-w-2xl text-base leading-relaxed text-[#b5afa4] opacity-0 sm:text-lg"
          >
            Decode historical equity movements with deterministic moving-average logic,
            multi-stock Base-100 comparisons, hypothetical buy-and-hold portfolio testing,
            and structured SQLite &amp; Markdown reporting—engineered for complete analytical transparency.
          </p>

          <div
            data-hero-anim
            className="mt-10 flex flex-wrap items-center gap-4 opacity-0"
          >
            <GoldButton href="/dashboard" variant="primary">
              Explore Dashboard
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </GoldButton>
            <GoldButton href="#about" variant="secondary">
              Learn More
              <ArrowDownRight className="h-4 w-4 text-[#c8a464]" aria-hidden="true" />
            </GoldButton>
          </div>

          <div
            data-hero-anim
            className="mt-14 grid max-w-2xl grid-cols-2 gap-6 border-t border-[#ead5ad]/15 pt-7 opacity-0 sm:grid-cols-3"
          >
            <div>
              <p className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-[#7b776e]">
                Analytics Engine
              </p>
              <p className="mt-1.5 text-sm font-medium text-[#f4efe6]">
                Phases 1–7 Python Core
              </p>
            </div>
            <div>
              <p className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-[#7b776e]">
                Trend Methodology
              </p>
              <p className="mt-1.5 text-sm font-medium text-[#f4efe6]">
                SMA-20 / 50 Rule-Based
              </p>
            </div>
            <div className="col-span-2 sm:col-span-1">
              <p className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-[#7b776e]">
                Design Philosophy
              </p>
              <p className="mt-1.5 text-sm font-medium text-[#ead5ad]">
                Educational · Zero Fabrication
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Scroll cue */}
      <div className="pointer-events-none absolute inset-x-0 bottom-7 z-10 flex justify-center">
        <div className="flex flex-col items-center gap-2 text-[10px] font-mono-tech uppercase tracking-[0.25em] text-[#7b776e]">
          <span>Scroll</span>
          <span className="h-7 w-px bg-gradient-to-b from-[#c8a464]/70 to-transparent" />
        </div>
      </div>
    </section>
  );
}
