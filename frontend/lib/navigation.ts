export interface NavItem {
  label: string;
  href: string;
  sectionId?: string;
}

export const NAV_ITEMS: NavItem[] = [
  { label: "Home", href: "/", sectionId: "hero" },
  { label: "Dashboard", href: "/dashboard" },
  { label: "Stock Analysis", href: "/#market-intelligence", sectionId: "market-intelligence" },
  { label: "Stock Comparison", href: "/#compare-stocks", sectionId: "compare-stocks" },
  { label: "Portfolio Simulator", href: "/#portfolio-simulation", sectionId: "portfolio-simulation" },
  { label: "Reports", href: "/#data-and-reports", sectionId: "data-and-reports" },
];
