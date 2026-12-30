/** The decision text falls back to the one stored with the run. */
import { describe, expect, it, vi } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

const stub = vi.hoisted(() => ({
  events: [] as unknown[],
  run: {} as Record<string, unknown>,
}));

vi.mock("@/lib/sse", () => ({
  useEventSource: () => ({ events: stub.events, state: "closed", close: () => {} }),
}));
vi.mock("@/lib/api", () => ({ api: { get: () => Promise.resolve(stub.run) } }));

import { useRun } from "@/hooks/useRun";

const wrapper = ({ children }: { children: ReactNode }) => (
  <QueryClientProvider
    client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
  >
    {children}
  </QueryClientProvider>
);
const section = (content: string) => ({
  seq: 1,
  type: "report_section",
  section: "final_trade_decision",
  content,
});

describe("useRun decision text", () => {
  it("uses the stored decision when the stream only has a debater's argument", async () => {
    stub.events = [section("### Neutral Analyst Analysis\nsome")];
    stub.run = { status: "completed", rating: "Hold", decision_full: "Overweight\n\nAdd." };
    const { result } = renderHook(() => useRun("r1"), { wrapper });
    await waitFor(() =>
      expect(result.current.reportSections.final_trade_decision).toBe("Overweight\n\nAdd."),
    );
  });

  it("keeps the streamed decision when there is one", async () => {
    stub.events = [section("Sell\n\nstreamed")];
    stub.run = { status: "completed", rating: "Sell", decision_full: "stored" };
    const { result } = renderHook(() => useRun("r1"), { wrapper });
    await waitFor(() => expect(result.current.run).toBeTruthy());
    expect(result.current.reportSections.final_trade_decision).toBe("Sell\n\nstreamed");
  });

  it("shows no decision while there is none", async () => {
    stub.events = [];
    stub.run = { status: "running", rating: null, decision_full: null };
    const { result } = renderHook(() => useRun("r1"), { wrapper });
    await waitFor(() => expect(result.current.run).toBeTruthy());
    expect("final_trade_decision" in result.current.reportSections).toBe(false);
  });
});
