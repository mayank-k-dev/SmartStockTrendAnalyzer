"use client";

import type { IChartApi } from "lightweight-charts";
import { AreaSeries, LineSeries, LineStyle, createChart } from "lightweight-charts";
import { Maximize2 } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { createObsidianChartOptions } from "@/components/charts/chartTheme";
import { formatPrice } from "@/lib/formatters";
import type { PortfolioHistoryPoint } from "@/types/dashboard";

interface PortfolioValueChartProps {
  series: PortfolioHistoryPoint[];
  height?: number;
}

/**
 * Interactive chart plotting simulated hypothetical Portfolio Value against the
 * equally weighted benchmark over time.
 */
export function PortfolioValueChart({ series, height = 350 }: PortfolioValueChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const [hovered, setHovered] = useState<PortfolioHistoryPoint | null>(null);

  const byDate = useMemo(() => {
    const map = new Map<string, PortfolioHistoryPoint>();
    for (const pt of series) {
      map.set(pt.date, pt);
    }
    return map;
  }, [series]);

  useEffect(() => {
    const container = containerRef.current;
    if (!container || series.length === 0) return;

    const chart = createChart(
      container,
      createObsidianChartOptions(container.clientWidth || 640, height)
    );
    chartRef.current = chart;

    const portfolioArea = chart.addSeries(AreaSeries, {
      lineColor: "#ead5ad",
      topColor: "rgba(234, 213, 173, 0.28)",
      bottomColor: "rgba(234, 213, 173, 0.02)",
      lineWidth: 2,
      title: "Weighted Portfolio",
    });
    portfolioArea.setData(series.map((p) => ({ time: p.date, value: p.Portfolio_Value })));

    const benchmarkLine = chart.addSeries(LineSeries, {
      color: "#74a9f5",
      lineWidth: 2,
      lineStyle: LineStyle.Dashed,
      title: "Equal-Weight Benchmark",
    });
    benchmarkLine.setData(series.map((p) => ({ time: p.date, value: p.Benchmark_Value })));

    chart.timeScale().fitContent();

    chart.subscribeCrosshairMove((param) => {
      if (!param.time || typeof param.time !== "string") {
        setHovered(null);
        return;
      }
      const match = byDate.get(param.time);
      if (match) setHovered(match);
    });

    const observer = new ResizeObserver((entries) => {
      for (const entry of entries) {
        if (entry.contentRect.width > 0) {
          chart.applyOptions({ width: entry.contentRect.width });
        }
      }
    });
    observer.observe(container);

    return () => {
      observer.disconnect();
      chart.remove();
      chartRef.current = null;
    };
  }, [byDate, height, series]);

  const active = hovered ?? series[series.length - 1] ?? null;

  return (
    <div className="panel-obsidian rounded-2xl p-5">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#ead5ad]/10 pb-3.5">
        <div>
          <h3 className="font-display text-xl font-semibold text-[#f4efe6]">
            Hypothetical Portfolio Value vs. Equal-Weight Benchmark
          </h3>
          {active ? (
            <div className="mt-1 flex flex-wrap items-center gap-4 font-mono-tech text-xs">
              <span className="text-[#9b958a]">{active.date}</span>
              <span className="text-[#ead5ad]">
                Portfolio: {formatPrice(active.Portfolio_Value)}
              </span>
              <span className="text-[#8fc0ff]">
                Equal-Weight Benchmark: {formatPrice(active.Benchmark_Value)}
              </span>
            </div>
          ) : null}
        </div>

        <button
          type="button"
          onClick={() => chartRef.current?.timeScale().fitContent()}
          className="inline-flex items-center gap-1 rounded-lg border border-[#ead5ad]/20 bg-[#12141b] px-2.5 py-1 font-mono-tech text-[11px] text-[#ead5ad] transition hover:border-[#ead5ad]/50"
        >
          <Maximize2 className="h-3 w-3" aria-hidden="true" />
          Fit
        </button>
      </div>

      <div ref={containerRef} className="mt-4 w-full overflow-hidden rounded-xl" />
    </div>
  );
}
