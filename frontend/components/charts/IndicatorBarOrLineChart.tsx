"use client";

import type { IChartApi } from "lightweight-charts";
import { AreaSeries, HistogramSeries, createChart } from "lightweight-charts";
import { Maximize2 } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { createObsidianChartOptions } from "@/components/charts/chartTheme";
import { formatCompactNumber } from "@/lib/formatters";
import type { TimeSeriesPoint } from "@/types/dashboard";

type IndicatorKind = "daily_return" | "rolling_volatility" | "volume";

interface IndicatorBarOrLineChartProps {
  title: string;
  subtitle: string;
  kind: IndicatorKind;
  series: TimeSeriesPoint[];
  height?: number;
}

/**
 * Interactive single-indicator chart rendering Daily Returns (%), Rolling
 * Volatility (%), or Trading Volume, gracefully reporting unavailable windows.
 */
export function IndicatorBarOrLineChart({
  title,
  subtitle,
  kind,
  series,
  height = 280,
}: IndicatorBarOrLineChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const [hovered, setHovered] = useState<{ date: string; displayValue: string } | null>(
    null
  );

  const chartData = useMemo(() => {
    const items: Array<{ time: string; value: number; color?: string }> = [];
    for (const row of series) {
      if (kind === "daily_return" && row.daily_return !== null) {
        const pct = row.daily_return * 100;
        items.push({
          time: row.date,
          value: pct,
          color: pct >= 0 ? "rgba(104, 184, 138, 0.85)" : "rgba(209, 107, 107, 0.85)",
        });
      } else if (kind === "rolling_volatility" && row.rolling_volatility !== null) {
        items.push({
          time: row.date,
          value: row.rolling_volatility * 100,
        });
      } else if (kind === "volume" && row.volume !== null && row.volume > 0) {
        items.push({
          time: row.date,
          value: row.volume,
          color: "rgba(200, 164, 100, 0.55)",
        });
      }
    }
    return items;
  }, [kind, series]);

  const valueByDate = useMemo(() => {
    const map = new Map<string, number>();
    for (const item of chartData) {
      map.set(item.time, item.value);
    }
    return map;
  }, [chartData]);

  useEffect(() => {
    const container = containerRef.current;
    if (!container || chartData.length === 0) return;

    const chart = createChart(
      container,
      createObsidianChartOptions(container.clientWidth || 500, height)
    );
    chartRef.current = chart;

    if (kind === "rolling_volatility") {
      const volSeries = chart.addSeries(AreaSeries, {
        lineColor: "#d4a656",
        topColor: "rgba(212, 166, 86, 0.25)",
        bottomColor: "rgba(212, 166, 86, 0.01)",
        lineWidth: 2,
      });
      volSeries.setData(chartData.map(({ time, value }) => ({ time, value })));
    } else {
      const hist = chart.addSeries(HistogramSeries, {
        base: 0,
      });
      hist.setData(chartData);
    }

    chart.timeScale().fitContent();

    chart.subscribeCrosshairMove((param) => {
      if (!param.time || typeof param.time !== "string") {
        setHovered(null);
        return;
      }
      const val = valueByDate.get(param.time);
      if (val === undefined) return;
      const formatted =
        kind === "volume"
          ? formatCompactNumber(val)
          : `${val >= 0 && kind === "daily_return" ? "+" : ""}${val.toFixed(2)}%`;
      setHovered({ date: param.time, displayValue: formatted });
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
  }, [chartData, height, kind, valueByDate]);

  const latestItem = chartData[chartData.length - 1];
  const fallbackReadout = latestItem
    ? {
        date: latestItem.time,
        displayValue:
          kind === "volume"
            ? formatCompactNumber(latestItem.value)
            : `${latestItem.value >= 0 && kind === "daily_return" ? "+" : ""}${latestItem.value.toFixed(2)}%`,
      }
    : null;
  const shown = hovered ?? fallbackReadout;

  return (
    <div className="panel-obsidian rounded-2xl p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#ead5ad]/10 pb-3">
        <div>
          <h3 className="font-display text-lg font-semibold text-[#f4efe6]">{title}</h3>
          <p className="text-xs text-[#8d887e]">{subtitle}</p>
        </div>
        <div className="flex items-center gap-2">
          {shown ? (
            <span className="font-mono-tech text-xs text-[#ead5ad]">
              {shown.date}: {shown.displayValue}
            </span>
          ) : null}
          {chartData.length > 0 ? (
            <button
              type="button"
              onClick={() => chartRef.current?.timeScale().fitContent()}
              className="inline-flex items-center gap-1 rounded-lg border border-[#ead5ad]/20 bg-[#12141b] px-2 py-1 font-mono-tech text-[11px] text-[#ead5ad] transition hover:border-[#ead5ad]/50"
            >
              <Maximize2 className="h-3 w-3" aria-hidden="true" />
              Fit
            </button>
          ) : null}
        </div>
      </div>

      {chartData.length === 0 ? (
        <div className="mt-4 flex h-[220px] items-center justify-center rounded-xl border border-dashed border-[#ead5ad]/15 bg-[#0c0d12] p-6 text-center text-xs text-[#b5afa4]">
          {kind === "rolling_volatility"
            ? "20-day rolling volatility requires at least 21 trading days. Select a longer lookback period."
            : kind === "volume"
            ? "No positive trading volume records are available for this dataset."
            : "At least 2 trading days are required to compute daily returns."}
        </div>
      ) : (
        <div ref={containerRef} className="mt-3 w-full overflow-hidden rounded-xl" />
      )}
    </div>
  );
}
