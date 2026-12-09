/** Pure UI formatting and form-validation helpers (no analytics calculation duplication). */

export const ALLOCATION_TOLERANCE_PCT = 0.01;
const TICKER_REGEX = /^[A-Z0-9^.=_-]{1,20}$/;

export function normalizeTicker(raw: string): string {
  return raw.trim().toUpperCase();
}

export function validateTickerSymbol(raw: string): { valid: boolean; symbol: string; error?: string } {
  const symbol = normalizeTicker(raw);
  if (!symbol) {
    return { valid: false, symbol, error: "Enter a stock ticker symbol (e.g., RELIANCE.NS or AAPL)." };
  }
  if (!TICKER_REGEX.test(symbol)) {
    return {
      valid: false,
      symbol,
      error: "Ticker may only contain letters, digits, ., -, _, =, or ^ (max 20 chars).",
    };
  }
  return { valid: true, symbol };
}

export function parseSymbolListInput(rawText: string): string[] {
  const seen = new Set<string>();
  const result: string[] = [];
  for (const part of rawText.split(/[\s,]+/)) {
    const cleaned = normalizeTicker(part);
    if (cleaned && !seen.has(cleaned)) {
      seen.add(cleaned);
      result.push(cleaned);
    }
  }
  return result;
}

export interface AllocationInputRow {
  symbol: string;
  weightPct: number;
}

export function validateAllocationInputs(rows: AllocationInputRow[]): {
  valid: boolean;
  totalPct: number;
  error?: string;
} {
  if (rows.length < 2) {
    return {
      valid: false,
      totalPct: rows.reduce((sum, r) => sum + (Number.isFinite(r.weightPct) ? r.weightPct : 0), 0),
      error: "Select at least two stocks to run a portfolio simulation.",
    };
  }

  let totalPct = 0;
  const seen = new Set<string>();

  for (const row of rows) {
    const check = validateTickerSymbol(row.symbol);
    if (!check.valid) {
      return { valid: false, totalPct, error: check.error };
    }
    if (seen.has(check.symbol)) {
      return { valid: false, totalPct, error: `Duplicate symbol '${check.symbol}' in allocation list.` };
    }
    seen.add(check.symbol);

    if (!Number.isFinite(row.weightPct) || row.weightPct < 0) {
      return {
        valid: false,
        totalPct,
        error: `Allocation for ${check.symbol} must be a non-negative percentage.`,
      };
    }
    totalPct += row.weightPct;
  }

  if (Math.abs(totalPct - 100) > ALLOCATION_TOLERANCE_PCT) {
    return {
      valid: false,
      totalPct,
      error: `Allocations sum to ${totalPct.toFixed(2)}%, which must equal 100.00% (±${ALLOCATION_TOLERANCE_PCT}%).`,
    };
  }

  return { valid: true, totalPct, error: undefined };
}

export function formatPrice(value: number | null | undefined, currency?: string): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "Unavailable";
  }
  const formatted = new Intl.NumberFormat("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(value);
  return currency ? `${currency} ${formatted}` : formatted;
}

export function formatSignedPercent(decimalValue: number | null | undefined): string {
  if (decimalValue === null || decimalValue === undefined || !Number.isFinite(decimalValue)) {
    return "Unavailable";
  }
  const pct = decimalValue * 100;
  const sign = pct > 0 ? "+" : "";
  return `${sign}${pct.toFixed(2)}%`;
}

export function formatPercent(decimalValue: number | null | undefined): string {
  if (decimalValue === null || decimalValue === undefined || !Number.isFinite(decimalValue)) {
    return "Unavailable";
  }
  return `${(decimalValue * 100).toFixed(2)}%`;
}

export function formatCompactNumber(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "Unavailable";
  }
  return new Intl.NumberFormat("en-US", {
    notation: "compact",
    maximumFractionDigits: 2,
  }).format(value);
}

export function getTrendBadgeTheme(label: string | undefined): {
  bg: string;
  border: string;
  text: string;
} {
  if (label === "Uptrend") {
    return {
      bg: "bg-[#68b88a]/15",
      border: "border-[#68b88a]/40",
      text: "text-[#7ad0a0]",
    };
  }
  if (label === "Downtrend") {
    return {
      bg: "bg-[#d16b6b]/15",
      border: "border-[#d16b6b]/40",
      text: "text-[#e58b8b]",
    };
  }
  if (label === "Sideways") {
    return {
      bg: "bg-[#d4a656]/15",
      border: "border-[#d4a656]/40",
      text: "text-[#ead5ad]",
    };
  }
  return {
    bg: "bg-white/5",
    border: "border-white/15",
    text: "text-[#b5afa4]",
  };
}

export function inferDownloadFilename(
  contentDisposition: string | null,
  fallback: string
): string {
  if (!contentDisposition) {
    return fallback;
  }
  const match = /filename="?([^";]+)"?/i.exec(contentDisposition);
  return match?.[1] ? match[1] : fallback;
}
