"use client";

import type { ReactNode } from "react";
import { Component } from "react";
import { AlertTriangle, RotateCcw } from "lucide-react";

interface Props {
  title?: string;
  children: ReactNode;
}

interface State {
  hasError: boolean;
  errorMessage: string;
}

/**
 * Isolates chart runtime failures (e.g., canvas/WebGL constraints) so the rest
 * of the dashboard remains interactive.
 */
export class ChartErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { hasError: false, errorMessage: "" };
  }

  static getDerivedStateFromError(error: Error): State {
    return {
      hasError: true,
      errorMessage: error?.message || "Unexpected chart rendering error.",
    };
  }

  private handleReset = () => {
    this.setState({ hasError: false, errorMessage: "" });
  };

  render() {
    if (this.state.hasError) {
      return (
        <div className="panel-obsidian flex min-h-[280px] flex-col items-center justify-center rounded-2xl p-6 text-center">
          <AlertTriangle className="h-7 w-7 text-[#d4a656]" aria-hidden="true" />
          <p className="mt-3 text-sm font-medium text-[#f4efe6]">
            {this.props.title ?? "Chart failed to render"}
          </p>
          <p className="mt-1 max-w-md text-xs text-[#b5afa4]">{this.state.errorMessage}</p>
          <button
            type="button"
            onClick={this.handleReset}
            className="mt-4 inline-flex items-center gap-2 rounded-lg border border-[#ead5ad]/30 bg-[#171a21] px-3.5 py-1.5 text-xs font-medium text-[#ead5ad] transition hover:border-[#ead5ad]/60"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            Retry Chart
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
