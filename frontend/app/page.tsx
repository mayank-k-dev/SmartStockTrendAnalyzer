import { Footer } from "@/components/Footer";
import { Navbar } from "@/components/Navbar";
import { AboutSection } from "@/sections/AboutSection";
import { DataReportsSection } from "@/sections/DataReportsSection";
import { FinalCtaSection } from "@/sections/FinalCtaSection";
import { HeroSection } from "@/sections/HeroSection";
import { MarketIntelligenceSection } from "@/sections/MarketIntelligenceSection";
import { PortfolioSimulationSection } from "@/sections/PortfolioSimulationSection";
import { StockComparisonSection } from "@/sections/StockComparisonSection";

/**
 * Landing page presenting the cinematic Smart Stock Trend Analyzer 2.0 experience.
 */
export default function HomePage() {
  return (
    <div className="min-h-screen bg-[#0a0b0e] text-[#f4efe6]">
      <Navbar />
      <main>
        <HeroSection />
        <AboutSection />
        <MarketIntelligenceSection />
        <StockComparisonSection />
        <PortfolioSimulationSection />
        <DataReportsSection />
        <FinalCtaSection />
      </main>
      <Footer />
    </div>
  );
}
