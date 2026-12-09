import type { ChartOptions, DeepPartial } from "lightweight-charts";
import { ColorType, CrosshairMode } from "lightweight-charts";

export const SERIES_PALETTE = [
  "#ead5ad", // Champagne Gold
  "#68b88a", // Emerald Sage
  "#74a9f5", // Soft Cobalt
  "#e08b67", // Warm Copper
  "#b894f6", // Muted Amethyst
  "#5ac8fa", // Ice Cyan
] as const;

export function createObsidianChartOptions(
  width: number,
  height = 340
): DeepPartial<ChartOptions> {
  return {
    width,
    height,
    layout: {
      background: { type: ColorType.Solid, color: "#0b0c10" },
      textColor: "#b5afa4",
      fontFamily: '"JetBrains Mono", ui-monospace, monospace',
      fontSize: 11,
    },
    grid: {
      vertLines: { color: "rgba(234, 213, 173, 0.05)" },
      horzLines: { color: "rgba(234, 213, 173, 0.06)" },
    },
    crosshair: {
      mode: CrosshairMode.Normal,
      vertLine: {
        color: "rgba(200, 164, 100, 0.45)",
        labelBackgroundColor: "#1c1f28",
      },
      horzLine: {
        color: "rgba(200, 164, 100, 0.45)",
        labelBackgroundColor: "#1c1f28",
      },
    },
    rightPriceScale: {
      borderColor: "rgba(234, 213, 173, 0.14)",
    },
    timeScale: {
      borderColor: "rgba(234, 213, 173, 0.14)",
      timeVisible: false,
      rightOffset: 3,
    },
    handleScroll: {
      mouseWheel: true,
      pressedMouseMove: true,
      horzTouchDrag: true,
      vertTouchDrag: false,
    },
    handleScale: {
      axisPressedMouseMove: true,
      mouseWheel: true,
      pinch: true,
    },
  };
}
