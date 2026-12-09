"use client";

import type { IChartApi } from "lightweight-charts";
import { AreaSeries, LineSeries, createChart } from "lightweight-charts";
import { Maximize2 } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { createObsidianChartOptions } from "@/components/charts/chartTheme";
import type { TimeSeriesPoint } from "@/types/dashboard";

interface PriceAndSmaChartProps {
  symbol: string;
  series: TimeSeriesPoint[];
  showMovingAverages?: boolean;
  height?: number;
}

interface CrosshairReadout {
  date: string;
  close?: number;
  sma20?: number | null;
  sma50?: number | null;
}

/**
 * Interactive TradingView Lightweight Chart for historical Close price with optional
 * toggleable 20-day and 50-day Simple Moving Averages.
 */
export function PriceAndSmaChart({
  symbol,
  series,
  showMovingAverages = true,
  height = 350,
}: PriceAndSmaChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const [showSma20, setShowSma20] = useState(true);
  const [showSma50, setShowSma50] = useState(true);
  const [readout, setReadout] = useState<CrosshairReadout | null>(null);

  const sma20Points = useMemo(
    () =>
      series
        .filter((p) => p.sma_20 !== null)
        .map((p) => ({ time: p.date, value: p.sma_20 as number })),
    [series]
  );

  const sma50Points = useMemo(
    () =>
      series
        .filter((p) => p.sma_50 !== null)
        .map((p) => ({ time: p.date, value: p.sma_50 as number })),
    [series]
  );

  const pointLookup = useMemo(() => {
    const map = new Map<string, TimeSeriesPoint>();
    for (const row of series) {
      map.set(row.date, row);
    }
    return map;
  }, [series]);

  useEffect(() => {
    const container = containerRef.current;
    if (!container || series.length === 0) return;

    const chart = createChart(
      container,
      createObsidianChartOptions(container.clientWidth || 600, height)
    );
    chartRef.current = chart;

    const closeSeries = chart.addSeries(AreaSeries, {
      lineColor: "#ead5ad",
      topColor: "rgba(234, 213, 173, 0.24)",
      bottomColor: "rgba(234, 213, 173, 0.01)",
      lineWidth: 2,
      title: `${symbol} Close`,
    });
    closeSeries.setData(series.map((p) => ({ time: p.date, value: p.close })));

    if (showMovingAverages && showSma20 && sma20Points.length > 0) {
      const s20 = chart.addSeries(LineSeries, {
        color: "#68b88a",
        lineWidth: 2,
        title: "SMA 20",
      });
      s20.setData(sma20Points);
    }

    if (showMovingAverages && showSma50 && sma50Points.length > 0) {
      const s50 = chart.addSeries(LineSeries, {
        color: "#74a9f5",
        lineWidth: 2,
        title: "SMA 50",
      });
      s50.setData(sma50Points);
    }

    chart.timeScale().fitContent();

    chart.subscribeCrosshairMove((param) => {
      if (!param.time || typeof param.time !== "string") {
        setReadout(null);
        return;
      }
      const row = pointLookup.get(param.time);
      if (row) {
        setReadout({
          date: row.date,
          close: row.close,
          sma20: row.sma_20,
          sma50: row.sma_50,
        });
      }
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
  }, [
    height,
    pointLookup,
    series,
    showMovingAverages,
    showSma20,
    showSma50,
    sma20Points,
    sma50Points,
    symbol,
  ]);

  const latest = series[series.length - 1];
  const display = readout ?? (latest
    ? { date: latest.date, close: latest.close, sma20: latest.sma_20, sma50: latest.sma_50 }
    : null);

  return (
    <div className="panel-obsidian rounded-2xl p-5">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#ead5ad]/10 pb-3.5">
        <div>
          <h3 className="font-display text-xl font-semibold text-[#f4efe6]">
            {showMovingAverages ? "Closing Price & Moving Averages" : "Historical Closing Price"}
          </h3>
          {display ? (
            <div className="mt-1 flex flex-wrap items-center gap-4 font-mono-tech text-xs text-[#b5afa4]">
              <span>{display.date}</span>
              <span className="text-[#ead5ad]">
                Close: {display.close?.toFixed(2) ?? "N/A"}
              </span>
              {showMovingAverages && (
                <>
                  <span className="text-[#7ad0a0]">
                    SMA 20: {display.sma20 !== null && display.sma20 !== undefined ? display.sma20.toFixed(2) : "Unavailable"}
                  </span>
                  <span className="text-[#8fc0ff]">
                    SMA 50: {display.sma50 !== null && display.sma50 !== undefined ? display.sma50.toFixed(2) : "Unavailable"}
                  </span>
                </>
              )}
            </div>
          ) : null}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {showMovingAverages && (
            <>
              <button
                type="button"
                onClick={() => setShowSma20((prev) => !prev)}
                disabled={sma20Points.length === 0}
                className={`rounded-lg border px-2.5 py-1 font-mono-tech text-[11px] transition ${
                  sma20Points.length === 0
                    ? "cursor-not-allowed border-white/10 text-[#6d6a63]"
                    : showSma20
                    ? "border-[#68b88a]/45 bg-[#68b88a]/15 text-[#7ad0a0]"
                    : "border-white/15 bg-white/5 text-[#9b958a]"
                }`}
              >
                SMA 20 {sma20Points.length === 0 ? "(<20d)" : ""}
              </button>
              <button
                type="button"
                onClick={() => setShowSma50((prev) => !prev)}
                disabled={sma50Points.length === 0}
                className={`rounded-lg border px-2.5 py-1 font-mono-tech text-[11px] transition ${
                  sma50Points.length === 0
                    ? "cursor-not-allowed border-white/10 text-[#6d6a63]"
                    : showSma50
                    ? "border-[#74a9f5]/45 bg-[#74a9f5]/15 text-[#8fc0ff]"
                    : "border-white/15 bg-white/5 text-[#9b958a]"
                }`}
              >
                SMA 50 {sma50Points.length === 0 ? "(<50d)" : ""}
              </button>
            </>
          )}
          <button
            type="button"
            onClick={() => chartRef.current?.timeScale().fitContent()}
            className="inline-flex items-center gap-1 rounded-lg border border-[#ead5ad]/20 bg-[#12141b] px-2.5 py-1 font-mono-tech text-[11px] text-[#ead5ad] transition hover:border-[#ead5ad]/50"
            title="Reset zoom to fit all trading days"
          >
            <Maximize2 className="h-3 w-3" aria-hidden="true" />
            Fit
          </button>
        </div>
      </div>

      <div ref={containerRef} className="mt-4 w-full overflow-hidden rounded-xl" />
    </div>
  );
}
