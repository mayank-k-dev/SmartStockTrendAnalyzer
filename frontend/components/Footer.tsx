import Link from "next/link";
import { NAV_ITEMS } from "@/lib/navigation";

/**
 * Editorial dark footer preserving educational disclosures and navigation links.
 */
export function Footer() {
  return (
    <footer className="border-t border-[#ead5ad]/15 bg-[#060608] py-14 text-sm text-[#7b776e]">
      <div className="mx-auto max-w-7xl px-6 lg:px-10">
        <div className="grid gap-10 md:grid-cols-3">
          <div>
            <p className="font-display text-xl font-semibold text-[#f4efe6]">
              Smart Stock Trend Analyzer
            </p>
            <p className="mt-3 max-w-sm leading-relaxed text-[#b5afa4]">
              Explainable historical equity analytics, multi-stock performance alignment,
              and hypothetical portfolio simulation powered by Python &amp; Next.js.
            </p>
          </div>

          <div>
            <p className="font-mono-tech text-xs uppercase tracking-[0.22em] text-[#c8a464]">
              Navigation
            </p>
            <ul className="mt-4 grid grid-cols-2 gap-2">
              {NAV_ITEMS.map((item) => (
                <li key={item.label}>
                  <Link
                    href={item.href}
                    className="text-[#b5afa4] transition-colors hover:text-[#ead5ad]"
                  >
                    {item.label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <p className="font-mono-tech text-xs uppercase tracking-[0.22em] text-[#c8a464]">
              Educational Notice
            </p>
            <p className="mt-4 leading-relaxed">
              Built strictly for historical analysis and educational demonstration.
              Not financial advice, brokerage integration, or future price prediction.
            </p>
          </div>
        </div>

        <div className="mt-12 flex flex-col items-start justify-between gap-4 border-t border-[#ead5ad]/10 pt-6 text-xs sm:flex-row sm:items-center">
          <p>Smart Stock Trend Analyzer 2.0 — Python FastAPI + Next.js App Router</p>
          <p className="font-mono-tech text-[#8d6e3a]">
            Phases 1–7 Engine Preserved · Stages 1–3 UI Foundation
          </p>
        </div>
      </div>
    </footer>
  );
}
