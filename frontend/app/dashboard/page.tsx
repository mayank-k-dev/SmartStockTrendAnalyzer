"use client";

import { ComparisonSection } from "@/components/dashboard/ComparisonSection";
import {
  DashboardProvider,
  useDashboard,
} from "@/components/dashboard/DashboardContext";
import { DashboardShell } from "@/components/dashboard/DashboardShell";
import { OverviewSection } from "@/components/dashboard/OverviewSection";
import { PortfolioSection } from "@/components/dashboard/PortfolioSection";
import { ReportsSection } from "@/components/dashboard/ReportsSection";
import { SavedDataSection } from "@/components/dashboard/SavedDataSection";
import { SettingsSection } from "@/components/dashboard/SettingsSection";
import { SingleStockSection } from "@/components/dashboard/SingleStockSection";

function DashboardWorkspaceContent() {
  const { activeSection, navigationNonce } = useDashboard();

  switch (activeSection) {
    case "overview":
      return <OverviewSection />;
    case "analysis":
      return <SingleStockSection key={navigationNonce} />;
    case "comparison":
      return <ComparisonSection />;
    case "portfolio":
      return <PortfolioSection />;
    case "saved-data":
      return <SavedDataSection />;
    case "reports":
      return <ReportsSection />;
    case "settings":
      return <SettingsSection />;
  }
}

/**
 * Interactive Financial Analytics Dashboard combining Phases 1-7 through FastAPI.
 */
export default function DashboardPage() {
  return (
    <DashboardProvider>
      <DashboardShell>
        <DashboardWorkspaceContent />
      </DashboardShell>
    </DashboardProvider>
  );
}
