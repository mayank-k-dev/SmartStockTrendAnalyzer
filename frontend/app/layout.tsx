import type { Metadata } from "next";
import { Providers } from "@/components/Providers";
import "./globals.css";

export const metadata: Metadata = {
  title: "Smart Stock Trend Analyzer — Explainable Equity Analytics & Simulation",
  description:
    "A cinematic financial analytics platform combining historical market intelligence, multi-stock comparison, hypothetical portfolio simulation, and automated reporting.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark h-full">
      <body className="min-h-full flex flex-col bg-[#0a0b0e] text-[#f4efe6] selection:bg-[#c8a464]/30 selection:text-[#f6e7c8]">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
