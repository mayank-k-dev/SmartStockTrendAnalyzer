"use client";

import type { IChartApi } from "lightweight-charts";
import { LineSeries, createChart } from "lightweight-charts";
import { Maximize2 } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { SERIES_PALETTE, createObsidianChartOptions } from "@/components/charts/chartTheme";

interface NormalizedComparisonChartProps {
  symbols: string[];
  normalizedSeries: Array<Record<string, number | string | null>>;
  height?: number;
}

/**
 * Interactive multi-stock Base-100 normalized comparison chart built with Lightweight Charts.
 */
export function NormalizedComparisonChart({
  symbols,
  normalizedSeries,
  height = 360,
}: NormalizedComparisonChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const [hoveredRow, setHoveredRow] = useState<Record<string, number | string | null> | null>(
    null
  );

  const rowByDate = useMemo(() => {
    const map = new Map<string, Record<string, number | string | null>>();
    for (const row of normalizedSeries) {
      if (typeof row.date === "string") {
        map.set(row.date, row);
      }
    }
    return map;
  }, [normalizedSeries]);

  useEffect(() => {
    const container = containerRef.current;
    if (!container || normalizedSeries.length === 0 || symbols.length === 0) return;

    const chart = createChart(
      container,
      createObsidianChartOptions(container.clientWidth || 640, height)
    );
    chartRef.current = chart;

    symbols.forEach((sym, index) => {
      const color = SERIES_PALETTE[index % SERIES_PALETTE.length];
      const line = chart.addSeries(LineSeries, {
        color,
        lineWidth: 2,
        title: sym,
      });
      const points = normalizedSeries
        .filter((row) => typeof row.date === "string" && typeof row[sym] === "number")
        .map((row) => ({
          time: row.date as string,
          value: row[sym] as number,
        }));
      line.setData(points);
    });

    chart.timeScale().fitContent();

    chart.subscribeCrosshairMove((param) => {
      if (!param.time || typeof param.time !== "string") {
        setHoveredRow(null);
        return;
      }
      const match = rowByDate.get(param.time);
      if (match) setHoveredRow(match);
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
  }, [height, normalizedSeries, rowByDate, symbols]);

  const activeRow = hoveredRow ?? normalizedSeries[normalizedSeries.length - 1] ?? null;

  return (
    <div className="panel-obsidian rounded-2xl p-5">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#ead5ad]/10 pb-3.5">
        <div>
          <h3 className="font-display text-xl font-semibold text-[#f4efe6]">
            Normalized Relative Performance (Base = 100.0)
          </h3>
          {activeRow ? (
            <div className="mt-1.5 flex flex-wrap items-center gap-3 font-mono-tech text-xs">
              <span className="text-[#9b958a]">{String(activeRow.date)}</span>
              {symbols.map((sym, index) => {
                const color = SERIES_PALETTE[index % SERIES_PALETTE.length];
                const rawVal = activeRow[sym];
                const val = typeof rawVal === "number" ? rawVal.toFixed(2) : "N/A";
                return (
                  <span key={sym} className="inline-flex items-center gap-1.5" style={{ color }}>
                    <span
                      className="h-2 w-2 rounded-full"
                      style={{ backgroundColor: color }}
                      aria-hidden="true"
                    />
                    {sym}: {val}
                  </span>
                );
              })}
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
