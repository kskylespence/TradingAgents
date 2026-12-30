"""A run is refused before it starts when no price vendor knows the symbol.

A mistyped ticker used to run to the end: every tool answered "no data", and
the agents still wrote a report and a rating, at the full cost of a run.
"""

from __future__ import annotations

import time
from datetime import date

import pytest
from app.routers import runs
from app.services import market_check
from fastapi import HTTPException

DAY = date(2026, 12, 29)
NO_DATA = ("NO_DATA_AVAILABLE: No usable market data for 'ZZZZ' from any configured vendor "
           "(latest row is 2026-12-11, 18 days before the requested 2026-12-29 (stale) — refusing to use it). "
           "The symbol may be invalid, delisted, ...")


def _vendor(monkeypatch, answer):
    calls = []

    def route(method, *args):
        calls.append((method, *args))
        if isinstance(answer, Exception):
            raise answer
        return answer() if callable(answer) else answer

    monkeypatch.setattr(market_check, "route_to_vendor", route)
    return calls


async def test_a_symbol_no_vendor_knows_is_refused(monkeypatch):
    calls = _vendor(monkeypatch, NO_DATA)
    with pytest.raises(HTTPException) as refused:
        await market_check.require_market_data("ZZZZ", DAY)
    assert refused.value.status_code == 400
    assert "No market data for this symbol" in refused.value.detail
    assert "ZZZZ" in refused.value.detail and "2026-12-29" in refused.value.detail
    assert "latest row is 2026-12-11, 18 days before the requested 2026-12-29 (stale)" in refused.value.detail
    assert calls == [("get_stock_data", "ZZZZ", "2026-12-15", "2026-12-29")]


@pytest.mark.parametrize("answer", [
    pytest.param("# Stock data for NVDA\n...", id="prices"),
    pytest.param("DATA_UNAVAILABLE: no configured vendor could serve get_stock_data", id="outage"),
    pytest.param(RuntimeError("vendor broke"), id="vendor_error"),
])
async def test_prices_or_a_vendor_that_is_down_let_the_run_start(monkeypatch, answer):
    _vendor(monkeypatch, answer)
    assert await market_check.require_market_data("NVDA", DAY) is None


async def test_a_slow_vendor_does_not_hold_up_the_run(monkeypatch):
    monkeypatch.setattr(market_check, "TIMEOUT_SECONDS", 0.05)
    _vendor(monkeypatch, lambda: time.sleep(0.3) or NO_DATA)
    assert await market_check.require_market_data("NVDA", DAY) is None


async def test_a_future_date_is_refused_as_one(monkeypatch):
    calls = _vendor(monkeypatch, NO_DATA)
    monkeypatch.setattr(market_check, "latest_run_date", lambda: "2026-12-28")
    with pytest.raises(HTTPException) as refused:
        await market_check.require_market_data("NVDA", DAY)
    assert refused.value.status_code == 400 and "future" in refused.value.detail
    assert calls == []


async def test_the_check_runs_before_the_models_are_asked(monkeypatch):
    """On the create and the retry path alike: both go through this one function."""
    from app.schemas import RunRequest

    _vendor(monkeypatch, NO_DATA)
    probed = []

    async def probe(model):
        probed.append(model)
        return {"model": model, "status": "ok"}

    monkeypatch.setattr("app.services.ollama_models.probe_model_liveness", probe)
    body = RunRequest(ticker="ZZZZ", analysis_date=DAY, output_language="English", analysts=["market"],
                      research_depth=1, llm_provider="openai", quick_think_llm="gpt-5.4-mini",
                      deep_think_llm="gpt-5.4")

    async def models(provider, mode):
        from types import SimpleNamespace
        return [SimpleNamespace(id="__custom__")]

    monkeypatch.setattr(runs.catalog_svc, "list_models", models)
    with pytest.raises(HTTPException) as refused:
        await runs._validate_and_probe(body)
    assert "No market data" in refused.value.detail
    assert probed == []


def test_the_reason_is_read_from_the_routers_own_words():
    from tradingagents.dataflows.errors import NoMarketDataError
    from tradingagents.dataflows.router import no_data_available

    said = no_data_available(NoMarketDataError("ZZ", "ZZ", "Yahoo has no price chart for it"))
    assert market_check._reason(said) == "Yahoo has no price chart for it"
    assert market_check._reason(no_data_available(NoMarketDataError("ZZ", "ZZ"))) == ""


async def test_a_date_too_early_to_look_back_from_does_not_crash(monkeypatch):
    _vendor(monkeypatch, NO_DATA)
    assert await market_check.require_market_data("NVDA", date(1, 1, 5)) is None
