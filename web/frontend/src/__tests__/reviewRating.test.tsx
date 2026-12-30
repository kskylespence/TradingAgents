/**
 * A decision the engine could not read a rating from arrives as "REVIEW".
 * It must be shown as needing a look, never as one of the five ratings.
 */
import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

const completedRun = {
  id: "r1",
  ticker: "TSM",
  asset_type: "stock",
  analysis_date: "2026-12-26",
  status: "completed",
  rating: "REVIEW",
  llm_provider: "ollama",
  research_depth: 1,
  started_at: "2026-12-26T12:00:00Z",
  finished_at: "2026-12-26T12:01:00Z",
  created_at: "2026-12-26T12:00:00Z",
  elapsed_seconds: 60,
  analysts: ["market"],
  quick_think_llm: "q",
  deep_think_llm: "d",
  thinking_config: null,
  output_language: "English",
  checkpoint_enabled: false,
  decision_full: "The committee was split.",
  report_dir: "/r",
  error_message: null,
  stats: null,
  resumable: false,
};

const shown = vi.hoisted(() => ({ rating: "REVIEW" }));

vi.mock("@/hooks/useRun", () => ({
  useRun: () => ({
    run: { ...completedRun, rating: shown.rating },
    agents: [],
    messages: [],
    reportSections: { final_trade_decision: "The committee was split." },
    toolCalls: [],
    investmentDebate: undefined,
    riskDebate: undefined,
    analystWallTimes: {},
    stats: undefined,
    progress: 1,
    finalRating: shown.rating,
    runStatus: "completed",
    errorMessage: undefined,
    sseState: "closed",
    reconnect: () => {},
  }),
}));

vi.mock("@/hooks/useHistory", () => ({
  useHistory: () => ({
    data: { pages: [{ items: [completedRun], next_cursor: null }] },
    isLoading: false,
    isError: false,
    error: null,
    fetchNextPage: vi.fn(),
    hasNextPage: false,
    isFetchingNextPage: false,
    refetch: vi.fn(),
  }),
}));

import { DecisionBadge } from "@/components/DecisionBadge";
import History from "@/routes/History";
import RunView from "@/routes/RunView";

function renderAt(path: string) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/runs/:runId" element={<RunView />} />
          <Route path="/history" element={<History />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("a decision without a readable rating", () => {
  it("has a badge that asks for review", () => {
    render(<DecisionBadge rating="REVIEW" />);
    expect(screen.getByText("Needs review")).toBeTruthy();
    expect(screen.getByLabelText("No clear rating: needs review")).toBeTruthy();
  });

  it("leaves the five ratings as they were", () => {
    render(<DecisionBadge rating="Hold" />);
    expect(screen.getByText("Hold")).toBeTruthy();
    expect(screen.getByLabelText("Recommendation: Hold")).toBeTruthy();
  });

  it("is listed in the history as needing review", () => {
    renderAt("/history");
    expect(screen.getByText("Needs review")).toBeTruthy();
    expect(screen.queryByText("REVIEW")).toBeNull();
  });

  it("is explained on the run page", () => {
    shown.rating = "REVIEW";
    renderAt("/runs/r1");
    expect(screen.getAllByText("Needs review").length).toBeGreaterThan(0);
    expect(screen.getByText(/does not state a clear rating/i)).toBeTruthy();
  });

  it("is not claimed on a run that has a rating", () => {
    shown.rating = "Hold";
    renderAt("/runs/r1");
    expect(screen.queryByText(/does not state a clear rating/i)).toBeNull();
  });
});
