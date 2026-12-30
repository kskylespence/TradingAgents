/**
 * The form's day is the US market's day, whatever clock the browser is on.
 *
 * The server judges "today" in New York. A form that used the browser's own
 * date offered a user in Los Angeles or London a different day than the one the
 * server calls today, and a day behind it loses the live-only data.
 */
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const postMock = vi.fn();
const stable = vi.hoisted(() => ({
  empty: { data: [], isLoading: false },
  analysts: {
    data: [{ key: "market", label: "Market Analyst" }],
    isLoading: false,
  },
  none: { data: undefined },
}));

vi.mock("@/hooks/useIsAdmin", () => ({ useIsAdmin: () => false }));
vi.mock("@/hooks/useHealth", () => ({ useHealth: () => stable.none }));
vi.mock("@/hooks/useUserDefaults", () => ({
  useUserDefaults: () => stable.none,
}));
vi.mock("@/hooks/useCatalog", () => ({
  useProviders: () => stable.empty,
  useModels: () => stable.empty,
  useLanguages: () => stable.empty,
  useAnalysts: () => stable.analysts,
}));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { ...actual.api, post: (...a: unknown[]) => postMock(...a) } };
});

import { marketToday } from "@/lib/marketDate";
import NewRun from "@/routes/NewRun";

const page = () => (
  <QueryClientProvider client={new QueryClient()}>
    <MemoryRouter>
      <NewRun />
    </MemoryRouter>
  </QueryClientProvider>
);

const dateField = () =>
  screen.getByLabelText(/analysis date/i) as HTMLInputElement;

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  globalThis.ResizeObserver ??= class {
    observe() {}
    unobserve() {}
    disconnect() {}
  } as unknown as typeof ResizeObserver;
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe("marketToday", () => {
  it.each([
    ["2026-12-30T00:30:00Z", "2026-12-29"],
    ["2026-12-30T04:59:59Z", "2026-12-29"],
    ["2026-12-30T05:00:00Z", "2026-12-30"],
    ["2026-07-02T03:59:59Z", "2026-07-01"],
    ["2026-07-02T04:00:00Z", "2026-07-02"],
  ])("at %s is %s", (now, day) => {
    expect(marketToday(new Date(now))).toBe(day);
  });
});

describe("NewRun's analysis date", () => {
  it("starts at, and goes no further than, the market's day", () => {
    vi.setSystemTime(new Date("2026-12-30T00:30:00Z"));
    render(page());
    expect(dateField().value).toBe("2026-12-29");
    expect(dateField().max).toBe("2026-12-29");
  });

  it("moves on with the day while the user has not picked one", () => {
    vi.setSystemTime(new Date("2026-12-30T00:30:00Z"));
    const { rerender } = render(page());
    vi.setSystemTime(new Date("2026-12-30T14:00:00Z"));
    rerender(page());
    expect(dateField().value).toBe("2026-12-30");
  });

  it("submits the day it is, not the day the page was opened", async () => {
    vi.setSystemTime(new Date("2026-12-30T00:30:00Z"));
    postMock.mockResolvedValueOnce({ run_id: "r", status: "queued" });
    render(page());
    fireEvent.change(screen.getByLabelText("Ticker"), {
      target: { value: "NVDA" },
    });
    await screen.findByRole("checkbox", { checked: true });
    vi.setSystemTime(new Date("2026-12-30T14:00:00Z"));
    fireEvent.click(screen.getByRole("button", { name: /start analysis/i }));
    await waitFor(() => expect(postMock).toHaveBeenCalledTimes(1));
    expect(postMock.mock.calls[0]![1]).toMatchObject({
      analysis_date: "2026-12-30",
    });
  });

  it("keeps the day the user picked", () => {
    vi.setSystemTime(new Date("2026-12-30T00:30:00Z"));
    const { rerender } = render(page());
    fireEvent.change(dateField(), { target: { value: "2026-12-01" } });
    vi.setSystemTime(new Date("2026-12-30T14:00:00Z"));
    rerender(page());
    expect(dateField().value).toBe("2026-12-01");
  });
});
