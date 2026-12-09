"use client";

import { AnimatePresence, motion } from "framer-motion";
import { Menu, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { mobileDrawerVariants } from "@/animations/motionVariants";
import { BackendStatusBadge } from "@/components/BackendStatusBadge";
import { useScrollState } from "@/hooks/useScrollState";
import { NAV_ITEMS } from "@/lib/navigation";

const LANDING_SECTION_IDS = [
  "hero",
  "about",
  "market-intelligence",
  "compare-stocks",
  "portfolio-simulation",
  "data-and-reports",
] as const;

/**
 * Scroll-adaptive top navigation bar with responsive drawer and keyboard support.
 */
export function Navbar() {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);
  const { isScrolled, activeSection } = useScrollState(28, LANDING_SECTION_IDS);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setMobileOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const isNavItemActive = (href: string, sectionId?: string) => {
    if (href === "/dashboard") {
      return pathname.startsWith("/dashboard");
    }
    if (pathname === "/" && sectionId) {
      return activeSection === sectionId;
    }
    return pathname === href;
  };

  return (
    <header
      className={`fixed inset-x-0 top-0 z-50 transition-all duration-300 ${
        isScrolled
          ? "border-b border-[#ead5ad]/15 bg-[#090a0d]/88 py-3 backdrop-blur-xl shadow-[0_12px_36px_-18px_rgba(0,0,0,0.9)]"
          : "border-b border-transparent bg-gradient-to-b from-[#060608]/85 to-transparent py-5"
      }`}
    >
      <div className="mx-auto flex max-w-7xl items-center justify-between px-6 lg:px-10">
        {/* Brand logo and name */}
        <Link
          href="/"
          className="group flex items-center gap-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#ead5ad] rounded-md"
        >
          <span className="flex h-9 w-9 items-center justify-center rounded-lg border border-[#ead5ad]/30 bg-gradient-to-br from-[#1b1e27] to-[#0c0d11] shadow-[inset_0_1px_0_rgba(234,213,173,0.18)] transition-colors group-hover:border-[#ead5ad]/60">
            <svg
              viewBox="0 0 24 24"
              className="h-5 w-5"
              fill="none"
              aria-hidden="true"
            >
              <path
                d="M4 16.5L9.5 11L13.5 14L20 7"
                stroke="#ead5ad"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              <path
                d="M16 7H20V11"
                stroke="#c8a464"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              <line x1="4" y1="20" x2="20" y2="20" stroke="#8d6e3a" strokeWidth="1.2" />
            </svg>
          </span>
          <span className="flex flex-col leading-tight">
            <span className="font-display text-lg font-semibold tracking-wide text-[#f4efe6]">
              Smart Stock
            </span>
            <span className="font-mono-tech text-[10px] uppercase tracking-[0.22em] text-[#c8a464]">
              Trend Analyzer
            </span>
          </span>
        </Link>

        {/* Desktop navigation */}
        <nav aria-label="Primary navigation" className="hidden items-center gap-1 lg:flex">
          {NAV_ITEMS.map((item) => {
            const active = isNavItemActive(item.href, item.sectionId);
            return (
              <Link
                key={item.label}
                href={item.href}
                className={`relative rounded-full px-3.5 py-2 text-xs font-medium tracking-wide transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#ead5ad] ${
                  active
                    ? "text-[#ead5ad]"
                    : "text-[#b5afa4] hover:text-[#f4efe6]"
                }`}
              >
                {item.label}
                {active && (
                  <motion.span
                    layoutId="nav-active-underline"
                    className="absolute inset-x-3.5 bottom-1 h-[1.5px] rounded-full bg-gradient-to-r from-[#ead5ad] to-[#c8a464]"
                    transition={{ duration: 0.25, ease: "easeOut" }}
                  />
                )}
              </Link>
            );
          })}
        </nav>

        {/* Right status badge + mobile menu trigger */}
        <div className="flex items-center gap-3">
          <div className="hidden sm:block">
            <BackendStatusBadge compact />
          </div>

          <button
            type="button"
            onClick={() => setMobileOpen((prev) => !prev)}
            aria-expanded={mobileOpen}
            aria-controls="mobile-navigation-drawer"
            aria-label={mobileOpen ? "Close navigation menu" : "Open navigation menu"}
            className="inline-flex h-10 w-10 items-center justify-center rounded-lg border border-[#ead5ad]/20 bg-[#111318]/90 text-[#f4efe6] transition-colors hover:border-[#ead5ad]/50 lg:hidden focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#ead5ad]"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {/* Mobile navigation drawer */}
      <AnimatePresence>
        {mobileOpen && (
          <motion.div
            id="mobile-navigation-drawer"
            initial="closed"
            animate="open"
            exit="closed"
            variants={mobileDrawerVariants}
            className="border-b border-[#ead5ad]/15 bg-[#0b0c10]/95 px-6 pb-6 pt-3 backdrop-blur-xl lg:hidden"
          >
            <nav aria-label="Mobile navigation" className="flex flex-col gap-1">
              {NAV_ITEMS.map((item) => {
                const active = isNavItemActive(item.href, item.sectionId);
                return (
                  <Link
                    key={item.label}
                    href={item.href}
                    onClick={() => setMobileOpen(false)}
                    className={`rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                      active
                        ? "bg-[#171a22] text-[#ead5ad] border border-[#ead5ad]/25"
                        : "text-[#b5afa4] hover:bg-[#14171f] hover:text-[#f4efe6]"
                    }`}
                  >
                    {item.label}
                  </Link>
                );
              })}
            </nav>
            <div className="mt-4 flex items-center justify-between border-t border-[#ead5ad]/10 pt-4">
              <BackendStatusBadge />
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </header>
  );
}
